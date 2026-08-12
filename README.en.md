# pdf_en2cn

> One-click English PDF → Chinese PDF converter: OCR → LLM translation → PDF rendering

**English | [简体中文](README.md)**

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)
![Version](https://img.shields.io/badge/version-0.0.5-orange)
![License](https://img.shields.io/badge/License-MIT-green)

Converts English PDF documents into well-typeset Chinese PDFs using [Baidu AI Cloud PaddleOCR-VL document parsing](https://ai.baidu.com/ai-doc/OCR/3mi73at9o) + OpenAI-compatible LLM APIs (e.g., DeepSeek), with support for tables, math formulas, and code blocks.

## ✨ Features

- 🖥️ **Two entry points**: Tkinter GUI + CLI one-shot pipeline
- 📄 **High-quality OCR**: PaddleOCR-VL document parsing that preserves Markdown structure, tables, and formulas
- 🌐 **LLM translation**: OpenAI-compatible APIs (DeepSeek / Zhipu / Qianfan…), chunked translation with automatic retry
- 🎨 **Chinese typesetting**: Typst renderer by default (native math, works offline), optional Edge headless rendering
- 📊 **Progress visibility**: GUI shows live progress and logs for the OCR / translation / rendering stages

## 📋 Table of Contents

- [Requirements](#-requirements)
- [Installation](#-installation)
- [Getting API Keys](#-getting-api-keys)
- [Quick Start](#-quick-start)
- [Output](#-output)
- [Project Structure](#-project-structure)
- [FAQ](#-faq)
- [License](#-license)

## 🖥️ Requirements

| Dependency | Description |
|---|---|
| Windows | Scripts and Edge paths are Windows-based |
| Python 3.8+ | 3.10+ recommended |
| Typst | PDF rendering (default; see Installation) |
| Baidu AI Cloud account | With the "Document Parsing" paid service enabled |
| LLM API key | Any OpenAI-compatible endpoint |

## 🔧 Installation

```bash
pip install -r requirements.txt
```

Install Typst (PDF rendering; either option works):

- Download the [Typst release](https://github.com/typst/typst/releases) (`x86_64-pc-windows-msvc.zip`), extract and place `typst.exe` in `D:\typst\` (the default lookup path), or in any directory and set the `TYPST_BIN` environment variable
- Or add `typst.exe` to your PATH (the script finds it automatically via `which`)

To switch back to Edge rendering, set `PDF_RENDERER=edge` (requires Microsoft Edge and network access to load the MathJax CDN).

## 🔑 Getting API Keys

Two kinds of API keys are required. Both can be configured in the GUI or via environment variables.

### 1. Baidu AI Cloud (OCR, paid)

1. Register/sign in to [Baidu AI Cloud](https://console.bce.baidu.com/) and complete real-name verification;
2. Go to the [OCR console](https://console.bce.baidu.com/ai/#/ai/ocr/overview/index) and enable the **"Document Parsing (PaddleOCR-VL)"** service following the wizard;
3. Create an application in the console (or use the default one) and note down the **API Key** and **Secret Key**;
4. Billing is based on pages/requests parsed; see the console [pricing page](https://cloud.baidu.com/doc/OCR/s/2lbwlpchfa).

### 2. LLM translation (pay-per-use)

Using DeepSeek as an example (the same applies to other OpenAI-compatible services):

1. Register at the [DeepSeek platform](https://platform.deepseek.com) and top up;
2. Go to "API Keys" → "Create API Key" and copy the key starting with `sk-` (shown only once; keep it safe);
3. API base: `https://api.deepseek.com`; common model: `deepseek-chat` (see the platform's model list).

### 3. Configure the keys

Environment variables are recommended (keeps keys out of the code):

```powershell
# Windows PowerShell
$env:BAIDU_API_KEY = "your Baidu API Key"
$env:BAIDU_SECRET_KEY = "your Baidu Secret Key"
$env:LLM_API_KEY = "your LLM API Key"

# Optional: LLM base URL and model name (defaults to DeepSeek)
$env:LLM_API_BASE = "https://api.deepseek.com"
$env:LLM_MODEL = "deepseek-chat"
```

Or edit `config.py` directly (all scripts read this single file).

## 🚀 Quick Start

### Option 1: GUI

```bash
python app.py
```

1. Enter API keys; 2. Add PDF files; 3. Choose an output directory (optional); 4. Click "开始转换" (Start).

### Option 2: CLI

```bash
# Process all PDFs in the current directory
python run_all.py

# Or specify files
python run_all.py a.pdf b.pdf
```

## 📁 Output

For each input `name.pdf`, the following files are generated in the output directory:

| File | Contents |
|---|---|
| `name.md` | English Markdown from OCR |
| `name_zh.md` | Chinese translated Markdown |
| `name_zh.pdf` | Chinese PDF (final output) |

## 🗂️ Project Structure

```
pdf_en2cn/
├── app.py            # Tkinter GUI
├── run_all.py        # CLI one-shot pipeline
├── ocr_convert.py    # PaddleOCR-VL: PDF → English Markdown
├── translate_md.py   # LLM: English Markdown → Chinese Markdown
├── md_to_pdf.py      # Renderer dispatcher (typst/edge) + Edge implementation
├── md_to_pdf_typst.py# Typst renderer: md → structured math AST → Typst → PDF
├── config.py         # Global config (keys/model/translation params, single source)
├── version.py        # Version info (single source)
└── requirements.txt
```

## ❓ FAQ

**Q: "Typst / Edge not found"?**
- Typst (default renderer): after installing, make sure `D:\typst\typst.exe` exists, or set `TYPST_BIN`
- Edge (when `PDF_RENDERER=edge`): install [Microsoft Edge](https://www.microsoft.com/edge), or edit the `EDGE_CANDIDATES` paths in `md_to_pdf.py`

**Q: OCR fails with "task submission error"?**
Make sure the "Document Parsing (PaddleOCR-VL)" service is enabled in your Baidu console and your account has sufficient balance.

**Q: Translation is slow?**
Translation time is dominated by the LLM's output tokens (Chinese output is roughly 1.5–2× the source token count), which is expected. Documents are chunked at `CHUNK_CHARS=100000` characters by default (tuned for models with 1M context / 384K output); small documents are translated in a single call. Adjust `CHUNK_CHARS` and `LLM_REQUEST_TIMEOUT` in `config.py` as needed.

**Q: Can translations be inconsistent across chunks?**
Each chunk is translated in an independent LLM call, so terminology may vary across chunk boundaries, and tables/lists may shift slightly at the edges — an inherent limitation of chunked translation. Increasing `CHUNK_CHARS` reduces the number of boundaries (default 100K characters; typical documents need only 1–3 chunks).

**Q: Formulas don't render correctly?**
The default Typst renderer supports math natively and works offline. When using the Edge renderer, formulas rely on the MathJax CDN, so network access is required.

## 📄 License

[MIT](LICENSE)
