# -*- coding: utf-8 -*-
"""主流水线：PDF -> OCR(PaddleOCR-VL) -> 英文md -> 大模型翻译 -> 中文md -> PDF(Edge)。

用法：
    1. 设置环境变量 BAIDU_API_KEY / BAIDU_SECRET_KEY / LLM_API_KEY
       （或修改下方配置区，直接填入密钥）
    2. python run_all.py                # 自动处理当前目录全部 *.pdf
       python run_all.py a.pdf b.pdf    # 或指定若干 pdf
    输出：每个 pdf 生成同名 .md（英文）、同名_zh.md（中文）、同名_zh.pdf（中文 PDF）

依赖模块：ocr_convert.py / translate_md.py / md_to_pdf.py（同目录）
依赖库：requests、markdown；系统需安装 Microsoft Edge。
"""

import glob
import os
import sys

import ocr_convert
import translate_md
import md_to_pdf

# ==================== 配置区 ====================
# 密钥优先从环境变量读取，也可直接修改下面的值。
# 环境变量：BAIDU_API_KEY / BAIDU_SECRET_KEY / LLM_API_KEY
# PaddleOCR-VL（获取：https://console.bce.baidu.com/ai/#/ai/ocr/overview/index）
BAIDU_API_KEY = os.environ.get("BAIDU_API_KEY", "")
BAIDU_SECRET_KEY = os.environ.get("BAIDU_SECRET_KEY", "")

# 大模型翻译（OpenAI 兼容接口，如 DeepSeek / 智谱 / 千帆等）
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_API_BASE = "https://api.deepseek.com"
LLM_MODEL = "deepseek-v4-flash"
# ===============================================


def validate_config():
    missing = []
    if not BAIDU_API_KEY or not BAIDU_SECRET_KEY:
        missing.append("BAIDU_API_KEY/BAIDU_SECRET_KEY")
    if not LLM_API_KEY:
        missing.append("LLM_API_KEY")
    if missing:
        raise SystemExit("配置缺失，请设置环境变量 BAIDU_API_KEY/BAIDU_SECRET_KEY/LLM_API_KEY（或修改 run_all.py 顶部配置区）：%s" % "、".join(missing))


def collect_pdfs(args):
    if args:
        pdfs = args
        for p in pdfs:
            if not os.path.exists(p):
                raise SystemExit("文件不存在：%s" % p)
    else:
        pdfs = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "*.pdf")))
    pdfs = [p for p in pdfs if not p.lower().endswith("_zh.pdf")]
    if not pdfs:
        raise SystemExit("未找到要处理的 PDF 文件")
    return pdfs


def process_one(token, pdf_path):
    name = os.path.splitext(os.path.basename(pdf_path))[0]
    out_dir = os.path.dirname(pdf_path) or "."
    zh_md = os.path.join(out_dir, name + "_zh.md")
    zh_pdf = os.path.join(out_dir, name + "_zh.pdf")

    print("=" * 60)
    print("[1/3] OCR 解析（PaddleOCR-VL）：%s" % pdf_path)
    ocr_convert.ocr_pdf(token, pdf_path)
    en_md = os.path.join(out_dir, name + ".md")
    if not os.path.exists(en_md):
        raise RuntimeError("OCR 未生成英文 md：%s" % en_md)

    print("[2/3] 大模型翻译：%s -> %s" % (en_md, zh_md))
    translate_md.translate_md(en_md, zh_md)

    print("[3/3] 转 PDF：%s" % zh_pdf)
    md_to_pdf.md_to_pdf(zh_md, zh_pdf)
    print("完成：%s" % zh_pdf)


def main():
    validate_config()
    pdfs = collect_pdfs(sys.argv[1:])
    print("共 %d 个 PDF 待处理：%s" % (len(pdfs), "、".join(os.path.basename(p) for p in pdfs)))

    # 注入配置到子模块
    ocr_convert.API_KEY = BAIDU_API_KEY
    ocr_convert.SECRET_KEY = BAIDU_SECRET_KEY
    translate_md.API_KEY = LLM_API_KEY
    translate_md.API_BASE = LLM_API_BASE
    translate_md.MODEL = LLM_MODEL
    translate_md.AUTO_PDF = False  # PDF 由本脚本负责

    print("获取百度 access_token ...")
    token = ocr_convert.get_access_token()

    for pdf_path in pdfs:
        try:
            process_one(token, pdf_path)
        except Exception as e:
            print("[失败] %s：%s" % (pdf_path, e))
            continue


if __name__ == "__main__":
    main()
