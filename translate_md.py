# -*- coding: utf-8 -*-
"""使用大模型 API（OpenAI 兼容接口）将英文 Markdown 文件翻译为简体中文，
翻译完成后自动调用 md_to_pdf.py 转为 PDF。

用法：
    1. 设置环境变量 LLM_API_KEY（或编辑 config.py 填入密钥）
    2. python translate_md.py <md文件1> [md文件2 ...]
       输出：<原名>_zh.md 和 <原名>_zh.pdf
"""

import subprocess
import sys
import time
from pathlib import Path

import requests

import config

SYSTEM_PROMPT = (
    "你是一名专业的技术标准文档翻译，将用户提供的英文内容翻译为简体中文。"
    "要求：\n"
    "1. 只翻译文本内容，严格保留 Markdown 结构（标题层级 ##、列表、空行、段落分隔）。\n"
    "2. HTML 标签（如 <table>、<tr>、<td>、<img>、<div style=...>）和属性、URL、图片地址一律原样保留不翻译，"
    "只翻译标签内的英文文字。\n"
    "3. 标准编号（如 AS/NZS 2053.1、ISO、IEC）、型号、证书编号、日期、数值、单位、公式（$...$）原样保留。\n"
    "4. 机构名称、专有名词可译出通名，首次出现可附英文原名。\n"
    "5. 只输出翻译结果本身，不要任何解释、前言或后记。"
)


def split_into_chunks(text, max_chars):
    """按行切分文本为若干块，不截断单行；单行超过 max_chars 时该行独立成块。"""
    lines = text.splitlines(keepends=True)
    chunks = []
    cur, cur_len = [], 0
    for line in lines:
        if len(line) > max_chars:
            if cur:
                chunks.append("".join(cur))
                cur, cur_len = [], 0
            chunks.append(line)
            continue
        if cur_len + len(line) > max_chars:
            chunks.append("".join(cur))
            cur, cur_len = [], 0
        cur.append(line)
        cur_len += len(line)
    if cur:
        chunks.append("".join(cur))
    return chunks


def translate_chunk(chunk, retries=None, out=None):
    """翻译单个块；按原块行结构补回块尾换行，保证拼接后 Markdown 结构不变。"""
    if retries is None:
        retries = config.MAX_RETRY
    if out is None:
        out = print
    headers = {
        "Authorization": "Bearer " + config.LLM_API_KEY,
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.LLM_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": chunk},
        ],
        "temperature": 0.2,
    }
    url = config.LLM_API_BASE.rstrip("/") + "/chat/completions"
    for attempt in range(1, retries + 1):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=config.LLM_REQUEST_TIMEOUT)
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
        except Exception as e:
            if attempt == retries:
                raise
            out("    第 %d 次调用失败（%s），%d 秒后重试..." % (attempt, e, 5 * attempt))
            time.sleep(5 * attempt)
            continue
        if chunk.endswith("\n") and not content.endswith("\n"):
            content += "\n"
        return content


def translate_md(md_path, out_path, on_progress=None, log=None):
    """翻译整个 md 文件：分块 -> 逐块翻译 -> 按原行结构拼接写出。"""
    out = log or print
    md_path = Path(md_path)
    out_path = Path(out_path)
    text = md_path.read_text(encoding="utf-8")
    chunks = split_into_chunks(text, config.CHUNK_CHARS)
    total = len(chunks)
    total_chars = sum(len(c) for c in chunks)
    out("%s：共 %d 块，开始翻译..." % (md_path.name, total))

    translated = []
    processed = 0
    for i, chunk in enumerate(chunks, 1):
        out("  翻译中 %d/%d（%d 字符）..." % (i, total, len(chunk)))
        translated.append(translate_chunk(chunk))
        processed += len(chunk)
        if on_progress:
            pct = min(100, int(processed * 100 / total_chars)) if total_chars else 100
            on_progress(pct)

    out_path.write_text("".join(translated), encoding="utf-8")
    out("翻译完成：%s" % out_path)


def main():
    if not config.LLM_API_KEY:
        raise SystemExit("请先设置环境变量 LLM_API_KEY（或编辑 config.py）")
    if len(sys.argv) < 2:
        raise SystemExit("用法：python translate_md.py <md文件1> [md文件2 ...]")

    for arg in sys.argv[1:]:
        md_path = Path(arg)
        if not md_path.exists():
            print("跳过（文件不存在）：%s" % md_path)
            continue
        out_md = md_path.with_name(md_path.stem + "_zh.md")
        try:
            translate_md(md_path, out_md)
        except Exception as e:
            print("翻译失败 %s：%s" % (md_path.name, e))
            continue

        if config.AUTO_PDF:
            print("  正在转 PDF...")
            try:
                subprocess.run(
                    [sys.executable, str(Path(__file__).with_name("md_to_pdf.py")), str(out_md)],
                    check=True,
                )
            except Exception as e:
                print("  转 PDF 失败 %s：%s" % (out_md.name, e))


if __name__ == "__main__":
    main()
