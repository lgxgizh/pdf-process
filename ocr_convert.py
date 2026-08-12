# -*- coding: utf-8 -*-
"""使用百度智能云「文档解析（PaddleOCR-VL）」接口将当前目录下的 PDF 转换为 Markdown。

接口文档：https://ai.baidu.com/ai-doc/OCR/3mi73at9o
用法：设置环境变量 BAIDU_API_KEY / BAIDU_SECRET_KEY 后运行 python ocr_convert.py
"""

import base64
import glob
import os
import time

import requests

import config

TOKEN_URL = "https://aip.baidubce.com/oauth/2.0/token"
SUBMIT_URL = "https://aip.baidubce.com/rest/2.0/brain/online/v2/paddle-vl-parser/task"
QUERY_URL = "https://aip.baidubce.com/rest/2.0/brain/online/v2/paddle-vl-parser/task/query"

MAX_POLL_ROUNDS = 60  # 最多轮询次数
POLL_INTERVAL = 10    # 每次轮询间隔（秒），官方建议 5~10 秒
MAX_FILE_BYTES = 10 * 1024 * 1024  # 接口限制：文件不超过 10MB


def get_access_token():
    params = {
        "grant_type": "client_credentials",
        "client_id": config.BAIDU_API_KEY,
        "client_secret": config.BAIDU_SECRET_KEY,
    }
    resp = requests.get(TOKEN_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    token = data.get("access_token")
    if not token:
        raise RuntimeError("获取 access_token 失败，请检查 API_KEY/SECRET_KEY：%s" % data)
    return token


def submit_task(access_token, file_path):
    size = os.path.getsize(file_path)
    if size > MAX_FILE_BYTES:
        raise RuntimeError("文件超过 %dMB 接口限制：%s" % (MAX_FILE_BYTES // 1024 // 1024, file_path))
    with open(file_path, "rb") as f:
        file_data = base64.b64encode(f.read()).decode()

    data = {
        "file_data": file_data,
        "file_name": os.path.basename(file_path),
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(
        SUBMIT_URL + "?access_token=" + access_token,
        headers=headers, data=data, timeout=120
    )
    resp.raise_for_status()
    result = resp.json()
    if result.get("error_code") != 0:
        raise RuntimeError("提交解析任务失败：%s" % result)
    return result["result"]["task_id"]


def query_task(access_token, task_id):
    data = {"task_id": task_id}
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(
        QUERY_URL + "?access_token=" + access_token,
        headers=headers, data=data, timeout=60
    )
    resp.raise_for_status()
    result = resp.json()
    if result.get("error_code") != 0:
        raise RuntimeError("查询任务失败：%s" % result)
    return result["result"]


def wait_result(access_token, task_id, on_progress=None, log=None):
    out = log or print
    for round_no in range(1, MAX_POLL_ROUNDS + 1):
        time.sleep(POLL_INTERVAL)
        result = query_task(access_token, task_id)
        status = result.get("status")
        if status == "success":
            return result
        if status == "failed":
            raise RuntimeError("解析任务失败：%s" % result.get("task_error"))
        msg = "OCR解析中，已等待 %d 秒…" % (round_no * POLL_INTERVAL)
        if on_progress:
            on_progress(msg)
        else:
            out("    状态：%s，继续等待..." % status)
    raise TimeoutError("等待解析结果超时（task_id=%s）" % task_id)


def download_markdown(markdown_url):
    resp = requests.get(markdown_url, timeout=120)
    resp.raise_for_status()
    return resp.text


def ocr_pdf(access_token, pdf_path, on_progress=None, log=None):
    out = log or print
    out("处理文件：%s" % pdf_path)
    if on_progress:
        on_progress("正在OCR解析(PaddleOCR-VL)…")
    task_id = submit_task(access_token, pdf_path)
    out("  已提交任务，task_id=%s" % task_id)

    result = wait_result(access_token, task_id, on_progress=on_progress, log=out)
    markdown_url = result.get("markdown_url")
    if not markdown_url:
        raise RuntimeError("解析成功但未返回 markdown_url：%s" % result)

    markdown = download_markdown(markdown_url)
    out_path = os.path.splitext(pdf_path)[0] + ".md"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(markdown)
    if on_progress:
        on_progress("OCR解析完成")
    out("  已保存：%s" % out_path)


def main():
    if not config.BAIDU_API_KEY or not config.BAIDU_SECRET_KEY:
        raise SystemExit("请先设置环境变量 BAIDU_API_KEY 和 BAIDU_SECRET_KEY（或编辑 config.py）")

    pdf_files = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "*.pdf")))
    if not pdf_files:
        raise SystemExit("当前目录下没有找到 PDF 文件")

    print("找到 %d 个 PDF 文件" % len(pdf_files))
    access_token = get_access_token()
    print("已获取 access_token")

    for pdf_path in pdf_files:
        try:
            ocr_pdf(access_token, pdf_path)
        except Exception as e:
            print("  [失败] %s：%s" % (pdf_path, e))
            continue


if __name__ == "__main__":
    main()
