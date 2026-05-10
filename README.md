# Datasheet RAG 워크플로 (Full)

영어/중국어 datasheet PDF → 한국어 마크다운 + 스펙 엑셀 + 검색 가능한 지식베이스로 자동 변환하는 통합 파이프라인.

## 🎯 워크플로 개요

```
PDF (영/중)
   ↓ 01_convert.py          — MarkItDown + GLM-4.5V 비전 분석
Markdown (원문)
   ↓ 02_translate.py        — GLM 한국어 번역 (glossary.md 자동 적용)
Markdown (한국어)
   ├→ 03_extract_spec.py    — 4시트 스펙 .xlsx (pins/registers/bit_fields/timing)
   └→ 04_build_index.py     — snowflake-arctic-embed-l-v2.0-ko 벡터 인덱싱
                                ChromaDB
                                   ├→ 05_query.py   — 단발 질의
                                   └→ 06_chat.py    — 대화형 멀티턴 질의

또는 위 1~4단계 일괄 실행:
   bash run_pipeline.sh datasheet.pdf
```

## 🔧 환경 사양

| 항목 | 사양 |
|---|---|
| OS | Linux/WSL |
| Python | 3.10+ |
| RAM | 16GB (snowflake-arctic-embed-l-v2.0-ko FP16 ~1.2GB) |
| 디스크 | 5GB (모델 ~1.5GB + 인덱스 + 캐시) |
| LLM | GLM-4.6/5.1 (API) 또는 Qwen2.5 (Ollama 로컬) |
| 임베딩 | dragonkue/snowflake-arctic-embed-l-v2.0-ko (한국어 검색 1위, 568M) |

## 🚀 빠른 시작

### 1. 환경 구축 (최초 1회)

```bash
cd datasheet_rag
bash setup.sh
```

자동으로 처리되는 것:
- `~/venvs/ds_rag/` 가상환경 생성
- `poppler-utils` 설치 (pdf2image 의존성)
- 모든 Python 패키지 설치
- `config/.env` 템플릿 복사

### 2. API 키 설정

```bash
nano config/.env
```

`ZAI_API_KEY=your_zai_api_key_here` 부분을 실제 키로 교체.
- Z.ai 발급: https://z.ai/manage-apikey/apikey-list
- Ollama만 쓰실 거면 `LLM_PROVIDER=ollama`로 변경

### 3. 가상환경 활성화

```bash
source ~/venvs/ds_rag/bin/activate
```

### 4. Datasheet 처리

#### 옵션 A: 일괄 실행 (권장)

```bash
# datasheet 디렉토리에 PDF 배치
mkdir -p datasheets/vendors/ti/ADS1256
cp ~/Downloads/ADS1256.pdf datasheets/vendors/ti/ADS1256/

# 1~4단계 한 번에
bash run_pipeline.sh datasheets/vendors/ti/ADS1256/ADS1256.pdf

# 텍스트 위주 문서 (datasheet 아닌 일반 스펙)
bash run_pipeline.sh spec.pdf --mode text

# 인덱싱 단계 생략 (변환·번역만)
bash run_pipeline.sh datasheet.pdf --skip-index
```

#### 옵션 B: 단계별 수동 실행

```bash
PDF=datasheets/vendors/ti/ADS1256/ADS1256.pdf

# 1단계: PDF → Markdown
python scripts/01_convert.py "$PDF" --mode pages

# 2단계: 한국어 번역 (glossary.md 자동 적용)
python scripts/02_translate.py "${PDF%.pdf}.md"

# 3단계: 스펙 추출 → .xlsx
python scripts/03_extract_spec.py "${PDF%.pdf}.ko.md"

# 4단계: RAG 인덱스에 추가
python scripts/04_build_index.py --add "${PDF%.pdf}.ko.md"
```

#### 5. 질의

```bash
# 단발 질의
python scripts/05_query.py "ADS1256의 SPI 최대 클럭 주파수는?"

# 대화형 (이전 질문 컨텍스트 유지)
python scripts/06_chat.py
```

## 📋 스크립트별 상세

### `01_convert.py` — PDF → Markdown

3가지 변환 모드:

| 모드 | 용도 | 외부 전송 | 속도 |
|---|---|---|---|
| `--mode text` | 텍스트 위주 문서 | ❌ 로컬 only | 빠름 |
| `--mode ocr` | 임베디드 이미지만 OCR | 이미지만 | 중간 |
| `--mode pages` | **datasheet 권장** — 페이지 통째 분석 | 이미지 | 느림 |

```bash
# 텍스트만 (NDA 문서)
python scripts/01_convert.py spec.pdf

# Datasheet 풀파이프라인
python scripts/01_convert.py datasheet.pdf --mode pages --dpi 300
```

### `02_translate.py` — 한국어 번역

- 헤딩 단위 청크 분할 (표/코드 손상 방지)
- `config/glossary.md` **자동 로드** → ASIC 도메인 용어 일관성 보장
- 신호명/핀명/단위 원문 보존

```bash
python scripts/02_translate.py datasheet.md
# → datasheet.ko.md 생성

# 청크 크기 조정 (긴 표가 잘릴 경우 늘리기)
python scripts/02_translate.py datasheet.md --max-chars 6000
```

### `03_extract_spec.py` — 스펙 표 추출

한국어 .ko.md에서 4종류 정보를 자동 추출 → 4시트 .xlsx 생성:

| 시트 | 컬럼 |
|---|---|
| **pins** | number, name, type, direction, description |
| **registers** | address, name, access, reset_value, description |
| **bit_fields** | register, bits, field, access, description |
| **timing** | symbol, parameter, min, typ, max, unit, condition |

```bash
python scripts/03_extract_spec.py datasheet.ko.md
# → datasheet.spec.xlsx 생성

# Ollama JSON 모드 비호환 시
python scripts/03_extract_spec.py datasheet.ko.md --no-json-mode
```

### `04_build_index.py` — 벡터 인덱싱

- snowflake-arctic-embed-l-v2.0-ko 임베딩 (한국어 검색 1위)
- Markdown 헤딩 단위 청킹 (datasheet 섹션 구조 보존)
- ChromaDB 영구 저장 (`./datasheets/.chromadb`)

```bash
# 전체 재인덱싱
python scripts/04_build_index.py

# 단일 파일 추가
python scripts/04_build_index.py --add new_chip.ko.md

# 인덱스 초기화 후 재구축
python scripts/04_build_index.py --reset
```

### `05_query.py` — 단발 RAG 질의

```bash
# 단발 질의
python scripts/05_query.py "DRDY 핀의 동작 조건은?"

# 검색 청크 개수 조정
python scripts/05_query.py "타이밍 파라미터 정리" --top-k 8

# 대화형 모드
python scripts/05_query.py --interactive
```

### `06_chat.py` — 대화형 멀티턴 질의

이전 질문/답변 컨텍스트를 유지하며 후속 질문 가능:

```bash
python scripts/06_chat.py
```

명령어:
- `/reset` — 대화 컨텍스트 초기화 (새 주제 시작)
- `/sources` — 마지막 답변의 참조 소스 상세 보기
- `/help` — 도움말
- `/exit` — 종료

대화 예시:
```
질문 > ADS1256 리셋 시퀀스 설명해줘
💬 RESET 핀을 최소 4 SCLK 동안 Low로 유지 후 ...

질문 > 그 조건에서 첫 유효 데이터까지 딜레이는?
💬 (이전 맥락 유지) 리셋 후 t_SCCS × 4 + ...

질문 > /reset
🔄 대화 컨텍스트 초기화됨

질문 > MAX9850의 I2C 주소는?
```

### `run_pipeline.sh` — 일괄 실행

1~4단계를 한 번에 실행. 이미 생성된 중간 파일은 자동 스킵.

```bash
bash run_pipeline.sh datasheet.pdf                 # 풀 파이프라인 (mode=pages)
bash run_pipeline.sh spec.pdf --mode text          # 텍스트 위주
bash run_pipeline.sh datasheet.pdf --skip-extract  # 추출 스킵
bash run_pipeline.sh datasheet.pdf --skip-index    # 인덱싱 스킵
```

## 🔒 보안 — 듀얼 모드 활용

### 공개 datasheet (편의 우선)

```env
# config/.env
LLM_PROVIDER=glm
```
- GLM-4.5V로 비전 분석 (빠르고 품질 좋음)
- GLM-4.6으로 번역
- 텍스트/이미지가 Z.ai 서버로 전송됨

### NDA datasheet (보안 우선)

```env
LLM_PROVIDER=ollama
```

사전 준비:
```bash
# Ollama 설치
curl -fsSL https://ollama.com/install.sh | sh

# 모델 받기
ollama pull qwen2.5:7b      # 번역/추출
ollama pull qwen2.5vl:7b    # 비전
```
- 모든 LLM 호출이 `localhost:11434`로만 감
- 임베딩(snowflake-arctic-embed-l-v2.0-ko)도 로컬 실행
- **단계별로 외부 통신 0건** 보장

### 모드 전환

`config/.env`의 `LLM_PROVIDER` 한 줄만 바꾸면 됩니다. 코드 수정 불필요.

## ⚠️ 주의사항

### snowflake-arctic-embed-l-v2.0-ko 첫 실행

- 자동 다운로드: ~1.2GB (1~5분, 인터넷 속도 따라)
- 캐시 위치: `~/.cache/huggingface/hub/`
- 라이선스: Apache 2.0 (가입 불필요)
- 사내망에서 `huggingface.co` 차단 시:
  ```bash
  export HF_ENDPOINT=https://hf-mirror.com
  ```

### CPU 추론 성능

- 인덱싱: 청크당 30~80ms (300청크 datasheet 약 30초~3분)
- 질의: 검색 0.1~0.5초 + LLM 답변 5~30초
- GPU 있으시면 `pip install torch --index-url https://download.pytorch.org/whl/cu121`로 교체

### 16GB RAM 한계

- snowflake-arctic-embed-l-v2.0-ko (~1.2GB) + GLM API 동시 사용 매우 여유로움
- Ollama qwen2.5:7b 동시 실행 시: 임베딩(1.2GB) + LLM(5GB) + OS = 빡빡함 → 인덱싱 끝낸 뒤 질의 단계로 분리 권장
- 임베딩 모델 변경 시 인덱스 재구축 필요: `python scripts/04_build_index.py --reset`

## 🛠️ 트러블슈팅

| 증상 | 원인 / 해결 |
|---|---|
| `ZAI_API_KEY가 설정되지 않았습니다` | `config/.env` 편집 후 키 입력 |
| `poppler` 못 찾음 | `sudo apt install poppler-utils` |
| 모델 다운로드 멈춤 | `HF_ENDPOINT=https://hf-mirror.com` 설정 |
| 인덱싱 중 OOM | `04_build_index.py`의 `embed_batch_size=8` → `4` 또는 `2`로 |
| 한국어 번역 품질 낮음 | `GLM_TEXT_MODEL=glm-5.1`로 변경 시도 |
| Ollama 연결 실패 | `systemctl status ollama`로 데몬 확인 |

## 📂 디렉토리 구조

```
datasheet_rag/
├── README.md                    # 이 파일
├── setup.sh                     # 환경 자동 구축
├── run_pipeline.sh              # 1~4단계 일괄 실행
├── requirements.txt             # 패키지 명세
├── .gitignore
├── config/
│   ├── .env.example             # 키 템플릿
│   ├── .env                     # 실제 키 (gitignore됨)
│   └── glossary.md              # ASIC/RTL 도메인 용어집
├── scripts/
│   ├── _common.py               # 공통 헬퍼 (LLM 추상화)
│   ├── 01_convert.py            # PDF → MD
│   ├── 02_translate.py          # MD → 한국어 (glossary 자동 적용)
│   ├── 03_extract_spec.py       # 한국어 → .xlsx (4시트)
│   ├── 04_build_index.py        # 벡터 인덱싱
│   ├── 05_query.py              # 단발 RAG 질의
│   └── 06_chat.py               # 대화형 멀티턴 질의
└── datasheets/                  # 사용자 데이터 (gitignore됨)
    ├── vendors/ti/ADS1256/
    │   ├── ADS1256.pdf
    │   ├── ADS1256.md           # 변환본
    │   ├── ADS1256.ko.md        # 번역본
    │   └── ADS1256.spec.xlsx    # 추출된 스펙
    └── .chromadb/               # 벡터 인덱스
```

## 💡 활용 시나리오

### 시나리오 1: RTL 구현 스펙 도출
```
질문 > ADS1256 SPI 인터페이스 RTL 구현에 필요한 모든 타이밍 파라미터를
       Verilog parameter 형태로 정리해줘
```

### 시나리오 2: 칩 비교
```
질문 > ADS1256과 ADS1258의 SPI 최대 속도, 채널 수, 전원 범위를 표로 비교해줘
```

### 시나리오 3: UVM 검증 시나리오 도출
```
질문 > MAX9850 I2C 인터페이스에 대한 UVM 테스트케이스 목록을 만들어줘
       — 동작 조건, 경계값, 에러 시나리오 포함
```

### 시나리오 4: 인터럽트/이벤트 분석
```
질문 > DRDY 신호가 Low가 되는 모든 조건과 클리어 방법은?
질문 > 그 중 conversion-driven 모드와 timed 모드 차이는?  (06_chat.py 사용)
```

## 📜 라이선스

개인 사용 / 사내 도구. 모델 라이선스는 각 제공자 약관 확인:
- snowflake-arctic-embed-l-v2.0-ko: Apache 2.0
- GLM: Z.ai 약관
- MarkItDown: MIT (Microsoft)
- LlamaIndex: MIT
