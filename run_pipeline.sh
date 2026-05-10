#!/bin/bash
# =============================================================================
# run_pipeline.sh — datasheet 1권 전체 처리 일괄 실행
#
# 사용법:
#   bash run_pipeline.sh <PDF경로> [--mode pages|text|ocr] [--skip-index]
#
# 단계:
#   1. PDF → Markdown    (01_convert.py)
#   2. Markdown → 한국어 (02_translate.py)
#   3. 한국어 → .xlsx    (03_extract_spec.py)
#   4. 인덱스 추가       (04_build_index.py --add)
#
# 예:
#   bash run_pipeline.sh datasheets/vendors/ti/ADS1256.pdf
#   bash run_pipeline.sh datasheet.pdf --mode text          # 텍스트 위주 문서
#   bash run_pipeline.sh datasheet.pdf --skip-index         # 인덱싱 단계 생략
# =============================================================================
set -e

# --- 인자 파싱 ---
if [ $# -lt 1 ]; then
    echo "사용법: bash run_pipeline.sh <PDF경로> [--mode pages|text|ocr] [--skip-index]"
    exit 1
fi

PDF="$1"
shift
MODE="pages"            # 기본값: 페이지별 비전 분석 (datasheet 권장)
SKIP_INDEX=false
SKIP_EXTRACT=false

while [ $# -gt 0 ]; do
    case "$1" in
        --mode)        MODE="$2"; shift 2 ;;
        --skip-index)  SKIP_INDEX=true; shift ;;
        --skip-extract) SKIP_EXTRACT=true; shift ;;
        *)             echo "알 수 없는 옵션: $1"; exit 1 ;;
    esac
done

if [ ! -f "$PDF" ]; then
    echo "❌ 파일이 없습니다: $PDF"
    exit 1
fi

# --- 경로 계산 ---
DIR=$(dirname "$PDF")
STEM=$(basename "$PDF" .pdf)
OUTDIR="$DIR/$STEM"
MD="$OUTDIR/$STEM.md"
KOMD="$OUTDIR/$STEM.ko.md"
XLSX="$OUTDIR/$STEM.spec.xlsx"

SCRIPTS=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scripts

# --- 시작 ---
echo ""
echo "================================================================"
echo "  📄 $PDF"
echo "  ⚙️  mode=$MODE  skip_index=$SKIP_INDEX  skip_extract=$SKIP_EXTRACT"
echo "================================================================"

T_START=$(date +%s)

# --- 1단계: 변환 ---
echo ""
echo "▶ [1/4] PDF → Markdown"
echo "----------------------------------------------------------------"
if [ -f "$MD" ]; then
    echo "  ⏭  이미 존재: $MD (스킵)"
    echo "     재생성하려면 먼저 파일 삭제: rm \"$MD\""
else
    python "$SCRIPTS/01_convert.py" "$PDF" --mode "$MODE"
fi

# --- 2단계: 번역 ---
echo ""
echo "▶ [2/4] Markdown → 한국어"
echo "----------------------------------------------------------------"
if [ -f "$KOMD" ]; then
    echo "  ⏭  이미 존재: $KOMD (스킵)"
else
    python "$SCRIPTS/02_translate.py" "$MD"
fi

# --- 3단계: 스펙 추출 ---
echo ""
echo "▶ [3/4] 스펙 추출 → .xlsx"
echo "----------------------------------------------------------------"
if [ "$SKIP_EXTRACT" = true ]; then
    echo "  ⏭  --skip-extract 지정됨"
elif [ -f "$XLSX" ]; then
    echo "  ⏭  이미 존재: $XLSX (스킵)"
else
    python "$SCRIPTS/03_extract_spec.py" "$KOMD"
fi

# --- 4단계: 인덱스 추가 ---
echo ""
echo "▶ [4/4] RAG 인덱스 추가"
echo "----------------------------------------------------------------"
if [ "$SKIP_INDEX" = true ]; then
    echo "  ⏭  --skip-index 지정됨"
else
    python "$SCRIPTS/04_build_index.py" --add "$KOMD"
fi

# --- 완료 ---
T_END=$(date +%s)
ELAPSED=$((T_END - T_START))

echo ""
echo "================================================================"
echo "  ✅ 파이프라인 완료 (${ELAPSED}초)"
echo "================================================================"
echo ""
echo "생성된 파일:"
[ -f "$MD" ]   && echo "  📄 $MD"
[ -f "$KOMD" ] && echo "  📝 $KOMD"
[ -f "$XLSX" ] && echo "  📊 $XLSX"
echo ""
echo "다음 단계 — 질의:"
echo "  python $SCRIPTS/05_query.py \"질문...\""
echo "  python $SCRIPTS/06_chat.py     # 대화형"
echo ""
