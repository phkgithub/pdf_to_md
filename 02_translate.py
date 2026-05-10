#!/usr/bin/env python3
"""
02_translate.py — Markdown → 한국어 번역

특징:
- 헤딩 단위 청크 분할 (표/코드블록 절단 방지)
- ASIC 도메인 용어집 기반 일관성 확보
- 신호명/핀명/단위 원문 보존
- 병렬 처리 + tqdm 진행률 표시

사용 예:
  python 02_translate.py datasheet.md
  python 02_translate.py datasheet.md --output datasheet.ko.md
  python 02_translate.py datasheet.md --max-chars 3000
  python 02_translate.py datasheet.md --workers 8
"""
from __future__ import annotations
import sys
import re
import time
import argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).parent))
from _common import get_anthropic_client, get_llm_config, print_provider_banner


def load_glossary() -> str:
    """config/glossary.md를 읽어서 프롬프트에 포함할 텍스트 반환."""
    glossary_path = Path(__file__).resolve().parent / "config" / "glossary.md"
    if not glossary_path.exists():
        return ""
    return glossary_path.read_text(encoding="utf-8")


TRANSLATE_PROMPT_BASE = """다음은 문서의 일부분이다.
한국어로 번역하되 반드시 다음 규칙을 지켜라:

1. 전문 용어, 식별자, 코드, 수식은 원문 그대로 유지
2. 약어는 처음 등장 시 "한국어 풀이(원문 약어)" 형태, 이후엔 약어만
3. 단위와 수치는 원문 그대로 (3.3V, 100MHz, 10ns 등)
4. Markdown 표 구조 절대 변경 금지 — | 와 --- 정렬 보존
5. 코드 블록(```) 안의 내용은 번역하지 말 것
6. 헤딩 레벨(#, ##, ###)은 원문과 동일하게 유지
7. 페이지 구분선(---)과 Page N 헤더는 그대로 유지
8. 아래 용어집을 참고하여 일관성 있게 번역할 것

{glossary_section}

번역 대상:
---
{chunk}
---
번역 결과만 출력하라. 설명이나 주석 금지."""


def make_translate_prompt(chunk: str, glossary_text: str) -> str:
    """glossary 유무에 따라 프롬프트 생성."""
    if glossary_text:
        glossary_section = f"=== 도메인 용어집 ===\n{glossary_text}\n=== 용어집 끝 ==="
    else:
        glossary_section = """용어집이 제공되지 않았습니다. 원문의 전문 용어는 문맥에 맞게 자연스럽게 번역하세요."""

    return TRANSLATE_PROMPT_BASE.format(
        glossary_section=glossary_section,
        chunk=chunk,
    )


def split_markdown(text: str, max_chars: int = 4000) -> list[str]:
    """
    헤딩 단위로 자르되, 너무 길면 단락 단위로 추가 분할.
    표나 코드블록이 중간에 잘리지 않도록 보호.
    """
    sections = re.split(r'(?=^#{1,6}\s)', text, flags=re.MULTILINE)
    chunks: list[str] = []
    buf = ""

    for sec in sections:
        if len(buf) + len(sec) < max_chars:
            buf += sec
        else:
            if buf:
                chunks.append(buf)
                buf = ""
            if len(sec) > max_chars:
                paras = sec.split("\n\n")
                sub = ""
                for p in paras:
                    if len(sub) + len(p) + 2 < max_chars:
                        sub += p + "\n\n"
                    else:
                        if sub:
                            chunks.append(sub)
                        sub = p + "\n\n"
                if sub:
                    chunks.append(sub)
            else:
                buf = sec

    if buf:
        chunks.append(buf)
    return chunks


def translate_chunk(idx: int, client, model: str, chunk: str, glossary_text: str, max_retry: int = 5) -> tuple[int, str]:
    """청크 1개 번역. 속도 제한 시 지수 백오프 재시도."""
    prompt = make_translate_prompt(chunk, glossary_text)
    last_err = None
    for attempt in range(max_retry + 1):
        try:
            resp = client.messages.create(
                model=model,
                max_tokens=4096,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
            )
            return (idx, resp.content[0].text)
        except Exception as e:
            last_err = e
            is_rate_limit = "429" in str(e) or "rate" in str(e).lower() or "速率" in str(e)
            if attempt < max_retry:
                wait = min((2 ** attempt) + (1 if is_rate_limit else 0), 30)
                time.sleep(wait)
    raise last_err


def main():
    ap = argparse.ArgumentParser(description="Markdown → 한국어 번역")
    ap.add_argument("input", help="입력 .md 파일")
    ap.add_argument("--output", help="출력 경로 (기본: <name>.ko.md)")
    ap.add_argument(
        "--max-chars", type=int, default=4000,
        help="청크당 최대 글자 수 (기본 4000)"
    )
    ap.add_argument(
        "--workers", type=int, default=4,
        help="병렬 처리 스레드 수 (기본 4)"
    )
    args = ap.parse_args()

    src = Path(args.input).expanduser().resolve()
    if not src.exists():
        sys.exit(f"❌ 파일이 없습니다: {src}")

    out = (
        Path(args.output).expanduser()
        if args.output
        else src.with_name(src.stem + ".ko.md")
    )

    print(f"📄 입력: {src}")
    print(f"📝 출력: {out}")
    print_provider_banner()

    text = src.read_text(encoding="utf-8")
    chunks = split_markdown(text, max_chars=args.max_chars)
    print(f"📊 분할: {len(chunks)} 청크 (총 {len(text):,} 글자)")
    print(f"⚡ 병렬: {args.workers}개 스레드")

    glossary_text = load_glossary()
    if glossary_text:
        print(f"📖 용어집: config/glossary.md ({len(glossary_text):,} 글자)")
    else:
        print("📖 용어집 없음 (config/glossary.md 추가 권장)")
    print()

    client = get_anthropic_client()
    _, _, text_model, _ = get_llm_config()

    # 인덱스를 유지한 병렬 실행 → 순서대로 결과 결합
    results: dict[int, str] = {}
    t_start = time.time()

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(translate_chunk, i, client, text_model, ch, glossary_text): i
            for i, ch in enumerate(chunks)
        }
        with tqdm(total=len(chunks), desc="번역", unit="청크",
                  bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]") as pbar:
            for future in as_completed(futures):
                idx, result = future.result()
                results[idx] = result
                pbar.update(1)

    # 원래 순서대로 결합
    translated = [results[i] for i in range(len(chunks))]
    out.write_text("\n\n".join(translated), encoding="utf-8")

    total = time.time() - t_start
    total_chars = sum(len(t) for t in translated)
    print(f"\n✅ 완료: {out} ({total_chars:,}자, {total:.1f}s, {len(chunks)/total:.1f} 청크/초)")


if __name__ == "__main__":
    main()
