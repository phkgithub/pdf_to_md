# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Datasheet RAG pipeline: converts English/Chinese electronic datasheet PDFs into Korean markdown, structured spec spreadsheets, and a searchable vector knowledge base. Targets ASIC/RTL engineers who need Korean-language access to semiconductor documentation.

## Commands

```bash
# Setup (first time)
bash setup.sh                          # creates ~/venvs/ds_rag/, installs deps, copies config/.env

# Activate venv
source ~/venvs/ds_rag/bin/activate

# Full pipeline (1 PDF, all steps)
bash run_pipeline.sh datasheets/vendors/ti/ADS1256/ADS1256.pdf
bash run_pipeline.sh spec.pdf --mode text          # text-only docs
bash run_pipeline.sh datasheet.pdf --skip-index    # skip indexing

# Individual scripts (all run from project root)
python 01_convert.py datasheet.pdf --mode pages    # PDF → MD (3 modes: text|ocr|pages)
python 02_translate.py datasheet.md                # MD → Korean .ko.md
python 03_extract_spec.py datasheet.ko.md          # Korean MD → .xlsx (4 sheets)
python 04_build_index.py                           # full reindex of ./datasheets
python 04_build_index.py --add file.ko.md          # add single file
python 04_build_index.py --reset                   # wipe and rebuild index
python 05_query.py "question here"                 # single-shot RAG query
python 05_query.py -i                              # interactive query mode
python 06_chat.py                                  # multi-turn conversational RAG
```

No test suite or linter is configured. No build step required — these are standalone Python scripts.

## Architecture

### Pipeline Flow

```
PDF → 01_convert.py → .md (original language)
     → 02_translate.py → .ko.md (Korean, glossary-applied)
     → 03_extract_spec.py → .spec.xlsx (pins/registers/bit_fields/timing)
     → 04_build_index.py → ChromaDB vector index
       → 05_query.py / 06_chat.py (RAG query against index)
```

Each numbered script is independent and produces its own output file. `run_pipeline.sh` chains them sequentially, skipping steps whose output already exists.

### Dual LLM Provider (`_common.py`)

All LLM calls go through `_common.py`, which reads `LLM_PROVIDER` from env to switch between:
- **GLM** (Z.ai API) — `glm-4.6` text, `glm-4.5v` vision. Data sent to Z.ai servers.
- **Ollama** (local) — `qwen2.5:7b` text, `qwen2.5vl:7b` vision. All processing stays local.

`get_llm_config()` returns `(api_key, base_url, text_model, vision_model)` regardless of provider. Every script imports from `_common.py` — never call the OpenAI client directly.

### Embedding Model

`dragonkue/snowflake-arctic-embed-l-v2.0-ko` (568M params, ~1.2GB FP16). Runs locally via HuggingFace. First download takes 1-5 minutes. Query instruction prefix: `"query: "`, documents have no prefix.

### Key Design Decisions

- **Chunking**: Both translation and extraction split markdown by heading boundaries (`#`/`##`/`###`) to avoid cutting tables or code blocks mid-way. Oversized sections are further split at paragraph boundaries.
- **Spec extraction** (`03_extract_spec.py`): Sends each chunk to LLM requesting structured JSON, merges results with deduplication by composite key (e.g., pin name+number, register name+address). Gracefully handles JSON parse failures.
- **Glossary**: `config/glossary.md` is auto-loaded by `02_translate.py` for ASIC domain term consistency. If missing, a minimal inline glossary is used.
- **Index storage**: ChromaDB persistent client at `./datasheets/.chromadb`. Only `.ko.md` files are indexed.

### Config Location

Environment config lives at `config/.env` (not project root). The `.env.example` at root is a template; `setup.sh` copies it to `config/.env`.

## Environment Requirements

- Python 3.10+, 16GB RAM recommended
- `poppler-utils` (system package for pdf2image)
- `config/.env` with `ZAI_API_KEY` set (for GLM mode)
- For Ollama: `ollama pull qwen2.5:7b && ollama pull qwen2.5vl:7b`
