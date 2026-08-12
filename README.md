# PDF 中文转换工具

将英文 PDF 一键转换为中文 PDF：**PDF → OCR → 大模型翻译 → PDF**。

## 功能

- 使用百度智能云「文档解析（PaddleOCR-VL）」将 PDF 识别为英文 Markdown
- 使用大模型（OpenAI 兼容接口，如 DeepSeek）将 Markdown 翻译为简体中文
- 使用 Microsoft Edge 无头模式将中文 Markdown 渲染为 PDF（支持表格、公式 MathJax、代码块）
- 提供图形界面（Tkinter）和命令行两种使用方式

## 安装

```bash
pip install -r requirements.txt
```

依赖系统：Windows + Microsoft Edge（`md_to_pdf.py` 依赖）。

## 密钥配置

以下 API 密钥必须在使用前配置，推荐通过环境变量设置（也支持直接修改脚本顶部配置区）：

| 环境变量 | 用途 | 获取地址 |
|---|---|---|
| `BAIDU_API_KEY` / `BAIDU_SECRET_KEY` | PaddleOCR-VL 文档解析 | https://console.bce.baidu.com/ai/#/ai/ocr/overview/index |
| `LLM_API_KEY` | 大模型翻译（OpenAI 兼容） | 如 https://platform.deepseek.com |

```bash
# Windows PowerShell
$env:BAIDU_API_KEY = "your_baidu_api_key"
$env:BAIDU_SECRET_KEY = "your_baidu_secret_key"
$env:LLM_API_KEY = "your_llm_api_key"

# 可选：接口地址与模型名
$env:LLM_API_BASE = "https://api.deepseek.com"
$env:LLM_MODEL = "deepseek-chat"
```

## 使用

### 图形界面

```bash
python app.py
```

依次填写密钥 → 添加 PDF 文件 → 选择输出目录 → 点击「开始转换」。

### 命令行

处理当前目录全部 PDF：

```bash
python run_all.py
```

处理指定文件：

```bash
python run_all.py a.pdf b.pdf
```

## 模块说明

| 模块 | 作用 |
|---|---|
| `app.py` | Tkinter 图形界面（支持多文件、进度条、日志） |
| `ocr_convert.py` | 调用百度 PaddleOCR-VL 接口，PDF → 英文 Markdown |
| `translate_md.py` | 调用大模型翻译接口，英文 Markdown → 中文 Markdown（分块翻译，自动断点重试） |
| `md_to_pdf.py` | Markdown → HTML（含 CSS/MathJax）→ Edge 无头打印 PDF |
| `run_all.py` | 命令行一键流水线 |

## 输出

对每个输入 `name.pdf` 生成：

- `name.md` — OCR 识别的英文 Markdown
- `name_zh.md` — 中文翻译 Markdown
- `name_zh.pdf` — 中文 PDF

## 注意事项

- 百度 PaddleOCR-VL 为付费服务，请先在控制台开通对应权限。
- 大文件翻译耗时较长，`translate_md.py` 会按块翻译并在失败时自动重试。
- 翻译质量取决于所选模型，建议使用能力较强的模型。
