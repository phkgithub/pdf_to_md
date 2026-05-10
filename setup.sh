#!/bin/bash
# =============================================================================
# Datasheet RAG 환경 구축 스크립트 (Linux/WSL)
# 사용법: bash setup.sh
# =============================================================================
set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$HOME/venvs/ds_rag"

echo "================================================"
echo "  Datasheet RAG 환경 구축"
echo "  프로젝트: $PROJECT_DIR"
echo "  가상환경: $VENV_DIR"
echo "================================================"

# --- 1. 시스템 패키지 (poppler) ---
echo ""
echo "[1/6] 시스템 패키지 확인..."
if ! command -v pdftoppm &> /dev/null; then
    echo "  poppler-utils 설치 필요. sudo 권한이 요청됩니다."
    sudo apt-get update
    sudo apt-get install -y poppler-utils
else
    echo "  poppler-utils 이미 설치됨 ✓"
fi

# --- 2. Python 가상환경 ---
echo ""
echo "[2/6] Python 가상환경 생성..."
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
    echo "  생성 완료: $VENV_DIR"
else
    echo "  이미 존재: $VENV_DIR (재사용)"
fi
source "$VENV_DIR/bin/activate"

# --- 3. pip 업그레이드 ---
echo ""
echo "[3/6] pip 업그레이드..."
pip install --upgrade pip --quiet

# --- 4. Python 패키지 설치 ---
echo ""
echo "[4/6] Python 패키지 설치 (5~10분 소요)..."
pip install -r "$PROJECT_DIR/requirements.txt"

# --- 5. .env 파일 준비 ---
echo ""
echo "[5/6] 환경변수 파일 준비..."
if [ ! -f "$PROJECT_DIR/config/.env" ]; then
    cp "$PROJECT_DIR/config/.env.example" "$PROJECT_DIR/config/.env"
    echo "  config/.env 생성됨. ⚠️  API 키를 수동 입력하세요!"
else
    echo "  config/.env 이미 존재 ✓"
fi

# --- 6. Ollama 설치 안내 (NDA용) ---
echo ""
echo "[6/6] Ollama 로컬 LLM 설정 (선택)..."
if ! command -v ollama &> /dev/null; then
    echo "  Ollama 미설치. NDA 문서 처리 원하시면:"
    echo "    curl -fsSL https://ollama.com/install.sh | sh"
    echo "    ollama pull qwen2.5:7b          # 번역/추출용"
    echo "    ollama pull qwen2.5vl:7b        # 비전 (datasheet 그림)"
else
    echo "  Ollama 설치됨 ✓"
    echo "  사용 가능 모델 확인: ollama list"
fi

echo ""
echo "================================================"
echo "  ✅ 환경 구축 완료"
echo "================================================"
echo ""
echo "다음 단계:"
echo "  1. config/.env 편집해서 ZAI_API_KEY 입력"
echo "  2. source $VENV_DIR/bin/activate"
echo "  3. python scripts/01_convert.py <your.pdf>"
echo ""
echo "💡 첫 실행 시 snowflake-arctic-embed-l-v2.0-ko 모델이 자동 다운로드됩니다 (~1.2GB, 1~5분)"
echo ""
