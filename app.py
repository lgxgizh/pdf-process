# -*- coding: utf-8 -*-
"""PDF 中文转换工具（GUI）。

流程：选择 PDF -> 百度 OCR 识别为英文 Markdown -> 大模型翻译为中文 -> Edge 转 PDF。
用法：python app.py  或 打包为 exe 后双击运行。
"""

import os
import queue
import threading

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import ocr_convert
import translate_md
import md_to_pdf
import config
from version import __version__

APP_TITLE = "PDF 中文转换工具"
APP_VERSION = __version__


class App:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.busy = False
        self.pdf_files = []
        self._build_ui()
        self.root.after(100, self._poll_queue)

    # ---------- UI ----------
    def _build_ui(self):
        self.root.title("%s v%s" % (APP_TITLE, APP_VERSION))
        self.root.geometry("760x800")
        self.root.minsize(680, 600)

        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text=APP_TITLE, font=("Microsoft YaHei", 14, "bold")).pack(anchor="w")
        ttk.Label(top, text="流程：PDF → PaddleOCR-VL(英文md) → 大模型翻译(中文md) → PDF",
                  foreground="#555").pack(anchor="w")

        # ---- 密钥区 ----
        keyframe = ttk.LabelFrame(self.root, text=" 1. 密钥配置（从各自控制台获取） ", padding=8)
        keyframe.pack(fill="x", padx=10, pady=4)

        self.var_baidu_key = tk.StringVar()
        self.var_baidu_secret = tk.StringVar()
        self.var_llm_key = tk.StringVar()
        self.var_llm_base = tk.StringVar(value=config.LLM_API_BASE)
        self.var_llm_model = tk.StringVar(value=config.LLM_MODEL)

        rows = [
            ("PaddleOCR-VL API Key", self.var_baidu_key, True),
            ("PaddleOCR-VL Secret Key", self.var_baidu_secret, True),
            ("大模型 API Key", self.var_llm_key, True),
            ("大模型接口地址", self.var_llm_base, False),
            ("大模型名称", self.var_llm_model, False),
        ]
        for i, (label, var, secret) in enumerate(rows):
            ttk.Label(keyframe, text=label).grid(row=i, column=0, sticky="w", padx=4, pady=2)
            entry = ttk.Entry(keyframe, textvariable=var, width=60,
                              show="*" if secret else "")
            entry.grid(row=i, column=1, sticky="ew", padx=4, pady=2)
        keyframe.columnconfigure(1, weight=1)

        # ---- 文件区 ----
        fileframe = ttk.LabelFrame(self.root, text=" 2. 选择 PDF 文件 ", padding=8)
        fileframe.pack(fill="both", expand=True, padx=10, pady=4)

        btns = ttk.Frame(fileframe)
        btns.pack(fill="x", pady=2)
        ttk.Button(btns, text="添加 PDF...", command=self._add_files).pack(side="left", padx=2)
        ttk.Button(btns, text="移除选中", command=self._remove_selected).pack(side="left", padx=2)
        ttk.Button(btns, text="清空", command=self._clear_files).pack(side="left", padx=2)

        self.listbox = tk.Listbox(fileframe, selectmode="extended")
        self.listbox.pack(fill="both", expand=True)

        # ---- 输出目录 ----
        outframe = ttk.LabelFrame(self.root, text=" 3. 输出目录（留空则输出到 PDF 所在目录） ", padding=8)
        outframe.pack(fill="x", padx=10, pady=4)
        self.var_outdir = tk.StringVar()
        ttk.Entry(outframe, textvariable=self.var_outdir).pack(side="left", fill="x", expand=True, padx=2)
        ttk.Button(outframe, text="浏览...", command=self._browse_outdir).pack(side="left", padx=2)

        # ---- 运行 ----
        runframe = ttk.Frame(self.root, padding=10)
        runframe.pack(fill="x")
        self.var_status = tk.StringVar(value="就绪")
        ttk.Label(runframe, textvariable=self.var_status,
                  font=("Microsoft YaHei", 10)).pack(anchor="w", pady=(0, 4))
        barframe = ttk.Frame(runframe)
        barframe.pack(fill="x")
        self.btn_run = ttk.Button(barframe, text="开始转换", command=self._start)
        self.btn_run.pack(side="left")
        self.progress = ttk.Progressbar(barframe, mode="determinate", maximum=100)
        self.progress.pack(side="left", fill="x", expand=True, padx=10)

        # ---- 日志 ----
        logframe = ttk.LabelFrame(self.root, text=" 运行日志 ", padding=8)
        logframe.pack(fill="both", expand=True, padx=10, pady=4)
        self.log = tk.Text(logframe, height=8, state="disabled", wrap="word")
        sb = ttk.Scrollbar(logframe, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

    def _add_files(self):
        files = filedialog.askopenfilenames(
            title="选择 PDF 文件",
            filetypes=[("PDF 文件", "*.pdf"), ("所有文件", "*.*")],
        )
        for f in files:
            if f not in self.pdf_files:
                self.pdf_files.append(f)
                self.listbox.insert("end", os.path.basename(f))

    def _remove_selected(self):
        for idx in reversed(self.listbox.curselection()):
            del self.pdf_files[idx]
            self.listbox.delete(idx)

    def _clear_files(self):
        self.pdf_files = []
        self.listbox.delete(0, "end")

    def _browse_outdir(self):
        d = filedialog.askdirectory(title="选择输出目录")
        if d:
            self.var_outdir.set(d)

    # ---------- 日志 ----------
    def _log(self, msg):
        try:
            self.log.configure(state="normal")
            self.log.insert("end", msg + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        except tk.TclError:
            pass

    def _poll_queue(self):
        while True:
            try:
                msg = self.q.get_nowait()
            except queue.Empty:
                break
            try:
                kind, val = msg[0], msg[1:]
                if kind == "log":
                    self._log(val[0].rstrip())
                elif kind == "status":
                    self.progress.configure(mode="indeterminate")
                    self.progress.start(12)
                    self.var_status.set(val[0])
                elif kind == "progress":
                    text, pct = val
                    self.progress.stop()
                    self.progress.configure(mode="determinate", value=pct)
                    self.var_status.set(text)
                elif kind == "done":
                    self._on_done(val[0])
            except Exception as e:
                self._log("内部错误（忽略）：%s" % e)
        self.root.after(100, self._poll_queue)

    # ---------- 执行 ----------
    def _validate(self):
        missing = []
        if not self.var_baidu_key.get().strip() or not self.var_baidu_secret.get().strip():
            missing.append("PaddleOCR-VL API Key / Secret Key")
        if not self.var_llm_key.get().strip():
            missing.append("大模型 API Key")
        if missing:
            messagebox.showwarning("配置缺失", "请填写：" + "、".join(missing))
            return False
        if not self.pdf_files:
            messagebox.showwarning("未选文件", "请先添加要转换的 PDF 文件")
            return False
        return True

    def _start(self):
        if self.busy:
            return
        if not self._validate():
            return

        self.busy = True
        self.btn_run.config(state="disabled")
        self.var_status.set("准备中…")

        config.BAIDU_API_KEY = self.var_baidu_key.get().strip()
        config.BAIDU_SECRET_KEY = self.var_baidu_secret.get().strip()
        config.LLM_API_KEY = self.var_llm_key.get().strip()
        config.LLM_API_BASE = self.var_llm_base.get().strip() or config.LLM_API_BASE
        config.LLM_MODEL = self.var_llm_model.get().strip() or config.LLM_MODEL
        config.AUTO_PDF = False

        pdfs = list(self.pdf_files)
        outdir = self.var_outdir.get().strip() or None

        def log(msg):
            self.q.put(("log", msg))

        def worker():
            try:
                log("获取 access_token ...")
                token = ocr_convert.get_access_token()
                failures = []
                for i, pdf in enumerate(pdfs, 1):
                    name = os.path.basename(pdf)
                    log("[%d/%d] 处理：%s" % (i, len(pdfs), name))
                    try:
                        self._process_one(token, pdf, outdir, i, len(pdfs), log)
                    except Exception as e:
                        failures.append(name)
                        log("[失败] %s：%s" % (name, e))
                        self.q.put(("status", "第 %d/%d 个文件：%s 失败" % (i, len(pdfs), name)))
                if failures:
                    self.q.put(("done", "处理完成，%d 个文件失败：%s" % (len(failures), "、".join(failures))))
                else:
                    self.q.put(("done", "全部处理完成"))
            except Exception as e:
                self.q.put(("done", "出错：%s" % e))

        threading.Thread(target=worker, daemon=True).start()

    def _process_one(self, token, pdf, outdir, idx, total, log):
        stem = os.path.splitext(os.path.basename(pdf))[0]
        src_dir = os.path.dirname(pdf) or "."
        outdir = outdir or src_dir
        prefix = "第 %d/%d 个文件：%s：" % (idx, total, stem)

        # 1. OCR
        log("  [1/3] PaddleOCR-VL 识别中...")
        self.q.put(("status", prefix + "正在OCR解析(PaddleOCR-VL)…"))
        ocr_convert.ocr_pdf(token, pdf,
                            on_progress=lambda m: self.q.put(("status", prefix + m)), log=log)
        en_md = os.path.join(src_dir, stem + ".md")

        # 2. 翻译
        zh_md = os.path.join(outdir, stem + "_zh.md")
        log("  [2/3] 大模型翻译中（大文件需等待数分钟）...")
        self.q.put(("status", prefix + "正在翻译 0%"))
        translate_md.translate_md(
            en_md, zh_md,
            on_progress=lambda pct: self.q.put(("progress", prefix + "正在翻译 %d%%" % pct, pct)),
            log=log,
        )

        # 3. PDF
        zh_pdf = os.path.join(outdir, stem + "_zh.pdf")
        log("  [3/3] 渲染 PDF 中（%s）..." % config.PDF_RENDERER)
        self.q.put(("status", prefix + "正在生成PDF…"))
        md_to_pdf.render_pdf(zh_md, zh_pdf)
        self.q.put(("status", prefix + "完成"))
        log("  完成：%s" % zh_pdf)

    def _on_done(self, msg):
        self.busy = False
        self.progress.stop()
        self.progress.configure(mode="determinate", value=100)
        self.btn_run.config(state="normal")
        self.var_status.set(msg)
        self._log(msg)
        messagebox.showinfo("完成", msg)


def main():
    root = tk.Tk()
    App(root)
    if os.environ.get("APP_TEST_AUTOQUIT"):  # 自测用：自动退出
        root.after(3000, root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()
