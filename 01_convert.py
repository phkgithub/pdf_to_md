#!/usr/bin/env python3
"""
01_convert.py — PDF/DOCX/PPTX → Markdown 변환

3가지 모드 지원:
  --mode text   : LLM 호출 없이 텍스트만 추출 (가장 빠름, 보안 최강)
  --mode ocr    : 임베디드 이미지 OCR (markitdown-ocr 플러그인)
  --mode pages  : 페이지 통째 렌더링 → 비전 LLM 분석 (datasheet 권장)

사용 예:
  python 01_convert.py datasheet.pdf
  python 01_convert.py datasheet.pdf --mode pages
  python 01_convert.py datasheet.pdf --mode pages --dpi 200
"""
from __future__ import annotations
import sys
import base64
import argparse
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import get_anthropic_client, get_llm_config, print_provider_banner


VISION_PROMPT = """You are analyzing one page of a PDF document.
Output the page content as clean Markdown with these rules:
- Preserve ALL technical terms, identifiers, codes, and symbols verbatim
- Convert tables into Markdown tables with original column headers
- For diagrams or figures, describe the structure and key elements
- Keep all numeric values with units exactly as printed
- Do NOT translate; keep the original language
- If the page is mostly prose, render as paragraphs with proper headings
- Output ONLY the markdown content, no preamble
"""


def convert_text_only(src: Path, out: Path) -> None:
    """모드 A: pdfminer 로컬 텍스트 추출만. LLM 호출 없음."""
    from markitdown import MarkItDown
    md = MarkItDown()
    print(f"  텍스트 모드 변환 중...")
    result = md.convert(str(src))
    out.write_text(result.text_content, encoding="utf-8")


def convert_with_ocr(src: Path, out: Path) -> None:
    """모드 B: markitdown-ocr 플러그인 (OpenAI 클라이언트 필요)."""
    from markitdown import MarkItDown
    from _common import get_openai_client
    client = get_openai_client()
    _, _, _, vision_model = get_llm_config()

    md = MarkItDown(
        enable_plugins=True,
        llm_client=client,
        llm_model=vision_model,
        llm_prompt=VISION_PROMPT,
    )
    print(f"  OCR 모드 변환 중 (vision_model={vision_model})...")
    result = md.convert(str(src))
    out.write_text(result.text_content, encoding="utf-8")


def analyze_image_with_vision(client, model: str, image_path: str) -> str:
    """Anthropic 비전 API로 이미지 분석."""
    with open(image_path, "rb") as f:
        img_data = base64.b64encode(f.read()).decode("utf-8")

    ext = Path(image_path).suffix.lower()
    media_type = "image/png" if ext == ".png" else "image/jpeg"

    resp = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {
                    "type": "base64",
                    "media_type": media_type,
                    "data": img_data,
                }},
                {"type": "text", "text": VISION_PROMPT},
            ],
        }],
        temperature=0.1,
    )
    return resp.content[0].text


def convert_pages(src: Path, out: Path, dpi: int = 300) -> None:
    """모드 C: 페이지 통째 PNG 렌더링 → 비전 LLM 분석. Datasheet 권장."""
    from pdf2image import convert_from_path

    if src.suffix.lower() != ".pdf":
        raise ValueError("--mode pages는 PDF 파일에서만 지원됩니다.")

    pages_dir = src.parent / f"{src.stem}_pages"
    pages_dir.mkdir(exist_ok=True)

    # Step 1: PDF → PNG
    print(f"  [1/2] PDF → PNG 렌더링 (dpi={dpi})...")
    t0 = time.time()
    pages = convert_from_path(
        str(src),
        dpi=dpi,
        fmt="png",
        output_folder=str(pages_dir),
        paths_only=True,
    )
    print(f"        {len(pages)}페이지 ({time.time()-t0:.1f}s)")

    # Step 2: 각 페이지 → 비전 LLM
    client = get_anthropic_client()
    _, _, _, vision_model = get_llm_config()

    print(f"  [2/2] 페이지별 비전 분석 (model={vision_model})...")
    parts = []
    for i, png in enumerate(pages, 1):
        t0 = time.time()
        try:
            result = analyze_image_with_vision(client, vision_model, png)
            parts.append(f"\n\n---\n\n## Page {i}\n\n{result}")
            print(f"    page {i:3d}/{len(pages)} ✓ ({time.time()-t0:.1f}s)")
        except Exception as e:
            parts.append(f"\n\n---\n\n## Page {i}\n\n[ERROR: {e}]")
            print(f"    page {i:3d}/{len(pages)} ✗ {e}")

    out.write_text("".join(parts), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="PDF/Office → Markdown 변환")
    ap.add_argument("input", help="입력 파일 (.pdf/.docx/.pptx/.xlsx)")
    ap.add_argument(
        "--mode",
        choices=["text", "ocr", "pages"],
        default="text",
        help="변환 모드 (기본: text). datasheet는 pages 권장",
    )
    ap.add_argument("--dpi", type=int, default=300, help="pages 모드의 렌더링 DPI")
    ap.add_argument("--output", help="출력 .md 경로 (기본: 입력파일과 같은 위치)")
    args = ap.parse_args()

    src = Path(args.input).expanduser().resolve()
    if not src.exists():
        sys.exit(f"❌ 파일이 없습니다: {src}")

    out = Path(args.output).expanduser() if args.output else src.with_suffix(".md")
    out.parent.mkdir(parents=True, exist_ok=True)

    print(f"📄 입력 : {src}")
    print(f"📝 출력 : {out}")
    print(f"⚙️  모드 : {args.mode}")
    if args.mode != "text":
        print_provider_banner()

    t_start = time.time()
    if args.mode == "text":
        convert_text_only(src, out)
    elif args.mode == "ocr":
        convert_with_ocr(src, out)
    elif args.mode == "pages":
        convert_pages(src, out, dpi=args.dpi)

    elapsed = time.time() - t_start
    size_kb = out.stat().st_size / 1024
    print(f"\n✅ 완료: {out} ({size_kb:.1f} KB, {elapsed:.1f}s)")


if __name__ == "__main__":
    main()
