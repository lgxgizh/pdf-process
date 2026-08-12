# -*- coding: utf-8 -*-
"""将中文 Markdown 文件转换为 PDF。

方案：markdown 库将 md 转为 HTML（含 CSS 与 MathJax），再调用 Edge 无头模式打印为 PDF。
依赖：pip install markdown，系统需安装 Microsoft Edge。
用法：python md_to_pdf.py <md文件1> [md文件2 ...]
"""

import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown

import config


def render_pdf(md_path, out_pdf) -> None:
    """按 config.PDF_RENDERER 选择渲染器：typst（默认）或 edge。"""
    if config.PDF_RENDERER == "edge":
        md_to_pdf(md_path, out_pdf)
        return
    import md_to_pdf_typst
    md_to_pdf_typst.md_to_pdf(md_path, out_pdf)


EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

# 轻量 HTML 消毒（防御来自 md 的恶意内容，本地渲染前清理）
_SCRIPT_RE = re.compile(r"(?is)<script\b[^>]*>.*?</script>")
_JS_URL_RE = re.compile(r"(?i)\b(src|href)\s*=\s*[\"']?\s*javascript:")
_EVENT_HANDLERS = ("click|load|error|mouseover|mouseout|mousedown|mouseup|dblclick|"
                   "keydown|keyup|keypress|change|submit|focus|blur|scroll|input|select|wheel")
_EVENT_ATTR_RE = re.compile(r"(?i)\s+on(?:%s)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)" % _EVENT_HANDLERS)


def sanitize_html(text):
    """移除 script 标签、javascript: URL 与事件属性（不影响正常表格/图片标签）。"""
    text = _SCRIPT_RE.sub("", text)
    text = _JS_URL_RE.sub(r"\1=\"#\"", text)
    text = _EVENT_ATTR_RE.sub("", text)
    return text


def find_edge():
    for p in EDGE_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


EDGE = find_edge()

CSS = """
@page { margin: 18mm 16mm; }
body { font-family: "Microsoft YaHei", "SimSun", sans-serif; font-size: 12px;
       line-height: 1.65; color: #1a1a1a; }
h1, h2, h3, h4 { color: #0d3d6b; page-break-after: avoid; }
h1 { font-size: 20px; border-bottom: 2px solid #0d3d6b; padding-bottom: 4px; }
h2 { font-size: 16px; border-bottom: 1px solid #ccc; padding-bottom: 3px; }
h3 { font-size: 14px; }
table { border-collapse: collapse; margin: 8px auto; word-wrap: break-word;
        max-width: 100%; }
table, th, td { border: 1px solid #555; }
th, td { padding: 3px 6px; font-size: 11px; text-align: center; }
th { background: #eef3f9; }
img { max-width: 100%; }
code { background: #f4f4f4; padding: 1px 4px; border-radius: 3px;
       font-family: Consolas, monospace; font-size: 11px; }
pre { background: #f4f4f4; padding: 8px; border-radius: 4px; overflow-wrap: break-word; }
pre code { background: none; padding: 0; }
"""

MATHJAX = """
<script>
window.MathJax = { tex: { inlineMath: [['$', '$']], displayMath: [['$$', '$$']] } };
</script>
<script src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js" async></script>
"""


def md_to_pdf(md_path, out_pdf) -> None:
    md_path = Path(md_path)
    out_pdf = Path(out_pdf)
    text = sanitize_html(md_path.read_text(encoding="utf-8"))
    body = markdown.markdown(text, extensions=["tables", "fenced_code"])
    title = html.escape(md_path.stem)
    html_doc = (
        "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>"
        "<title>%s</title><style>%s</style>%s</head><body>%s</body></html>"
    ) % (title, CSS, MATHJAX, body)

    workdir = Path(tempfile.mkdtemp(prefix="pdf_en2cn_"))
    try:
        tmp_html = workdir / (md_path.stem + ".html")
        tmp_html.write_text(html_doc, encoding="utf-8")

        edge = EDGE or find_edge()
        if not edge:
            raise RuntimeError("未找到 Microsoft Edge，请安装 Edge 浏览器")
        cmd = [
            edge, "--headless=new", "--disable-gpu",
            "--no-pdf-header-footer", "--no-shrink-to-fit",
            "--virtual-time-budget=20000",
            "--user-data-dir=%s" % (workdir / "edge_profile"),
            "--print-to-pdf=%s" % str(out_pdf.resolve()),
            tmp_html.resolve().as_uri(),
        ]
        subprocess.run(cmd, check=True, timeout=180,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not out_pdf.exists() or out_pdf.stat().st_size == 0:
            raise RuntimeError("Edge 未生成有效 PDF")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("用法：python md_to_pdf.py <md文件1> [md文件2 ...]")
    if not (EDGE or find_edge()):
        raise SystemExit("未找到 Microsoft Edge 浏览器")

    for arg in sys.argv[1:]:
        md_path = Path(arg)
        if not md_path.exists():
            print("跳过（不存在）：%s" % md_path)
            continue
        out_pdf = md_path.with_suffix(".pdf")
        try:
            md_to_pdf(md_path, out_pdf)
            print("OK: %s -> %s (%d bytes)" % (md_path.name, out_pdf.name, out_pdf.stat().st_size))
        except Exception as e:
            print("FAIL: %s - %s" % (md_path.name, e))


if __name__ == "__main__":
    main()
