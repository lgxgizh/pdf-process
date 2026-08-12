# pdf_en2cn

> 英文 PDF → 中文 PDF 一键转换工具：OCR 识别 → 大模型翻译 → PDF 渲染

**[English](README.en.md) | 简体中文**

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)
![Version](https://img.shields.io/badge/version-0.0.5-orange)
![License](https://img.shields.io/badge/License-MIT-green)

基于 [百度智能云 PaddleOCR-VL 文档解析](https://ai.baidu.com/ai-doc/OCR/3mi73at9o) + OpenAI 兼容大模型接口（如 DeepSeek），把英文 PDF 文档转换成排版良好的中文 PDF，支持表格、公式、代码块。

## ✨ 功能特性

- 🖥️ **双入口**：Tkinter 图形界面 + 命令行一键流水线
- 📄 **高质量 OCR**：PaddleOCR-VL 文档解析，保留 Markdown 结构与表格/公式
- 🌐 **大模型翻译**：OpenAI 兼容接口（DeepSeek / 智谱 / 千帆…），分块翻译 + 失败自动重试
- 🎨 **中文排版 PDF**：默认 Typst 渲染（公式原生支持、离线可用），可选 Edge 无头渲染
- 📊 **进度可视化**：GUI 实时显示 OCR / 翻译 / 渲染各阶段进度与日志

## 📋 目录

- [环境要求](#-环境要求)
- [安装](#-安装)
- [获取 API 密钥](#-获取-api-密钥)
- [快速开始](#-快速开始)
- [输出说明](#-输出说明)
- [项目结构](#-项目结构)
- [常见问题](#-常见问题)
- [许可证](#-许可证)

## 🖥️ 环境要求

| 依赖 | 说明 |
|---|---|
| Windows | 脚本与 Edge 路径基于 Windows |
| Python 3.8+ | 建议 3.10+ |
| Typst | PDF 渲染（默认方案，见安装） |
| 百度智能云账号 | 开通「文档解析」付费服务 |
| 大模型 API Key | 任一 OpenAI 兼容接口 |

## 🔧 安装

```bash
pip install -r requirements.txt
```

安装 Typst（PDF 渲染，二选一）：

- 下载 [Typst 发布包](https://github.com/typst/typst/releases)（`x86_64-pc-windows-msvc.zip`），解压后将 `typst.exe` 放到 `D:\typst\`（默认查找路径），或放到任意目录并设置环境变量 `TYPST_BIN`
- 也可将 `typst.exe` 加入 PATH（脚本会通过 `which` 自动找到）

切换回 Edge 渲染：设置 `PDF_RENDERER=edge`（需要 Microsoft Edge 且联网加载 MathJax CDN）。

## 🔑 获取 API 密钥

本工具需要两类密钥，均可在界面或环境变量中配置。

### 1. 百度智能云（OCR，付费）

1. 注册/登录 [百度智能云](https://console.bce.baidu.com/) 并完成实名认证；
2. 进入 [文字识别控制台](https://console.bce.baidu.com/ai/#/ai/ocr/overview/index)，首次使用按引导**开通「文档解析（PaddleOCR-VL）」**服务；
3. 在控制台创建应用（或使用默认应用），记下 **API Key** 和 **Secret Key**；
4. 计费按解析页数/次数，具体价格见控制台 [价格说明](https://cloud.baidu.com/doc/OCR/s/2lbwlpchfa)。

### 2. 大模型翻译（按量付费）

以 DeepSeek 为例（其他 OpenAI 兼容服务同理）：

1. 注册 [DeepSeek 开放平台](https://platform.deepseek.com) 并充值；
2. 进入「API Keys」→「创建 API Key」，复制形如 `sk-xxxx` 的密钥（仅显示一次，请妥善保存）；
3. 接口地址：`https://api.deepseek.com`；常用模型：`deepseek-chat`（详见平台模型列表）。

### 3. 配置密钥

环境变量方式（推荐，避免密钥写进代码）：

```powershell
# Windows PowerShell
$env:BAIDU_API_KEY = "你的百度API Key"
$env:BAIDU_SECRET_KEY = "你的百度Secret Key"
$env:LLM_API_KEY = "你的大模型API Key"

# 可选：大模型接口与模型名（默认 DeepSeek）
$env:LLM_API_BASE = "https://api.deepseek.com"
$env:LLM_MODEL = "deepseek-chat"
```

或编辑 `config.py` 直接填入（所有脚本统一读取该文件）。

## 🚀 快速开始

### 方式一：图形界面

```bash
python app.py
```

1. 填写密钥；2. 添加 PDF 文件；3. 选择输出目录（可留空）；4. 点击「开始转换」。

### 方式二：命令行

```bash
# 处理当前目录全部 PDF
python run_all.py

# 或指定文件
python run_all.py a.pdf b.pdf
```

## 📁 输出说明

对每个输入 `name.pdf`，在输出目录生成：

| 文件 | 内容 |
|---|---|
| `name.md` | OCR 识别的英文 Markdown |
| `name_zh.md` | 中文翻译 Markdown |
| `name_zh.pdf` | 中文 PDF（最终产物） |

## 🗂️ 项目结构

```
pdf_en2cn/
├── app.py            # Tkinter 图形界面
├── run_all.py        # 命令行一键流水线
├── ocr_convert.py    # PaddleOCR-VL：PDF → 英文 Markdown
├── translate_md.py   # 大模型：英文 Markdown → 中文 Markdown
├── md_to_pdf.py      # 渲染调度（typst/edge）+ Edge 渲染实现
├── md_to_pdf_typst.py# Typst 渲染：md → 结构化公式 AST → Typst → PDF
├── config.py         # 全局配置（密钥/模型/翻译参数，单一来源）
├── version.py        # 版本信息（单一来源）
└── requirements.txt
```

## ❓ 常见问题

**Q：提示找不到 Typst / Edge？**
- Typst（默认渲染器）：下载安装后确认 `D:\typst\typst.exe` 存在，或设置 `TYPST_BIN`
- Edge（`PDF_RENDERER=edge` 时）：安装 [Microsoft Edge](https://www.microsoft.com/edge)，或修改 `md_to_pdf.py` 中的 `EDGE_CANDIDATES` 路径

**Q：OCR 报「提交解析任务失败」？**
确认百度控制台已开通「文档解析（PaddleOCR-VL）」服务且账号余额充足。

**Q：翻译很慢？**
翻译耗时主要取决于大模型的输出 token 数（中文输出约为原文 1.5~2 倍 token），属正常现象。默认按 `CHUNK_CHARS=100000` 字符分块（适配 1M 上下文/384K 输出的模型），小文档为单次调用；可调整 `config.py` 中的 `CHUNK_CHARS` 与 `LLM_REQUEST_TIMEOUT`。

**Q：跨块翻译可能不一致？**
每个翻译块独立调用大模型，跨块处的术语翻译可能前后不一致，表格/列表在块边界可能轻微错位，属分块翻译的固有局限；`CHUNK_CHARS` 调大可减少边界数量（默认 10 万字符，一般文档 1~3 块）。

**Q：公式显示不正常？**
默认 Typst 渲染原生支持公式，离线可用；如改用 Edge 渲染，则依赖联网加载 MathJax CDN。

## 📄 许可证

[MIT](LICENSE)
