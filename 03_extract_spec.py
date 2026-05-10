#!/usr/bin/env python3
"""
03_extract_spec.py — 한국어 datasheet에서 구조화된 스펙 추출 → .xlsx

추출 항목 (4개 시트):
  - pins        : 핀 정의 (번호, 이름, 타입, 방향, 설명)
  - registers   : 레지스터 (이름, 주소, 접근, 리셋값, 설명)
  - bit_fields  : 비트필드 (레지스터, 필드명, 비트범위, 접근, 설명)
  - timing      : 타이밍 파라미터 (심볼, 파라미터, min/typ/max, 단위, 조건)

특징:
  - 큰 문서는 청크 단위로 추출 후 머지
  - JSON 모드로 강제 → 파싱 오류 최소화
  - 추출 실패 청크는 빈 결과로 처리, 전체 중단 안 함

사용 예:
  python 03_extract_spec.py datasheet.ko.md
  python 03_extract_spec.py datasheet.ko.md --output specs.xlsx
"""
from __future__ import annotations
import sys
import json
import re
import time
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import get_openai_client, get_llm_config, print_provider_banner


EXTRACTION_PROMPT = """당신은 ASIC datasheet에서 구조화된 정보를 추출하는 전문가입니다.

다음 datasheet 발췌 텍스트에서 4가지 정보를 JSON으로 추출하세요:

```json
{{
  "pins": [
    {{
      "name": "핀 이름 (영문 원문)",
      "number": "핀 번호 (문자열)",
      "type": "Power/Ground/Digital/Analog/Clock 등",
      "direction": "Input/Output/I/O/Power",
      "description": "한국어 설명"
    }}
  ],
  "registers": [
    {{
      "name": "레지스터 이름 (영문 원문)",
      "address": "주소 (예: 0x00, 0x10)",
      "access": "RW/RO/WO/W1C 등",
      "reset_value": "리셋 값 (예: 0x00)",
      "description": "한국어 설명"
    }}
  ],
  "bit_fields": [
    {{
      "register": "소속 레지스터 이름",
      "field": "비트필드 이름 (영문 원문)",
      "bits": "비트 범위 (예: [7:4], [0])",
      "access": "RW/RO 등",
      "description": "한국어 설명"
    }}
  ],
  "timing": [
    {{
      "symbol": "심볼 (예: t_su, t_h)",
      "parameter": "파라미터 이름 (한국어)",
      "min": "최소값 (숫자만, 단위 제외)",
      "typ": "대표값 (숫자만)",
      "max": "최대값 (숫자만)",
      "unit": "단위 (ns, μs, MHz 등)",
      "condition": "측정 조건 (한국어)"
    }}
  ]
}}
```

중요 규칙:
1. 텍스트에 명시되지 않은 정보는 빈 문자열 ""
2. 신호명/레지스터명/필드명은 원문 영문 그대로
3. 숫자값과 단위는 분리: "10ns" → {{"min": "10", "unit": "ns"}}
4. 텍스트에 해당 카테고리 정보가 전혀 없으면 빈 배열 []
5. JSON 외 다른 출력 절대 금지 (마크다운 코드펜스도 금지)

추출 대상:
---
{text}
---"""


def split_for_extraction(text: str, max_chars: int = 6000) -> list[str]:
    """헤딩 단위로 자르되 너무 큰 섹션은 단락 단위로 추가 분할."""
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


def clean_json_response(raw: str) -> str:
    """LLM이 가끔 ```json ... ``` 펜스를 붙이는 경우 제거."""
    raw = raw.strip()
    if raw.startswith("```"):
        # 첫 줄(```json 등)과 마지막 ``` 제거
        lines = raw.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        raw = "\n".join(lines)
    return raw


def extract_chunk(client, model: str, chunk: str, use_json_mode: bool = True) -> dict:
    """청크 1개에서 스펙 추출. 실패 시 빈 결과 반환."""
    try:
        kwargs = {
            "model": model,
            "messages": [
                {"role": "user", "content": EXTRACTION_PROMPT.format(text=chunk)}
            ],
            "temperature": 0.0,
        }
        # GLM은 response_format JSON 모드 지원 (Ollama는 모델별 상이)
        if use_json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        resp = client.chat.completions.create(**kwargs)
        raw = resp.choices[0].message.content
        return json.loads(clean_json_response(raw))
    except json.JSONDecodeError as e:
        print(f"      ⚠️ JSON 파싱 실패: {e}")
        return {"pins": [], "registers": [], "bit_fields": [], "timing": []}
    except Exception as e:
        print(f"      ⚠️ 추출 실패: {e}")
        return {"pins": [], "registers": [], "bit_fields": [], "timing": []}


def merge_results(results: list[dict]) -> dict:
    """여러 청크 결과를 하나로 합치고 중복 제거."""
    merged = {
        "pins": [],
        "registers": [],
        "bit_fields": [],
        "timing": [],
    }
    seen = {k: set() for k in merged}

    for r in results:
        for key in merged:
            for item in r.get(key, []):
                if not isinstance(item, dict):
                    continue
                # 중복 식별 키 (카테고리별)
                if key == "pins":
                    sig = (item.get("name", ""), item.get("number", ""))
                elif key == "registers":
                    sig = (item.get("name", ""), item.get("address", ""))
                elif key == "bit_fields":
                    sig = (item.get("register", ""), item.get("field", ""), item.get("bits", ""))
                elif key == "timing":
                    sig = (item.get("symbol", ""), item.get("parameter", ""))
                else:
                    sig = tuple(sorted(item.items()))

                if sig not in seen[key]:
                    merged[key].append(item)
                    seen[key].add(sig)

    return merged


def write_xlsx(data: dict, out_path: Path) -> None:
    """4시트 .xlsx 생성. pandas + openpyxl 사용."""
    import pandas as pd

    # 컬럼 순서 명시 (LLM이 키 순서를 흩뜨려도 일관된 표 생성)
    column_order = {
        "pins": ["number", "name", "type", "direction", "description"],
        "registers": ["address", "name", "access", "reset_value", "description"],
        "bit_fields": ["register", "bits", "field", "access", "description"],
        "timing": ["symbol", "parameter", "min", "typ", "max", "unit", "condition"],
    }

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        any_written = False
        for sheet, rows in data.items():
            if not rows:
                # 빈 시트라도 헤더는 써둠
                df = pd.DataFrame(columns=column_order[sheet])
            else:
                df = pd.DataFrame(rows)
                # 누락 컬럼 채우기 + 순서 정리
                for c in column_order[sheet]:
                    if c not in df.columns:
                        df[c] = ""
                df = df[column_order[sheet]]
                any_written = True

            df.to_excel(writer, sheet_name=sheet, index=False)

            # 컬럼 폭 자동 조정 (대략)
            ws = writer.sheets[sheet]
            for i, col in enumerate(df.columns, 1):
                max_len = max(
                    [len(str(col))] + [len(str(v)) for v in df[col].astype(str).head(50)]
                )
                ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(max_len + 2, 60)

        if not any_written:
            print("  ⚠️ 추출된 데이터가 모든 카테고리에서 비었습니다.")


def main():
    ap = argparse.ArgumentParser(description="한국어 datasheet → 스펙 .xlsx 추출")
    ap.add_argument("input", help="입력 .ko.md 파일")
    ap.add_argument("--output", help="출력 .xlsx (기본: <name>.spec.xlsx)")
    ap.add_argument("--max-chars", type=int, default=6000, help="청크당 글자 수")
    ap.add_argument("--no-json-mode", action="store_true",
                    help="JSON 강제 모드 비활성화 (Ollama 일부 모델)")
    args = ap.parse_args()

    src = Path(args.input).expanduser().resolve()
    if not src.exists():
        sys.exit(f"❌ 파일이 없습니다: {src}")

    out = Path(args.output).expanduser() if args.output else src.with_suffix(".spec.xlsx")

    print(f"📄 입력: {src}")
    print(f"📝 출력: {out}")
    print_provider_banner()

    text = src.read_text(encoding="utf-8")
    chunks = split_for_extraction(text, max_chars=args.max_chars)
    print(f"📊 분할: {len(chunks)} 청크\n")

    client = get_openai_client()
    _, _, text_model, _ = get_llm_config()

    results = []
    t_start = time.time()
    for i, ch in enumerate(chunks, 1):
        t0 = time.time()
        r = extract_chunk(client, text_model, ch, use_json_mode=not args.no_json_mode)
        counts = {k: len(r.get(k, [])) for k in ["pins", "registers", "bit_fields", "timing"]}
        results.append(r)
        print(f"  청크 {i:3d}/{len(chunks)}  "
              f"pins={counts['pins']:2d} regs={counts['registers']:2d} "
              f"bits={counts['bit_fields']:2d} timing={counts['timing']:2d}  "
              f"({time.time()-t0:.1f}s)")

    merged = merge_results(results)
    print(f"\n📦 통합 결과:")
    for k, v in merged.items():
        print(f"   {k:12s}: {len(v):3d}건")

    write_xlsx(merged, out)
    total = time.time() - t_start
    size_kb = out.stat().st_size / 1024
    print(f"\n✅ 완료: {out} ({size_kb:.1f} KB, {total:.1f}s)")


if __name__ == "__main__":
    main()
