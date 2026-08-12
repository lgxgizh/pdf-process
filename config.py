# -*- coding: utf-8 -*-
"""全局配置（单一事实来源）。

密钥优先从环境变量读取；也可直接修改下方值。
环境变量：BAIDU_API_KEY / BAIDU_SECRET_KEY / LLM_API_KEY / LLM_API_BASE / LLM_MODEL
"""

import os

# PaddleOCR-VL（获取：https://console.bce.baidu.com/ai/#/ai/ocr/overview/index）
BAIDU_API_KEY = os.environ.get("BAIDU_API_KEY", "")
BAIDU_SECRET_KEY = os.environ.get("BAIDU_SECRET_KEY", "")

# 大模型翻译（OpenAI 兼容接口，如 DeepSeek / 智谱 / 千帆等）
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_API_BASE = os.environ.get("LLM_API_BASE", "https://api.deepseek.com")
LLM_MODEL = os.environ.get("LLM_MODEL", "deepseek-v4-flash")

# 翻译参数
# deepseek v4：上下文 1M / 输出上限 384K token。
# 100000 字符 ≈ 2.5 万输入 token，译出约 3.8~5 万输出 token（中文输出约为原文 1.5~2 倍），
# 远低于 384K 上限且留足余量，避免超长输出被截断或内容漂移；小文档自动退化为单次调用。
CHUNK_CHARS = int(os.environ.get("CHUNK_CHARS", "100000"))
MAX_RETRY = 3            # 单块失败重试次数
LLM_REQUEST_TIMEOUT = int(os.environ.get("LLM_REQUEST_TIMEOUT", "1800"))  # 秒；大块翻译输出 5 万 token 需 10~20 分钟
AUTO_PDF = True          # 翻译完成后自动调用 md_to_pdf.py 转 PDF（GUI/流水线会置 False）

# PDF 渲染器：typst（默认，公式原生、离线可用）或 edge（HTML 渲染，需联网加载 MathJax）
PDF_RENDERER = os.environ.get("PDF_RENDERER", "typst")
TYPST_BIN = os.environ.get("TYPST_BIN", "")  # 留空自动查找 D:\typst\typst.exe 或 PATH
