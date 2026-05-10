#!/usr/bin/env python3
"""
01_convert.py — PDF/DOCX/PPTX → Markdown 변환

3가지 모드 지원:
  --mode text   : PyMuPDF + pdfplumber로 텍스트/이미지/표 추출 (빠름, 로컬)
  --mode ocr    : 임베디드 이미지 OCR (markitdown-ocr 플러그인)
  --mode pages  : 페이지 통째 렌더링 → 비전 LLM 분석 (복잡한 레이아웃 권장)

출력 구조:
  input.pdf → input/input.md, input/assets/fig_*.png

사용 예:
  python 01_convert.py datasheet.pdf
  python 01_convert.py datasheet.pdf --mode pages
  python 01_convert.py datasheet.pdf --mode pages --dpi 200
  python 01_convert.py datasheet.pdf --output /path/to/output.md
"""
from __future__ import annotations

import sys
import base64
import argparse
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import get_anthropic_client, get_llm_config, print_provider_banner


# ---------------------------------------------------------------------------
# Vision prompt (pages / ocr 모드)
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# 출력 경로 관리
# ---------------------------------------------------------------------------

@dataclass
class OutputPaths:
    base_dir: Path
    md_file: Path
    assets_dir: Path


def resolve_output_paths(src: Path, output_arg: str | None) -> OutputPaths:
    """입력 파일과 --output 인자로 출력 경로 결정.

    기본: input.pdf → input/input.md, input/assets/
    --output 지정 시: 해당 경로를 기준으로 assets/ 생성
    """
    if output_arg:
        out = Path(output_arg).expanduser().resolve()
        if out.suffix == ".md":
            base_dir = out.parent
            md_file = out
        else:
            base_dir = out
            md_file = out / f"{src.stem}.md"
    else:
        base_dir = src.parent / src.stem
        md_file = base_dir / f"{src.stem}.md"

    return OutputPaths(
        base_dir=base_dir,
        md_file=md_file,
        assets_dir=base_dir / "assets",
    )


# ---------------------------------------------------------------------------
# 이미지 레지스트리 (중복 제거)
# ---------------------------------------------------------------------------

class ImageRegistry:
    """xref 기반 이미지 중복 제거 + 자동 넘버링."""

    def __init__(self, assets_dir: Path) -> None:
        self._assets_dir = assets_dir
        self._xref_to_name: dict[int, str] = {}
        self._counter = 0

    def register(self, xref: int, image_data: bytes, ext: str) -> str:
        """이미지 등록. 파일명(예: fig_001.png) 반환. 같은 xref는 중복 저장 안함."""
        if xref in self._xref_to_name:
            return self._xref_to_name[xref]

        self._counter += 1
        name = f"fig_{self._counter:03d}.{ext}"
        (self._assets_dir / name).write_bytes(image_data)
        self._xref_to_name[xref] = name
        return name


# ---------------------------------------------------------------------------
# 표 → 마크다운 변환
# ---------------------------------------------------------------------------

def table_to_markdown(rows: list[list[str | None]]) -> str:
    """pdfplumber 표 행을 마크다운 테이블 문자열로 변환."""
    if not rows:
        return ""

    cleaned = []
    for row in rows:
        cleaned.append([
            (cell or "").replace("|", "\\|").strip() for cell in row
        ])

    # 빈 행 제거
    cleaned = [r for r in cleaned if any(c for c in r)]

    if not cleaned:
        return ""

    ncols = max(len(r) for r in cleaned)
    for r in cleaned:
        while len(r) < ncols:
            r.append("")

    lines = []
    header = cleaned[0]
    lines.append("| " + " | ".join(header) + " |")
    lines.append("| " + " | ".join("---" for _ in header) + " |")
    for row in cleaned[1:]:
        lines.append("| " + " | ".join(row) + " |")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# bbox 겹침 검사 (텍스트/표 중복 제거용)
# ---------------------------------------------------------------------------

def bbox_overlap_y(a: tuple[float, ...], b: tuple[float, ...], threshold: float = 5.0) -> bool:
    """두 bbox가 y축으로 겹치는지 검사."""
    return not (a[3] < b[1] - threshold or b[3] < a[1] - threshold)


# ---------------------------------------------------------------------------
# 모드 A: text (PyMuPDF + pdfplumber)
# ---------------------------------------------------------------------------

def convert_text_rich(src: Path, paths: OutputPaths) -> None:
    """PyMuPDF로 텍스트+이미지, pdfplumber로 표 추출. LLM 호출 없음."""
    import fitz
    import pdfplumber

    # 비-PDF 파일은 markitdown으로 폴백
    if src.suffix.lower() != ".pdf":
        _convert_non_pdf(src, paths)
        return

    doc = fitz.open(str(src))
    registry = ImageRegistry(paths.assets_dir)
    all_parts: list[str] = []

    total_pages = len(doc)
    print(f"  텍스트 모드 변환 중... ({total_pages}페이지)")

    with pdfplumber.open(str(src)) as pdf:
        for page_idx in range(total_pages):
            fitz_page = doc[page_idx]
            plumber_page = pdf.pages[page_idx]

            # 1. PyMuPDF에서 정렬된 블록 가져오기
            page_dict = fitz_page.get_text("dict", sort=True)
            blocks = page_dict.get("blocks", [])

            # 2. pdfplumber에서 표 + bbox 가져오기
            table_objects = []
            try:
                for table in plumber_page.find_tables():
                    rows = table.extract()
                    md_table = table_to_markdown(rows)
                    if md_table:
                        table_objects.append((table.bbox, md_table))
            except Exception:
                pass

            # 3. 표 bbox와 겹치는 텍스트 블록 제거
            table_bboxes = [t[0] for t in table_objects]
            filtered_blocks = []
            for block in blocks:
                if block.get("type") == 0:  # 텍스트 블록
                    block_bbox = tuple(block["bbox"])
                    overlaps = any(
                        bbox_overlap_y(block_bbox, tb) for tb in table_bboxes
                    )
                    if not overlaps:
                        filtered_blocks.append(block)
                    continue
                filtered_blocks.append(block)

            # 4. 콘텐츠를 y-position으로 정렬
            content_items: list[tuple[float, str]] = []

            for block in filtered_blocks:
                y = block["bbox"][1]
                if block.get("type") == 0:  # 텍스트
                    text = _extract_block_text(block)
                    if text.strip():
                        content_items.append((y, text))
                elif block.get("type") == 1:  # 이미지
                    img_block = _extract_image_block(
                        fitz_page, block, doc, registry
                    )
                    if img_block:
                        content_items.append((y, img_block))

            # 표 삽입
            for tb_bbox, tb_md in table_objects:
                content_items.append((tb_bbox[1], tb_md))

            content_items.sort(key=lambda x: x[0])

            # 5. 페이지 출력
            page_parts: list[str] = [f"\n\n---\n\n## Page {page_idx + 1}\n"]
            for _, content in content_items:
                page_parts.append(content)

            all_parts.append("\n\n".join(page_parts))
            print(f"    page {page_idx + 1:3d}/{total_pages} ✓")

    doc.close()

    md_text = "\n".join(all_parts).strip() + "\n"
    paths.md_file.write_text(md_text, encoding="utf-8")


_MONO_KEYWORDS = ("courier", "consol", "monaco", "menlo", "mono", "sourcecode",
                   "inconsolata", "fira", "jetbrains", "hack", "iosevka", "dejavu sans mono")


def _is_monospace(font_name: str) -> bool:
    lower = font_name.lower()
    return any(kw in lower for kw in _MONO_KEYWORDS)


def _extract_block_text(block: dict) -> str:
    """PyMuPDF 텍스트 블록에서 텍스트 추출. 모노스페이스 폰트를 코드로 감싼다."""
    lines: list[str] = []

    for line in block.get("lines", []):
        spans_text: list[str] = []
        for span in line.get("spans", []):
            text = span.get("text", "").strip()
            if not text:
                continue
            font = span.get("font", "")
            flags = span.get("flags", 0)
            is_bold = bool(flags & 2 ** 4)

            if _is_monospace(font):
                text = f"`{text}`"
            elif is_bold:
                text = f"**{text}**"
            spans_text.append(text)

        if spans_text:
            lines.append(" ".join(spans_text))

    return "\n\n".join(lines)


def _extract_image_block(
    page, block: dict, doc, registry: ImageRegistry
) -> str | None:
    """PyMuPDF 이미지 블록 → assets 저장 + wikilink 반환."""
    # 너무 작은 이미지(마스크, 글머리 기호 등) 무시
    w = block.get("width", 0)
    h = block.get("height", 0)
    if w < 20 or h < 20:
        return None

    try:
        img_data = block.get("image")
        if isinstance(img_data, (bytes, bytearray)) and len(img_data) > 100:
            ext = block.get("ext", "png")
            if ext not in ("png", "jpeg", "jpg"):
                ext = "png"
            img_hash = hash(img_data[:1024])
            name = registry.register(img_hash, bytes(img_data), ext)
            return f"![[assets/{name}]]"
    except Exception:
        pass
    return None


def _convert_non_pdf(src: Path, paths: OutputPaths) -> None:
    """비-PDF 파일은 markitdown으로 처리."""
    from markitdown import MarkItDown

    md = MarkItDown()
    print(f"  비-PDF 파일 변환 중 (markitdown)...")
    result = md.convert(str(src))
    paths.md_file.write_text(result.text_content, encoding="utf-8")


# ---------------------------------------------------------------------------
# 모드 B: OCR (markitdown-ocr)
# ---------------------------------------------------------------------------

def convert_with_ocr(src: Path, paths: OutputPaths) -> None:
    """markitdown-ocr 플러그인 (OpenAI 클라이언트 필요)."""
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
    paths.md_file.write_text(result.text_content, encoding="utf-8")


# ---------------------------------------------------------------------------
# 모드 C: pages (비전 LLM)
# ---------------------------------------------------------------------------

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


def convert_pages(src: Path, paths: OutputPaths, dpi: int = 300) -> None:
    """페이지 통째 PNG 렌더링 → 비전 LLM 분석."""
    from pdf2image import convert_from_path

    if src.suffix.lower() != ".pdf":
        raise ValueError("--mode pages는 PDF 파일에서만 지원됩니다.")

    # Step 1: PDF → PNG (assets에 저장)
    print(f"  [1/2] PDF → PNG 렌더링 (dpi={dpi})...")
    t0 = time.time()
    pil_pages = convert_from_path(str(src), dpi=dpi, fmt="png")

    page_paths: list[str] = []
    for i, pil_img in enumerate(pil_pages, 1):
        png_name = f"page_{i:03d}.png"
        png_path = paths.assets_dir / png_name
        pil_img.save(str(png_path))
        page_paths.append(str(png_path))

    print(f"        {len(page_paths)}페이지 ({time.time()-t0:.1f}s)")

    # Step 2: 각 페이지 → 비전 LLM
    client = get_anthropic_client()
    _, _, _, vision_model = get_llm_config()

    print(f"  [2/2] 페이지별 비전 분석 (model={vision_model})...")
    parts = []
    for i, png in enumerate(page_paths, 1):
        t0 = time.time()
        try:
            result = analyze_image_with_vision(client, vision_model, png)
            wikilink = f"![[assets/page_{i:03d}.png]]"
            parts.append(
                f"\n\n---\n\n## Page {i}\n\n{wikilink}\n\n{result}"
            )
            print(f"    page {i:3d}/{len(page_paths)} ✓ ({time.time()-t0:.1f}s)")
        except Exception as e:
            parts.append(f"\n\n---\n\n## Page {i}\n\n[ERROR: {e}]")
            print(f"    page {i:3d}/{len(page_paths)} ✗ {e}")

    paths.md_file.write_text("".join(parts), encoding="utf-8")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="PDF/Office → Markdown 변환")
    ap.add_argument("input", help="입력 파일 (.pdf/.docx/.pptx/.xlsx)")
    ap.add_argument(
        "--mode",
        choices=["text", "ocr", "pages"],
        default="text",
        help="변환 모드 (기본: text). 복잡한 레이아웃은 pages 권장",
    )
    ap.add_argument("--dpi", type=int, default=300, help="pages 모드의 렌더링 DPI")
    ap.add_argument("--output", help="출력 경로 (기본: <stem>/<stem>.md)")
    args = ap.parse_args()

    src = Path(args.input).expanduser().resolve()
    if not src.exists():
        sys.exit(f"❌ 파일이 없습니다: {src}")

    paths = resolve_output_paths(src, args.output)
    paths.base_dir.mkdir(parents=True, exist_ok=True)
    paths.assets_dir.mkdir(parents=True, exist_ok=True)

    print(f"📄 입력   : {src}")
    print(f"📝 출력   : {paths.md_file}")
    print(f"📁 assets : {paths.assets_dir}")
    print(f"⚙️  모드   : {args.mode}")
    if args.mode != "text":
        print_provider_banner()

    t_start = time.time()
    if args.mode == "text":
        convert_text_rich(src, paths)
    elif args.mode == "ocr":
        convert_with_ocr(src, paths)
    elif args.mode == "pages":
        convert_pages(src, paths, dpi=args.dpi)

    elapsed = time.time() - t_start
    size_kb = paths.md_file.stat().st_size / 1024
    asset_count = len(list(paths.assets_dir.iterdir()))
    print(f"\n✅ 완료: {paths.md_file} ({size_kb:.1f} KB, {asset_count} assets, {elapsed:.1f}s)")


if __name__ == "__main__":
    main()
