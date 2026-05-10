---
name: pdf-to-md
description: Convert PDF files to Markdown and optionally translate to Korean. Use this skill whenever the user wants to convert a PDF to markdown, extract text from a PDF, translate a PDF, or run the datasheet pipeline. Triggers on phrases like "pdf to md", "convert this pdf", "pdf 번역", "pdf를 마크다운으로", "이 pdf 처리해", "pdf 변환", "datasheet 변환", or any mention of converting/translating PDF documents.
---

# PDF to Markdown Converter

Converts PDF files into Markdown, translates to Korean, and optionally extracts specs or builds a search index.

## Setup (first time only)

All scripts are bundled in this skill directory. On first use on a new machine:

```bash
SKILL_DIR="$(dirname "$(realpath "$0")")"   # or: the directory containing this SKILL.md
bash "$SKILL_DIR/setup.sh"
```

This creates `~/venvs/ds_rag/`, installs dependencies, and prepares `config/.env`. After setup, edit `config/.env` to add your API key.

If setup has already been done, skip to running commands.

## How to find the skill directory

The scripts live alongside this SKILL.md. Determine the path dynamically:

```bash
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
```

When running Python scripts, always `cd` to the skill directory first so relative imports (`_common.py`) and config paths work:

```bash
cd "$SKILL_DIR"
source ~/venvs/ds_rag/bin/activate
```

## Quick Reference

| What the user says | Command |
|---|---|
| PDF → Markdown only | `python 01_convert.py <file> [--mode text\|ocr\|pages]` |
| PDF → Markdown + Korean translation | Two steps below |
| Full pipeline (convert + translate + spec + index) | `bash run_pipeline.sh <file>` |

## Step-by-Step

### 1. Convert PDF to Markdown

```bash
cd "$SKILL_DIR"
source ~/venvs/ds_rag/bin/activate
python 01_convert.py <input.pdf> [--mode <mode>]
```

**Modes:**
- `text` (default) — PyMuPDF + pdfplumber. Fast, local. Best for text-heavy documents. Detects monospace fonts and wraps them as inline code.
- `ocr` — markitdown-ocr plugin. Uses vision model for embedded images.
- `pages` — Renders each page as PNG, analyzes with vision LLM. Best for complex layouts (datasheets, schematics). Slowest but most accurate for mixed content.

**Output:** `<stem>/<stem>.md` with images in `<stem>/assets/`

**Override output path:** `--output /path/to/output.md`

### 2. Translate to Korean (optional)

```bash
python 02_translate.py <input.md>
```

**Output:** `<input>.ko.md` in the same directory.

Options: `--output <path>`, `--max-chars 3000`, `--workers 8`

### 3. Full Pipeline (optional)

```bash
bash run_pipeline.sh <input.pdf> [--mode pages|text|ocr] [--skip-index]
```

Runs all 4 steps: convert -> translate -> extract spec (.xlsx) -> build vector index.

## Examples

User says: "이 PDF 마크다운으로 변환해"
```bash
cd "$SKILL_DIR" && source ~/venvs/ds_rag/bin/activate
python 01_convert.py <file>
```

User says: "이 PDF 번역까지 해줘"
```bash
cd "$SKILL_DIR" && source ~/venvs/ds_rag/bin/activate
python 01_convert.py <file>
python 02_translate.py <stem>/<stem>.md
```

User says: "datasheet 전체 파이프라인 돌려"
```bash
cd "$SKILL_DIR" && source ~/venvs/ds_rag/bin/activate
bash run_pipeline.sh <file>
```

User says: "텍스트 위주 문서야"
```bash
python 01_convert.py <file> --mode text
```

## Notes

- `--mode pages` requires API calls (Anthropic SDK). `--mode text` is fully local.
- For non-PDF files (docx, pptx, xlsx), `01_convert.py` falls back to markitdown automatically.
- The convert script detects monospace fonts (Courier, Consolas, Monaco, etc.) and wraps them in inline code backticks.
- If `config/.env` is missing, copy from `.env.example` first.
