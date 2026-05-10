#!/usr/bin/env python3
"""
02_translate.py — Markdown → 한국어 번역

특징:
- 헤딩 단위 청크 분할 (표/코드블록 절단 방지)
- ASIC 도메인 용어집 기반 일관성 확보
- 신호명/핀명/단위 원문 보존
- 진행률 표시 + 실패 시 재시도

사용 예:
  python 02_translate.py datasheet.md
  python 02_translate.py datasheet.md --output datasheet.ko.md
  python 02_translate.py datasheet.md --max-chars 3000
"""
from __future__ import annotations
import sys
import re
import time
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import get_openai_client, get_llm_config, print_provider_banner


def load_glossary() -> str:
    """config/glossary.md를 읽어서 프롬프트에 포함할 텍스트 반환."""
    glossary_path = Path(__file__).resolve().parents[1] / "config" / "glossary.md"
    if not glossary_path.exists():
        return ""
    return glossary_path.read_text(encoding="utf-8")


TRANSLATE_PROMPT_BASE = """다음은 ASIC/반도체 datasheet의 일부분이다.
한국어로 번역하되 반드시 다음 규칙을 지켜라:

1. 신호명, 핀명, 레지스터명, 비트필드명은 원문 그대로 유지
   예: CLK, RESETn, DATA[7:0], CTRL_REG[5:3]
2. 약어는 처음 등장 시 "한국어 풀이(원문 약어)" 형태, 이후엔 약어만
   예: "위상고정루프(PLL)", 이후 "PLL"
3. 단위와 수치는 원문 그대로 (3.3V, 100MHz, 10ns, ±5%)
4. Markdown 표 구조 절대 변경 금지 — | 와 --- 정렬 보존
5. 코드 블록(```) 안의 내용은 번역하지 말 것
6. 헤딩 레벨(#, ##, ###)은 원문과 동일하게 유지
7. 페이지 구분선(---)과 Page N 헤더는 그대로 유지
8. 아래 도메인 용어집을 참고하여 일관성 있게 번역할 것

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
        # 용어집 파일 없을 때 최소한의 핵심 용어 인라인
        glossary_section = """기본 용어 매핑:
- rising edge → 상승 엣지
- falling edge → 하강 엣지
- setup time → 셋업 타임, hold time → 홀드 타임
- throughput → 처리량, latency → 레이턴시
- propagation delay → 전파 지연
- duty cycle → 듀티 사이클
- clock domain → 클럭 도메인
- synchronization → 동기화, asynchronous → 비동기
- assert/deassert → 어서트/디어서트"""

    return TRANSLATE_PROMPT_BASE.format(
        glossary_section=glossary_section,
        chunk=chunk,
    )


def split_markdown(text: str, max_chars: int = 4000) -> list[str]:
    """
    헤딩 단위로 자르되, 너무 길면 단락 단위로 추가 분할.
    표나 코드블록이 중간에 잘리지 않도록 보호.
    """
    # 헤딩 단위 1차 분할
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
                # 섹션 자체가 너무 크면 단락(\n\n)으로 추가 분할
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


def translate_chunk(client, model: str, chunk: str, glossary_text: str, max_retry: int = 2) -> str:
    """청크 1개 번역. 실패 시 최대 max_retry회 재시도."""
    prompt = make_translate_prompt(chunk, glossary_text)
    for attempt in range(max_retry + 1):
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
            )
            return resp.choices[0].message.content
        except Exception as e:
            if attempt < max_retry:
                wait = 2 ** attempt
                print(f"      재시도 {attempt+1}/{max_retry} ({wait}s 대기): {e}")
                time.sleep(wait)
            else:
                raise


def main():
    ap = argparse.ArgumentParser(description="Markdown → 한국어 번역")
    ap.add_argument("input", help="입력 .md 파일")
    ap.add_argument("--output", help="출력 경로 (기본: <name>.ko.md)")
    ap.add_argument(
        "--max-chars", type=int, default=4000,
        help="청크당 최대 글자 수 (기본 4000)"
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

    glossary_text = load_glossary()
    if glossary_text:
        print(f"📖 용어집 로드: config/glossary.md ({len(glossary_text):,} 글자)\n")
    else:
        print("📖 용어집 없음 (config/glossary.md 추가 권장)\n")

    client = get_openai_client()
    _, _, text_model, _ = get_llm_config()

    translated = []
    t_start = time.time()
    for i, ch in enumerate(chunks, 1):
        t0 = time.time()
        result = translate_chunk(client, text_model, ch, glossary_text)
        translated.append(result)
        elapsed = time.time() - t0
        print(f"  청크 {i:3d}/{len(chunks)} ✓ ({len(ch):,}→{len(result):,} 자, {elapsed:.1f}s)")

    out.write_text("\n\n".join(translated), encoding="utf-8")
    total = time.time() - t_start
    print(f"\n✅ 완료: {out} ({total:.1f}s)")


if __name__ == "__main__":
    main()
