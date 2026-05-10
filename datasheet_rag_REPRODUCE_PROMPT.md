# Datasheet RAG 프로젝트 — 완전 재현 프롬프트

> **사용법**: 아래 모든 내용을 복사하여 새 Claude 대화창에 붙여넣으면 동일한 프로젝트가 생성됩니다.

---

## 0. 사용자 컨텍스트

다음 사용자 프로필로 진행한다:

- **직무**: ASIC 디지털 설계 엔지니어 (30년 경력)
- **전문**: SystemVerilog, UVM, 검증, 설계 검증 자동화
- **언어**: 한국어 사용자 (영어/중국어 datasheet 자주 분석)
- **보조 도구**: Python 적극 활용
- **운영체제**: Linux/WSL (bash 스크립트 사용)
- **하드웨어**: 16GB RAM, GPU 없음 (CPU 전용)
- **기존 작업**: spec2rtl 프로젝트, MarkItDown 활용 datasheet 처리, GLM/Kimi API 사용 경험

응답은 한국어로 한다. 기술 용어는 한국 ASIC/RTL 업계 관용어를 사용한다 (예: "rising edge → 상승 엣지", "setup time → 셋업 타임").

---

## 1. 프로젝트 목표

영어/중국어 datasheet PDF를 입력하면 다음 파이프라인을 통과하여 한국어 지식베이스가 자동 생성되는 도구를 만든다:

```
PDF (영/중)
   ↓ ① MarkItDown + GLM-4.5V 비전 분석
Markdown (원문)
   ↓ ② GLM 한국어 번역 (도메인 용어집 자동 적용)
Markdown (한국어)
   ├→ ③ 스펙 4시트 .xlsx 추출 (pins/registers/bit_fields/timing)
   └→ ④ snowflake-arctic-embed-l-v2.0-ko 임베딩 → ChromaDB
                    ├→ ⑤ 단발 RAG 질의
                    └→ ⑥ 멀티턴 대화형 질의
```

또는 1~4단계 일괄 실행: `bash run_pipeline.sh <pdf>`

---

## 2. 핵심 기술 스택 결정사항 (변경 금지)

| 구성요소 | 결정 | 사유 |
|---|---|---|
| 변환 | MarkItDown 0.0.1+ + pdf2image | 텍스트/이미지 모드 분리 |
| 비전 LLM | GLM-4.5V (Z.ai API, OpenAI 호환) | datasheet 그림 분석 |
| 텍스트 LLM | GLM-4.6 / GLM-5.1 | 번역·추출 |
| 임베딩 | **dragonkue/snowflake-arctic-embed-l-v2.0-ko** | 한국어 검색 1위 (568M, 16GB RAM 적합) |
| Vector DB | ChromaDB (PersistentClient) | 로컬 파일 저장, 가입 불필요 |
| RAG 프레임워크 | LlamaIndex 0.11+ | 검증된 표준 |
| 듀얼 LLM 모드 | GLM API + Ollama 로컬 | 공개/NDA 분리 |
| Ollama 로컬 모델 | qwen2.5:7b (텍스트), qwen2.5vl:7b (비전) | NDA datasheet용 |

**임베딩 모델 선정 근거**:
- 사용자 워크플로는 "번역 후 영어/한국어 .md만 인덱싱" → cross-lingual 불필요
- snowflake-arctic-embed-l-v2.0-ko는 한국어 임베딩 리더보드 Retrieval 79.44 (CPU 가능 모델 중 1위)
- 568M 파라미터 / FP16 1.2GB → 16GB RAM 여유롭게 동작
- Apache 2.0 라이선스, 허깅페이스 가입 동의 불필요
- 컨텍스트 8K로 datasheet 헤딩 청크에 충분

차선책 (사용자 환경별):
- Qwen3-Embedding-0.6B: 다국어 안전 옵션, 32K 컨텍스트
- KURE-v1: 한국어 학계 검증, BGE-M3 기반
- EmbeddingGemma-300m-qat-q4_0-GGUF: 양자화 극소형 (라이선스 동의 필요)

---

## 3. 환경 사양 (목표)

| 항목 | 값 |
|---|---|
| OS | Linux/WSL |
| Python | 3.10+ |
| RAM | 16GB |
| 디스크 | 5GB (모델 ~1.5GB + 인덱스 + 캐시) |

---

## 4. 디렉토리 구조 (정확히 이 구조로 생성)

```
datasheet_rag/
├── README.md                    # 통합 사용 가이드
├── setup.sh                     # Linux/WSL 환경 자동 구축
├── run_pipeline.sh              # 1~4단계 일괄 실행 래퍼
├── requirements.txt             # Python 패키지 명세
├── .gitignore                   # 민감 파일 제외
├── config/
│   ├── .env.example             # API 키 + 모델 설정 템플릿
│   └── glossary.md              # ASIC/RTL 도메인 용어집 (한/영/중)
└── scripts/
    ├── _common.py               # LLM 추상화 (GLM/Ollama 듀얼 모드)
    ├── 01_convert.py            # PDF/Office → Markdown (3 모드)
    ├── 02_translate.py          # Markdown → 한국어 (glossary 자동 적용)
    ├── 03_extract_spec.py       # 한국어 → .xlsx 4시트
    ├── 04_build_index.py        # ChromaDB 벡터 인덱싱
    ├── 05_query.py              # 단발 RAG 질의
    └── 06_chat.py               # 멀티턴 대화형 질의
```

---

## 5. 파일별 상세 명세

### 5.1 `requirements.txt`

다음 패키지를 명세한다 (주석 포함):

```
# 문서 변환
markitdown[all]>=0.0.1
markitdown-ocr
pdf2image
pillow

# LLM API (OpenAI SDK는 GLM·Ollama 모두 호환)
openai>=1.40.0

# RAG 프레임워크
llama-index>=0.11.0
llama-index-embeddings-huggingface
llama-index-llms-openai-like
llama-index-vector-stores-chroma
chromadb>=0.5.0

# 임베딩 모델 로딩
sentence-transformers>=3.0.0
transformers>=4.51.0
torch>=2.2.0

# 데이터 처리
pandas
openpyxl

# 환경변수
python-dotenv

# 진행률
tqdm
```

### 5.2 `setup.sh`

`bash` 스크립트로 다음을 수행한다:
1. `pdftoppm` 명령어 확인 → 없으면 `sudo apt-get install poppler-utils`
2. `~/venvs/ds_rag/` 가상환경 생성 (이미 있으면 재사용)
3. pip 업그레이드
4. `pip install -r requirements.txt`
5. `config/.env` 없으면 `.env.example` 복사
6. Ollama 미설치 시 설치 안내 출력 (curl 명령, qwen2.5:7b/qwen2.5vl:7b pull 안내)
7. 마지막에 다음 단계 안내 (3단계: .env 편집, 가상환경 활성화, 첫 실행)

`set -e`로 시작, 단계별 echo로 진행 상황 표시.

### 5.3 `config/.env.example`

다음 환경변수를 정의한다:

```bash
# LLM 제공자 선택 (필수)
# "glm"  : Z.ai의 GLM API (공개 문서, 편의)
# "ollama": 로컬 Ollama (NDA, 보안)
LLM_PROVIDER=glm

# GLM API (Z.ai)
ZAI_API_KEY=your_zai_api_key_here
ZAI_BASE_URL=https://api.z.ai/api/paas/v4
GLM_TEXT_MODEL=glm-4.6
GLM_VISION_MODEL=glm-4.5v

# Ollama 로컬 LLM
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_TEXT_MODEL=qwen2.5:7b
OLLAMA_VISION_MODEL=qwen2.5vl:7b

# 임베딩 모델
# 1순위: dragonkue/snowflake-arctic-embed-l-v2.0-ko (한국어 검색 1위)
# 차선: Qwen/Qwen3-Embedding-0.6B (32K 컨텍스트)
# 차선: nlpai-lab/KURE-v1 (한국어 학계 검증)
EMBEDDING_MODEL=dragonkue/snowflake-arctic-embed-l-v2.0-ko

# 데이터 디렉토리
DATASHEETS_DIR=./datasheets
INDEX_DIR=./datasheets/.chromadb
```

### 5.4 `config/glossary.md`

ASIC/RTL 도메인 용어집. 다음 9개 카테고리로 한·영·중 3개 언어 매핑 표:

1. **클럭/타이밍**: rising edge → 상승 엣지 / 上升沿, falling edge, setup time, hold time, propagation delay, clock skew, jitter, duty cycle, clock domain, CDC, metastability, sync, async, latency, throughput
2. **신호/인터페이스**: assert/deassert, active high/low, edge triggered, level sensitive, open drain, push-pull, tri-state, handshake, backpressure, daisy chain
3. **메모리/레지스터**: register map, bit field, RO/WO/RW, W1C, reset value, sticky bit, volatile, non-volatile
4. **검증 (UVM/SV)**: testbench, stimulus, coverage, functional/code coverage, assertion, constrained random, scoreboard, sequence, sequencer, driver, monitor, agent, transaction
5. **통신 프로토콜**: SPI, I2C, UART, AXI/AXI4, AHB, APB, chip select, master/slave (또는 host/target), MOSI/MISO
6. **전기적 특성**: operating/supply voltage, typical, min/max, absolute maximum rating, ESD protection, leakage current, quiescent current
7. **일반 ASIC**: RTL, netlist, synthesis, P&R, STA, DRC, LVS, floorplan, pad ring, corner case, process corner

마지막에 번역 규칙 5개 요약:
1. 신호명/핀명/레지스터명은 원문 영문 그대로
2. 약어 첫 등장: "한국어(약어)" → 이후 약어만
3. 단위·수치 원문 그대로
4. Markdown 표 구조 변경 금지
5. 코드 블록 내용 번역 금지

### 5.5 `scripts/_common.py`

LLM 제공자 추상화 모듈. 다음 함수 제공:

```python
def get_llm_config() -> Tuple[str, str, str, str]:
    """LLM_PROVIDER 환경변수 기반 (api_key, base_url, text_model, vision_model) 반환.
    glm: ZAI_API_KEY 검증, base_url=ZAI_BASE_URL
    ollama: api_key='ollama-local', base_url=OLLAMA_BASE_URL"""

def get_openai_client():
    """OpenAI SDK 클라이언트 반환 (GLM/Ollama 모두 호환)"""

def print_provider_banner():
    """현재 provider/url/model + 보안 경고 출력
    glm: '⚠️ Z.ai 서버로 전송' / ollama: '🔒 모든 처리 로컬'"""

def get_embedding_model_name() -> str: ...
def get_index_dir() -> Path: ...  # 디렉토리 자동 생성
```

`from dotenv import load_dotenv`로 `config/.env` 자동 로드. 없으면 stderr에 경고.

`ZAI_API_KEY`가 빈 문자열이거나 `your_zai_api_key_here`이면 RuntimeError 발생.

### 5.6 `scripts/01_convert.py`

PDF/Office → Markdown 변환. argparse로 다음 옵션:
- `input` (필수): 입력 파일 경로
- `--mode {text,ocr,pages}` (기본 `text`)
- `--dpi <int>` (기본 300, pages 모드용)
- `--output <path>` (기본: 입력파일.md)

3가지 모드:

**모드 text**: `MarkItDown()` (LLM 없이 pdfminer만). LLM 호출 0건.

**모드 ocr**: `MarkItDown(enable_plugins=True, llm_client=client, llm_model=vision_model, llm_prompt=DATASHEET_VISION_PROMPT)`. markitdown-ocr 플러그인으로 임베디드 이미지만 OCR.

**모드 pages**: PDF 전용. `pdf2image.convert_from_path(dpi=300, fmt='png', paths_only=True)`로 페이지별 PNG 렌더링 → 각 PNG를 `MarkItDown.convert(png)`로 비전 LLM 분석. 결과는 `## Page N\n\n{content}` 형식으로 합치고 `---` 구분선 삽입. 페이지별 try/except로 실패해도 전체 중단 없이 `[ERROR: {e}]` 마킹.

`DATASHEET_VISION_PROMPT` (영문, 한 줄씩 정확히):
- "You are analyzing one page of an electronic datasheet."
- 신호명/핀번호/레지스터/비트필드는 verbatim 보존
- 표(핀/레지스터맵/전기특성/타이밍)는 Markdown 표로 변환
- 타이밍 다이어그램은 신호별 transition 나열
- 블록 다이어그램은 hierarchy/signal flow 기술
- 단위(ns, μs, MHz, V, mA) 정확히 보존
- **번역 금지** (영어 또는 중국어 원문 유지)
- prose는 헤딩과 함께 단락으로
- markdown 본문만 출력, preamble 금지

### 5.7 `scripts/02_translate.py`

Markdown → 한국어 번역. argparse:
- `input` (필수)
- `--output <path>` (기본: input.ko.md)
- `--max-chars <int>` (기본 4000)

핵심 동작:

**`load_glossary()`**: `config/glossary.md` 자동 로드 (없으면 빈 문자열).

**`split_markdown(text, max_chars)`**: 정규식 `r'(?=^#{1,6}\s)'` (MULTILINE)으로 헤딩 단위 분할. 섹션이 max_chars 초과하면 `\n\n` 단락 단위로 추가 분할. 표·코드블록 보호.

**`make_translate_prompt(chunk, glossary_text)`**: glossary 있으면 `=== 도메인 용어집 ===\n{glossary}\n=== 용어집 끝 ===` 형식으로 삽입. 없으면 핵심 용어 8개 인라인 폴백.

**`TRANSLATE_PROMPT_BASE`** (한국어 프롬프트, 8개 규칙):
1. 신호명/핀명/레지스터명/비트필드명 원문 그대로 (예: CLK, RESETn, DATA[7:0])
2. 약어 첫 등장: "한국어 풀이(원문 약어)" → 이후 약어만
3. 단위·수치 원문 그대로 (3.3V, 100MHz, 10ns, ±5%)
4. Markdown 표 구조 절대 변경 금지
5. 코드 블록(```) 내 번역 금지
6. 헤딩 레벨 동일 유지
7. 페이지 구분선(---)과 Page N 헤더 유지
8. 도메인 용어집 참고하여 일관성 유지

**`translate_chunk(client, model, chunk, glossary_text, max_retry=2)`**: `temperature=0.1`로 호출. 실패 시 `2 ** attempt` 초 대기 후 재시도.

main 함수: 청크 분할 → glossary 로드 → 청크별 번역 → 진행률 출력 (`청크 N/M ✓ ({src}→{dst} 자, {time}s)`) → `\n\n`으로 합쳐 저장.

### 5.8 `scripts/03_extract_spec.py`

한국어 .ko.md → 4시트 .xlsx 추출. argparse:
- `input` (필수, .ko.md)
- `--output <path>` (기본: input.spec.xlsx)
- `--max-chars <int>` (기본 6000)
- `--no-json-mode` (Ollama 비호환 시)

**`EXTRACTION_PROMPT`** (한국어): 4가지 카테고리를 JSON으로 추출 요청. 정확한 JSON 스키마 제시:

```json
{
  "pins": [{"name", "number", "type", "direction", "description"}],
  "registers": [{"name", "address", "access", "reset_value", "description"}],
  "bit_fields": [{"register", "field", "bits", "access", "description"}],
  "timing": [{"symbol", "parameter", "min", "typ", "max", "unit", "condition"}]
}
```

규칙: 미명시 정보는 빈 문자열, 신호명은 영문 원문, 숫자/단위 분리 (`"10ns" → {min: "10", unit: "ns"}`), 카테고리 정보 없으면 빈 배열, JSON 외 출력 금지.

**`split_for_extraction(text, max_chars=6000)`**: 02와 동일한 분할 로직.

**`clean_json_response(raw)`**: ```` ```json ```` 펜스 제거.

**`extract_chunk(client, model, chunk, use_json_mode=True)`**:
- `temperature=0.0`
- `use_json_mode=True`이면 `response_format={"type": "json_object"}` 추가 (GLM 지원)
- JSON 파싱 실패 또는 호출 실패 시 빈 결과 반환 (전체 중단 없음)

**`merge_results(results)`**: 청크별 결과 머지. 카테고리별 중복 식별 키:
- pins: (name, number)
- registers: (name, address)
- bit_fields: (register, field, bits)
- timing: (symbol, parameter)

set으로 중복 제거.

**`write_xlsx(data, out_path)`**: pandas + openpyxl. 컬럼 순서 명시:
- pins: number, name, type, direction, description
- registers: address, name, access, reset_value, description
- bit_fields: register, bits, field, access, description
- timing: symbol, parameter, min, typ, max, unit, condition

빈 시트도 헤더와 함께 생성. 컬럼 폭 자동 조정 (max 60).

main: 청크별 추출 → 카운트 출력 (`pins=N regs=N bits=N timing=N`) → 머지 → xlsx 저장.

### 5.9 `scripts/04_build_index.py`

ChromaDB 벡터 인덱싱. argparse:
- `--add <path>`: 단일 파일 추가
- `--reset`: 기존 인덱스 삭제 후 재구축
- 옵션 없으면: `./datasheets` 전체 재인덱싱

**Instruction 형식 (snowflake 권장)**:
```python
QUERY_INSTRUCTION = "query: "
DOC_INSTRUCTION = ""
```

**`build_settings()`**: 다음으로 LlamaIndex Settings 구성:
```python
Settings.embed_model = HuggingFaceEmbedding(
    model_name=get_embedding_model_name(),
    query_instruction=QUERY_INSTRUCTION,
    text_instruction=DOC_INSTRUCTION,
    embed_batch_size=8,  # 568M 모델, 16GB RAM 적합
    trust_remote_code=True,
)
Settings.llm = None
```

**`get_vector_store()`**: `chromadb.PersistentClient(path=index_dir)`로 collection "datasheets" 생성/조회 → `ChromaVectorStore` 반환.

**`cmd_build(args)`** (전체 재인덱싱):
1. `--reset` 시 collection 삭제 후 재생성
2. `SimpleDirectoryReader(input_dir, recursive=True, required_exts=[".md"])`로 로드
3. `*.ko.md`만 필터링 (`metadata['file_name'].endswith('.ko.md')`)
4. `MarkdownNodeParser`로 헤딩 단위 청킹
5. `VectorStoreIndex(nodes, storage_context, show_progress=True)` 구축
6. 통계 출력

**`cmd_add(args)`** (단일 파일):
- `SimpleDirectoryReader(input_files=[path])` → 청크 → `index.insert_nodes(nodes)`

### 5.10 `scripts/05_query.py`

단발 RAG 질의. argparse:
- `question` (선택, 위치 인자)
- `--top-k <int>` (기본 5)
- `--interactive`/`-i`: 대화형 (한 턴씩)

**`SYSTEM_PROMPT`** (한국어): "ASIC 설계 전문가" 역할, 컨텍스트 근거만 사용, 미명시면 "datasheet에 명시되지 않음", 신호명/수치 원문 보존, 단위 누락 금지, RTL 질문은 Verilog parameter/의사코드, 답변 끝에 근거 청크 인용 1~2개.

`QUERY_INSTRUCTION = "query: "` (snowflake 호환).

**`setup_llamaindex()`**: 임베딩 + LLM 설정.
```python
Settings.llm = OpenAILike(
    model=text_model, api_base=base_url, api_key=api_key,
    is_chat_model=True, temperature=0.1, max_tokens=2000,
)
```

**`load_index()`**: ChromaDB collection "datasheets" 로드. 없거나 비었으면 sys.exit.

**`ask(query_engine, question)`**: 질의 실행 → 답변 출력 → 참조 소스 출력 (`[N] {file_name}  (유사도: {score:.3f})\n      → {preview[:100]}...`).

`as_query_engine(similarity_top_k=top_k, response_mode="compact", system_prompt=SYSTEM_PROMPT)`.

Interactive 모드: while 루프, exit/quit/빈 입력으로 종료.

### 5.11 `scripts/06_chat.py`

멀티턴 대화. argparse:
- `--top-k <int>` (기본 5)

`SYSTEM_PROMPT`: "대화 맥락 유지" 강조. 나머지는 05와 유사.

**`make_chat_engine(index, top_k)`**:
```python
index.as_chat_engine(
    chat_mode="condense_plus_context",  # 이전 대화 요약 + 새 검색 결합
    similarity_top_k=top_k,
    system_prompt=SYSTEM_PROMPT,
    verbose=False,
)
```

명령어:
- `/reset`, `reset`: `chat_engine.reset()` + last_response = None
- `/sources`, `sources`: 마지막 response의 source_nodes 상세 출력
- `/help`, `help`: 명령어 안내
- `/exit`, `exit`, `quit`, `/quit`: 종료
- 빈 입력: continue
- KeyboardInterrupt/EOFError: 종료

답변 시 간단 소스 요약 (파일명 set, 최대 3개 + " 외").

### 5.12 `run_pipeline.sh`

bash 스크립트, 1~4단계 일괄 실행. 인자:
- `$1` (필수): PDF 경로
- `--mode pages|text|ocr` (기본 pages)
- `--skip-extract`: 3단계 생략
- `--skip-index`: 4단계 생략

동작:
1. PDF 존재 확인
2. 경로 계산: DIR, STEM, MD, KOMD, XLSX
3. SCRIPTS=$(현재 스크립트 폴더)/scripts
4. 각 단계 실행 전 결과 파일 존재 확인 → 있으면 스킵하고 메시지 출력
5. 단계별 echo 헤더 (`▶ [N/4] ...` + `------` 구분선)
6. 마지막에 생성 파일 목록 + 다음 단계 안내 (05_query.py, 06_chat.py)
7. 총 소요 시간 표시

`set -e`로 시작.

### 5.13 `README.md`

다음 섹션을 정확한 순서로 포함:

1. **제목**: "Datasheet RAG 워크플로 (Full)"
2. **워크플로 개요** (ASCII 다이어그램, 1~6단계 + 일괄 실행)
3. **환경 사양** (표): OS, Python, RAM, 디스크, LLM, 임베딩
4. **빠른 시작**:
   - 1. 환경 구축 (`bash setup.sh`)
   - 2. API 키 설정 (`nano config/.env`)
   - 3. 가상환경 활성화
   - 4. Datasheet 처리 (옵션 A: 일괄 실행, 옵션 B: 단계별)
   - 5. 질의 (05/06)
5. **스크립트별 상세** (01~06 + run_pipeline.sh, 각 사용 예시 포함)
6. **보안 — 듀얼 모드 활용**:
   - 공개 datasheet (LLM_PROVIDER=glm)
   - NDA datasheet (LLM_PROVIDER=ollama, Ollama 설치 가이드)
   - 모드 전환 (env 한 줄)
7. **주의사항**:
   - snowflake-arctic-embed-l-v2.0-ko 첫 실행 (~1.2GB 다운로드, HF_ENDPOINT 미러 안내)
   - CPU 추론 성능 (청크당 30~80ms, 인덱싱 30초~3분)
   - 16GB RAM 한계 (임베딩+LLM 동시 실행 주의)
8. **트러블슈팅** (표): ZAI_API_KEY 누락, poppler 누락, 모델 다운로드 멈춤, OOM (embed_batch_size 8→4→2), 번역 품질, Ollama 연결
9. **디렉토리 구조** (트리)
10. **활용 시나리오** (4개): RTL 스펙 도출, 칩 비교, UVM 검증 시나리오, 인터럽트 분석
11. **라이선스**: snowflake-arctic-embed-l-v2.0-ko (Apache 2.0), GLM (Z.ai 약관), MarkItDown (MIT), LlamaIndex (MIT)

### 5.14 `.gitignore`

다음 항목 포함:
```
config/.env
datasheets/
!datasheets/.gitkeep
*.chromadb/
.chromadb/
__pycache__/
*.py[cod]
*.egg-info/
.venv/
venv/
.cache/
~/.cache/huggingface/
.vscode/
.idea/
*.swp
.DS_Store
*.log
```

---

## 6. 코딩 스타일 규칙

- **모든 print 메시지는 한국어** (이모지 적극 활용: 📄📝⚙️✅❌⚠️🔌📚📊💬📎🔄🧠💾📦🔒)
- 한국어 docstring + 영문 함수/변수명
- argparse description은 한국어
- Python 3.10+ 문법 (`list[str]`, `dict[str, int]` 등)
- type hints 적극 사용
- 진행률 표시 시 `청크 N/M ✓` 형식 + 소요시간 포함
- 시간 표시: `time.time()` 사용, `{elapsed:.1f}s` 형식
- 파일 인코딩 명시: `read_text(encoding="utf-8")`, `write_text(..., encoding="utf-8")`
- `Path(__file__).resolve().parents[1]`로 프로젝트 루트 접근
- import 순서: stdlib → 3rd party → local (`from _common import ...`)
- 각 스크립트는 `if __name__ == "__main__": main()` 패턴

---

## 7. 작업 진행 방식 (필수)

다음 순서를 정확히 따른다:

1. `/mnt/user-data/outputs/datasheet_rag/` 하위에 디렉토리 구조 생성 (`mkdir -p config scripts`)

2. 파일 생성 순서:
   - `requirements.txt`
   - `setup.sh`
   - `config/.env.example`
   - `config/glossary.md`
   - `scripts/_common.py` (다른 스크립트가 import하므로 먼저)
   - `scripts/01_convert.py`
   - `scripts/02_translate.py`
   - `scripts/03_extract_spec.py`
   - `scripts/04_build_index.py`
   - `scripts/05_query.py`
   - `scripts/06_chat.py`
   - `run_pipeline.sh`
   - `README.md`
   - `.gitignore`

3. 모든 파일 작성 후 검증:
   ```bash
   # Python 문법 검증
   python3 -c "import py_compile
   for f in [...]: py_compile.compile(f, doraise=True)"
   
   # Bash 문법 검증
   bash -n setup.sh
   bash -n run_pipeline.sh
   
   # 캐시 정리
   rm -rf scripts/__pycache__
   
   # 최종 트리 확인
   find . -type f | sort
   ```

4. `present_files` 도구로 모든 14개 파일을 사용자에게 전달.

5. 최종 메시지에는 다음을 포함:
   - 완성된 파일 목록 (트리 형태, 라인 수)
   - 빠른 시작 명령어 (4단계: setup → .env 편집 → 활성화 → run_pipeline)
   - 검증 권장 순서 (작은 datasheet → 비전 모드 → RAG 검증 → glossary 보강)

---

## 8. 보안 고려사항 (코드에 반영)

- `print_provider_banner()`로 매 실행마다 현재 provider 표시
- GLM 사용 시 "⚠️ Z.ai 서버로 전송됩니다" 경고
- Ollama 사용 시 "🔒 모든 처리가 로컬에서 수행됩니다" 안내
- `01_convert.py --mode text`는 LLM 호출 0건 명시
- README에 NDA datasheet 처리법 명확히 (LLM_PROVIDER=ollama 한 줄 변경)
- 임베딩(snowflake-arctic-ko)은 항상 100% 로컬 실행

---

## 9. 검증 체크리스트

생성 완료 시 다음을 모두 만족해야 한다:

- [ ] 14개 파일 생성 (디렉토리 5개 + 파일 14개)
- [ ] 모든 Python 파일 `py_compile` 통과
- [ ] 모든 bash 파일 `bash -n` 통과
- [ ] `_common.py`가 `config/.env` 자동 로드
- [ ] LLM_PROVIDER 환경변수 한 줄로 GLM↔Ollama 전환
- [ ] 임베딩 모델은 `dragonkue/snowflake-arctic-embed-l-v2.0-ko`
- [ ] Instruction 형식: `QUERY_INSTRUCTION = "query: "`, `DOC_INSTRUCTION = ""`
- [ ] `embed_batch_size=8` (568M 모델 + 16GB RAM 기준)
- [ ] `02_translate.py`가 `config/glossary.md` 자동 로드 (없으면 폴백)
- [ ] `03_extract_spec.py`가 4시트 .xlsx 생성 (빈 시트도 헤더 포함)
- [ ] `06_chat.py`가 condense_plus_context 모드 사용
- [ ] `run_pipeline.sh`가 중간 파일 존재 시 자동 스킵
- [ ] README에 11개 섹션 모두 포함
- [ ] glossary.md에 9개 카테고리 + 번역 규칙 5개

---

## 10. 작업 시작

위 명세를 정확히 따라 **즉시** 14개 파일을 생성하라. 추가 질문 없이 바로 작업 시작한다 (모든 결정사항이 위에 명시됨). 작업 중 결정 필요 사항이 발생하면 위 명세에 맞추어 보수적으로 선택한다.

작업 완료 후 사용자에게 한국어로 결과 요약 + 빠른 시작 가이드 + 검증 권장 순서를 제공한다.
