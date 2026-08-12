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
CHUNK_CHARS = 6000      # 每个翻译块的最大字符数（按行切分，不截断行）
MAX_RETRY = 3           # 单块失败重试次数
AUTO_PDF = True         # 翻译完成后自动调用 md_to_pdf.py 转 PDF（GUI/流水线会置 False）
