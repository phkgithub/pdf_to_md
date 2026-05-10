# Datasheet RAG 사용자 가이드

ASIC 설계 엔지니어를 위한 일상 워크플로, RAG 활용법, 인덱스 관리 완전 안내서.

---

## 📑 목차

1. [첫 사용 — 셋업 직후 30분 안에 첫 결과 보기](#1-첫-사용)
2. [일상 워크플로 — 신규 datasheet 처리](#2-일상-워크플로)
3. [RAG DB 활용법 — 7가지 핵심 패턴](#3-rag-db-활용법)
4. [실전 시나리오 모음 — 30개 질의 예시](#4-실전-시나리오)
5. [인덱스 관리 — 갱신 주기와 방법](#5-인덱스-관리)
6. [프롬프팅 베스트 프랙티스](#6-프롬프팅)
7. [문제 해결 — 자주 만나는 상황](#7-문제-해결)
8. [고급 활용 — 데이터 통합과 자동화](#8-고급-활용)

---

## 1. 첫 사용 — 셋업 직후 30분 안에 첫 결과 보기 {#1-첫-사용}

### 1.1 첫 datasheet 선택 가이드

처음에는 **간단하고 작은 칩**으로 시작하세요. 시스템 전체 흐름 검증이 목적입니다.

**좋은 첫 시도 후보:**
- 핀 30개 이하의 디지털 IC (예: 74HC595, MAX7219)
- 페이지 20~40쪽의 짧은 datasheet
- 이미 잘 아는 칩 (검색 결과를 본인이 검증할 수 있어야 함)

**피해야 할 첫 시도:**
- 페이지 200쪽 이상의 대형 SoC
- 모르는 신규 칩 (검증 불가)
- 스캔 PDF (텍스트 추출 안 됨)

### 1.2 첫 실행 (4단계)

```bash
# 1. 가상환경 활성화
source ~/venvs/ds_rag/bin/activate
cd ~/datasheet_rag

# 2. 작은 datasheet 배치
mkdir -p datasheets/vendors/ti/SN74HC595
cp ~/Downloads/SN74HC595.pdf datasheets/vendors/ti/SN74HC595/

# 3. 텍스트 모드로 빠르게 (LLM 호출 없이 1분 내)
python scripts/01_convert.py datasheets/vendors/ti/SN74HC595/SN74HC595.pdf

# 4. 결과 확인
cat datasheets/vendors/ti/SN74HC595/SN74HC595.md | head -50
```

생성된 .md를 직접 눈으로 보세요. 표가 깨졌거나 글자가 이상하면 모드 변경 필요:

```bash
# 그림·표가 많아서 텍스트 추출이 부실하면 페이지 비전 모드
python scripts/01_convert.py datasheets/vendors/ti/SN74HC595/SN74HC595.pdf --mode pages
```

### 1.3 풀 파이프라인 첫 실행

검증이 끝나면 일괄 실행:

```bash
bash run_pipeline.sh datasheets/vendors/ti/SN74HC595/SN74HC595.pdf
```

진행 단계를 콘솔에서 직접 보세요:

```
▶ [1/4] PDF → Markdown
   ⏭  이미 존재: ...SN74HC595.md (스킵)
▶ [2/4] Markdown → 한국어
   📊 분할: 12 청크 (총 28,453 글자)
   📖 용어집 로드: config/glossary.md (4,892 글자)
   청크   1/ 12 ✓ (2,341→2,156 자, 8.3s)
   청크   2/ 12 ✓ (1,892→1,743 자, 6.7s)
   ...
▶ [3/4] 스펙 추출 → .xlsx
   청크   1/ 8  pins=16 regs= 0 bits= 0 timing= 4  (3.2s)
   ...
   📦 통합 결과: pins=16건 registers=0건 bit_fields=0건 timing=12건
▶ [4/4] RAG 인덱스 추가
   생성된 청크: 24개
   ✅ 추가 완료
```

### 1.4 첫 질의

```bash
python scripts/06_chat.py
```

**검증용 질문 3개를 던져보세요:**

```
질문 > SN74HC595는 몇 비트 시프트 레지스터인가?
💬 SN74HC595는 8비트 직렬 입력, 직렬/병렬 출력 시프트 레지스터입니다.
   📎 참조: SN74HC595.ko.md

질문 > 핀 개수와 패키지 종류는?
💬 16핀이며, ...

질문 > /sources
📎 마지막 답변의 참조 소스:
  [1] SN74HC595.ko.md  (유사도: 0.847)
      → ## Pin Configuration 16핀 SOIC, PDIP, TSSOP 패키지 제공...
```

본인이 답을 아는 질문으로 검증한 뒤, 모르는 부분 질의로 넘어가세요.

---

## 2. 일상 워크플로 — 신규 datasheet 처리 {#2-일상-워크플로}

### 2.1 새 datasheet 추가하는 표준 절차

#### 절차 1: 디렉토리 생성 + PDF 배치

```bash
# 권장 디렉토리 구조: vendors/<제조사>/<칩이름>/
mkdir -p datasheets/vendors/analog_devices/AD7124
cp ~/Downloads/AD7124.pdf datasheets/vendors/analog_devices/AD7124/
```

**디렉토리 명명 규칙 권장:**
```
datasheets/
├── vendors/
│   ├── ti/                    # Texas Instruments
│   ├── analog_devices/        # Analog Devices
│   ├── maxim/                 # Maxim Integrated
│   ├── microchip/             # Microchip
│   └── infineon/              # Infineon
├── interfaces/                # 프로토콜 스펙
│   ├── pcie_5.0/
│   └── usb_3.2/
└── internal/                  # 사내 NDA 문서 (gitignore)
    └── proj_xyz/
```

#### 절차 2: 보안 모드 결정

PDF 처리 전 **보안 정책을 의식적으로 확인**하세요:

```bash
# 공개 datasheet → GLM 모드 (편의)
sed -i 's/^LLM_PROVIDER=.*/LLM_PROVIDER=glm/' config/.env

# NDA datasheet → Ollama 모드 (보안)
sed -i 's/^LLM_PROVIDER=.*/LLM_PROVIDER=ollama/' config/.env
```

또는 한 번 처리할 때마다 환경변수로 일회성 지정:

```bash
LLM_PROVIDER=ollama bash run_pipeline.sh datasheets/internal/proj_xyz/secret.pdf
```

#### 절차 3: 풀 파이프라인 실행

```bash
bash run_pipeline.sh datasheets/vendors/analog_devices/AD7124/AD7124.pdf
```

**소요 시간 가이드 (페이지 수 기준):**

| Datasheet 분량 | text 모드 | pages 모드 (GLM) | pages 모드 (Ollama) |
|---|---|---|---|
| 30쪽 미만 | ~1분 | 5~10분 | 30~60분 |
| 30~80쪽 | ~3분 | 15~30분 | 1~2시간 |
| 80~200쪽 | ~5분 | 40~90분 | 3~5시간 |
| 200쪽+ | 10분+ | 2~4시간 | **로컬 LLM 비권장** |

**팁: 200쪽 이상 datasheet는 다음 전략을 권장합니다.**
- 1차: text 모드로 빠르게 변환 (~5분) → 본문 위주만 인덱싱
- 2차: 중요 섹션만 페이지 범위 지정해서 pages 모드 재실행

페이지 범위 지정 변환 (커스텀 스크립트):
```bash
# pdftk로 핵심 섹션만 추출
pdftk AD7124.pdf cat 45-72 output AD7124_registers.pdf
python scripts/01_convert.py AD7124_registers.pdf --mode pages
```

#### 절차 4: 결과 검수

각 단계 결과를 짧게 확인하는 습관을 들이세요:

```bash
DIR=datasheets/vendors/analog_devices/AD7124
STEM=AD7124

# (1) 변환본 첫 1페이지 확인 — 표 깨짐 여부
head -100 $DIR/$STEM.md

# (2) 번역본 — 용어 일관성 확인
grep -E "셋업|홀드|상승 엣지|하강 엣지" $DIR/$STEM.ko.md | head -10

# (3) 스펙 추출 — Excel 열어보기 (또는 CLI 미리보기)
python -c "
import pandas as pd
xl = pd.ExcelFile('$DIR/$STEM.spec.xlsx')
for sheet in xl.sheet_names:
    df = pd.read_excel(xl, sheet)
    print(f'=== {sheet}: {len(df)}건 ===')
    print(df.head(3).to_string())
    print()
"
```

#### 절차 5: 인덱스 확인

```bash
# 인덱스에 잘 들어갔는지 즉석 검증 질의
python scripts/05_query.py "AD7124의 ADC 분해능은 몇 비트인가?"
```

답변이 새 datasheet 내용을 반영하면 성공.

### 2.2 한 번에 여러 datasheet 처리 (배치 모드)

```bash
# 간단한 배치 스크립트 (~/bin/process_batch.sh로 저장)
#!/bin/bash
for pdf in datasheets/vendors/ti/*/*.pdf; do
    if [ ! -f "${pdf%.pdf}.ko.md" ]; then
        echo ""
        echo "=== 처리 중: $pdf ==="
        bash run_pipeline.sh "$pdf"
    else
        echo "⏭  이미 처리됨: $pdf"
    fi
done
```

**팁: 야간 배치로 실행하시면 깨어났을 때 모든 datasheet가 검색 가능 상태**

```bash
# 저녁에 시작, 다음날 결과 확인
nohup bash process_batch.sh > batch.log 2>&1 &

# 다음날 확인
tail -100 batch.log
```

### 2.3 datasheet 업데이트 (개정판 처리)

제조사가 datasheet를 Rev B → Rev C로 업데이트한 경우:

```bash
# 옵션 A: 기존 파일 덮어쓰기 + 재처리 (가장 단순)
rm datasheets/vendors/ti/ADS1256/ADS1256.{md,ko.md,spec.xlsx}
cp ~/Downloads/ADS1256_RevC.pdf datasheets/vendors/ti/ADS1256/ADS1256.pdf
bash run_pipeline.sh datasheets/vendors/ti/ADS1256/ADS1256.pdf

# 인덱스에서 구버전 청크 제거 → 신버전 추가는 5장 참조

# 옵션 B: 버전 병행 보관 (변경점 추적용)
mkdir -p datasheets/vendors/ti/ADS1256/RevC
cp ~/Downloads/ADS1256_RevC.pdf datasheets/vendors/ti/ADS1256/RevC/ADS1256.pdf
bash run_pipeline.sh datasheets/vendors/ti/ADS1256/RevC/ADS1256.pdf

# 두 버전 비교 질의 가능
python scripts/06_chat.py
질문 > ADS1256 RevB와 RevC의 차이점을 정리해줘
```

---

## 3. RAG DB 활용법 — 7가지 핵심 패턴 {#3-rag-db-활용법}

RAG DB의 진짜 가치는 단순 검색을 넘어 **추론·종합·코드 생성**까지 가능한 데 있습니다. 7가지 활용 패턴을 차례로 익히세요.

### 패턴 1: 단순 사실 조회

가장 기본적인 사용. 빠른 답이 필요할 때.

```bash
python scripts/05_query.py "ADS1256의 SPI 최대 클럭은?"
```

**언제 쓰나**: 데이터시트를 열기 귀찮을 때, 회의 중 빠른 확인.

**프롬프트 형식:**
- "X의 Y는?"
- "X의 Y 값을 알려줘"
- "X 핀의 기능은?"

### 패턴 2: 구조화된 정보 추출

표 형식으로 정리된 답이 필요할 때.

```bash
python scripts/05_query.py "ADS1256의 모든 핀을 표로 정리해줘. 핀번호, 이름, 방향, 기능 컬럼으로."
```

답변 예시:
```markdown
| 핀번호 | 이름 | 방향 | 기능 |
|---|---|---|---|
| 1  | AVDD   | Power | 아날로그 전원 (+5V) |
| 2  | AGND   | Power | 아날로그 그라운드 |
| 3  | VREFP  | Input | 양의 기준 전압 입력 |
...
```

**언제 쓰나**: 보고서 작성, 다른 칩과 비교, 회로도 작성 전 정리.

### 패턴 3: 다중 datasheet 비교

RAG의 진짜 강점. 여러 칩의 데이터를 한 번에 검색해서 비교.

```bash
python scripts/06_chat.py
```

```
질문 > ADS1256과 ADS1258의 SPI 인터페이스 차이점을 비교해줘.
       최대 클럭, CPOL/CPHA 모드, 데이지체인 지원 여부, 동시 변환 채널 수를 표로.

💬 두 칩의 SPI 인터페이스 비교:

| 항목 | ADS1256 | ADS1258 |
|---|---|---|
| SPI 최대 클럭 | 1.92 MHz | 8 MHz |
| CPOL | 0 | 0 |
| CPHA | 1 | 1 |
| 데이지체인 | ✗ 미지원 | ✓ 지원 |
| 동시 변환 채널 | 8 (멀티플렉싱) | 16 (멀티플렉싱) |

📎 참조: ADS1256.ko.md, ADS1258.ko.md
```

**언제 쓰나**: 부품 선정, BOM 검토, 기존 설계의 대체 부품 찾기.

### 패턴 4: RTL 스펙 도출

datasheet에서 직접 Verilog 파라미터·타이밍을 뽑아내는 패턴. **사용자분 워크플로의 핵심**.

```
질문 > ADS1256 SPI 인터페이스를 마스터로 구동하는 RTL 모듈 작성에 필요한
       모든 타이밍 파라미터를 Verilog parameter 정의 형식으로 정리해줘.
       단위 ns로 통일하고, 셋업/홀드/전파지연 모두 포함.

💬 ADS1256 SPI 마스터 RTL용 타이밍 파라미터:

```verilog
// ADS1256 SPI Timing Parameters (from datasheet Table 1)
// 모든 값 ns 단위, AVDD=5V, DVDD=3.3V 기준

// SCLK 타이밍
parameter T_SCLK_MIN  = 521;   // SCLK 주기 최소 (1.92MHz 최대)
parameter T_SCLK_HIGH = 200;   // SCLK High 최소
parameter T_SCLK_LOW  = 200;   // SCLK Low 최소

// CS 타이밍
parameter T_CSSC      = 50;    // CS↓ → 첫 SCLK↑ 셋업
parameter T_SCCS      = 50;    // 마지막 SCLK↓ → CS↑ 홀드
parameter T_CSH       = 100;   // CS High 최소 (트랜잭션 간)

// 데이터 타이밍
parameter T_DI_SU     = 50;    // DIN 셋업 (SCLK↑ 기준)
parameter T_DI_HD     = 50;    // DIN 홀드
parameter T_DO_DLY    = 50;    // SCLK↓ → DOUT 유효 (전파지연)

// 명령 간 딜레이
parameter T_DLY_RDATA = 50000; // RDATA 명령 후 데이터 출력까지
parameter T_DLY_CMD   = 1000;  // 일반 명령 간 최소 간격
```

📎 참조: ADS1256.ko.md (Section "Timing Characteristics", "SPI Interface")
```

**언제 쓰나**: RTL 코딩 시작 전, 검증 환경 준비 시, STA 제약 작성 시.

**프롬프트 팁**:
- "Verilog parameter 형식으로"라고 명시
- 단위 통일 요청 ("ns로 통일")
- 카테고리 분리 요청 ("셋업/홀드/전파지연 분류")

### 패턴 5: 검증 시나리오 도출

datasheet를 기반으로 UVM 테스트케이스 목록 자동 생성.

```
질문 > ADS1256 SPI 인터페이스 RTL을 검증하기 위한 UVM 테스트케이스 목록을 만들어줘.
       각 테스트의 목적, 검증 포인트, 예상 결과를 표로 정리.
       정상 동작, 경계값, 에러 시나리오를 모두 포함.

💬 ADS1256 SPI 검증 테스트케이스 매트릭스:

## 정상 동작 (Functional)

| TC ID | 목적 | 검증 포인트 | 예상 결과 |
|---|---|---|---|
| TC_F01 | RREG 명령 기본 동작 | 0x10 + addr + count 시퀀스 | 지정 레지스터 값 반환 |
| TC_F02 | WREG 명령 기본 동작 | 0x50 + addr + count + data | 레지스터 갱신 확인 |
| TC_F03 | RDATA 단발 변환 | 0x01 명령 후 24bit 데이터 수신 | DRDY↓ 후 t_DLY_RDATA 대기 |
| TC_F04 | SYNC + WAKEUP 시퀀스 | 동기 변환 트리거 | 정확한 변환 타이밍 |
...

## 경계값 (Boundary)

| TC ID | 목적 | 검증 포인트 | 예상 결과 |
|---|---|---|---|
| TC_B01 | SCLK 최대 주파수 | 1.92 MHz 정확히 | 정상 통신 |
| TC_B02 | SCLK 최소 셋업/홀드 | t_DI_SU=50ns 정확히 | 데이터 정확 캡처 |
| TC_B03 | CS High 최소 시간 | t_CSH=100ns 정확히 | 다음 트랜잭션 정상 시작 |
...

## 에러 시나리오 (Error)

| TC ID | 목적 | 검증 포인트 | 예상 결과 |
|---|---|---|---|
| TC_E01 | 셋업 위반 | t_DI_SU=40ns (10ns 부족) | 메타스태빌리티 검출 또는 데이터 오류 |
| TC_E02 | CS 비활성 중 SCLK | CS=High 상태로 SCLK 토글 | 무시되어야 함 |
| TC_E03 | 잘못된 명령 코드 | 0xFF 같은 미정의 명령 | NOP 처리 또는 무시 |
...
```

**언제 쓰나**: 검증 계획서 작성, 커버리지 모델 설계, 버그 재현 시나리오 도출.

### 패턴 6: 어써션 자동 생성

SVA 어써션을 datasheet 타이밍 명세에서 직접 추출.

```
질문 > ADS1256 SPI 통신의 타이밍 위반을 검출하는 SystemVerilog Assertion(SVA)들을
       작성해줘. 셋업 위반, 홀드 위반, CS-SCLK 관계, RDATA 응답 타이밍 모두 포함.

💬 ADS1256 SPI Timing Assertions:

```systemverilog
// 1. CS↓ → 첫 SCLK↑ 셋업 타임 (t_CSSC ≥ 50ns)
property p_cs_to_sclk_setup;
    @(posedge sclk) disable iff (rst_n)
    $rose(sclk) |-> ($time - $past($fell(cs_n)) >= 50);
endproperty
a_cs_setup: assert property(p_cs_to_sclk_setup)
    else $error("CSSC violation: %0t", $time);

// 2. DIN 셋업 (t_DI_SU ≥ 50ns before SCLK↑)
property p_din_setup;
    @(posedge sclk) disable iff (rst_n)
    !$stable(din, 50ns);  // SCLK↑ 50ns 전부터 안정
endproperty
a_din_setup: assert property(p_din_setup)
    else $error("DIN setup violation");

// 3. DIN 홀드 (t_DI_HD ≥ 50ns after SCLK↑)
property p_din_hold;
    @(posedge sclk) disable iff (rst_n)
    1'b1 |=> $stable(din)[*50];  // 단순화 표현
endproperty

// 4. SCLK 주기 (≥ 521ns)
property p_sclk_period;
    @(posedge sclk) disable iff (rst_n)
    1'b1 |=> ($time - $past($rose(sclk)) >= 521);
endproperty

// 5. RDATA 명령 후 응답 타이밍 (t_DLY_RDATA ≥ 50us)
property p_rdata_response;
    @(posedge sclk) disable iff (rst_n)
    (cmd == 8'h01) |=> ##[50000:$] !drdy_n;
endproperty
```

📎 참조: ADS1256.ko.md (Section "SPI Timing Characteristics")
```

**언제 쓰나**: 검증 환경 구축, 인터페이스 컴플라이언스 체크, 침묵 버그 검출.

### 패턴 7: 설계 의사결정 지원

복합 추론이 필요한 질문. 여러 청크의 정보를 종합.

```
질문 > 우리 시스템에서 24bit ADC가 필요한데 다음 조건을 만족해야 해:
       - 입력 채널 16개 이상
       - SPI 인터페이스 (FPGA에서 제어)
       - 동작 전압 3.3V 단일 공급
       - 샘플링 속도 최소 1 kSPS
       - 패키지 크기 가급적 작게
       
       내 RAG DB에 있는 칩 중 후보를 추천하고 비교 분석해줘.

💬 검색 결과, 사용자 조건에 부합하는 후보:

## 1순위 후보: ADS1258
- 채널: 16채널 ✓
- SPI: 최대 8 MHz ✓
- 전원: 5V/3.3V 듀얼 (3.3V 단일 ✗)
- 샘플링: 23.7 kSPS ✓
- 패키지: TQFP-32 (5×5 mm)
**결론: 전원 조건 불만족**

## 2순위 후보: ADS1148  
- 채널: 4 차동 또는 7 단일 (16 미달 ✗)
- 결론: 조건 불만족, 제외

## 추천: ADS1258 + 전원 변환 추가
ADS1258이 가장 근접한 후보지만 5V 전원이 필요합니다.
LDO(예: TPS7A47) 추가로 3.3V → 5V 보드 내 변환 권장.

만약 전원 조건이 절대적이면, RAG DB에 없는 추가 칩 검토 필요:
- AD7124 시리즈 (ADI, 8채널, 단일 3.3V) - datasheet 미보유
- LTC2380 시리즈 (ADI, 단일 채널, 단일 3.3V) - datasheet 미보유

📎 참조: ADS1258.ko.md, ADS1148.ko.md
```

**언제 쓰나**: 부품 선정 회의 준비, BOM 초안 작성, 설계 검토 회의.

---

## 4. 실전 시나리오 모음 — 30개 질의 예시 {#4-실전-시나리오}

복사해서 바로 쓰실 수 있도록 카테고리별로 정리했습니다.

### 4.1 핀·신호 분석

```
1. ADS1256의 모든 디지털 입력 핀과 그 기능을 표로 정리해줘
2. RESET 핀의 활성 조건과 리셋 후 시퀀스를 단계별로 설명해줘
3. DRDY 핀이 Low가 되는 모든 조건과 클리어되는 방법은?
4. CLKIN과 외부 클럭 사용 시 주의사항은?
5. 모든 전원 핀의 디커플링 캡 권장값을 정리해줘
```

### 4.2 레지스터·비트필드

```
6. STATUS 레지스터의 모든 비트필드를 비트 위치, 이름, 기본값, 기능으로 정리
7. 게인을 1배에서 64배로 변경하려면 어떤 레지스터의 어떤 비트를 어떻게 설정?
8. 레지스터 0x00부터 0x0A까지의 리셋 시 기본값을 모두 알려줘
9. write-1-to-clear 동작하는 모든 비트필드 목록
10. SYNC 명령 후 어떤 레지스터들이 자동 갱신되나?
```

### 4.3 타이밍 분석

```
11. SPI 최대 클럭 주파수와 그 조건(전원전압, 부하 등)
12. 셋업/홀드 타임을 1.8V/3.3V/5V 각각 정리
13. 리셋부터 첫 유효 데이터까지의 모든 타이밍 시퀀스
14. SLEEP 모드 진입과 해제에 걸리는 시간
15. 동기 변환(SYNC) 시 채널 간 시간차는?
```

### 4.4 RTL 구현 직결

```
16. SPI 마스터 RTL을 위한 모든 타이밍 파라미터를 Verilog parameter 형태로 정리
17. 이 칩의 SPI 모드(CPOL/CPHA)는? CPOL=0, CPHA=1 가정한 코드 예시 검증해줘
18. 24bit 데이터 읽기 RDATA 명령 시퀀스를 SystemVerilog 의사코드로 작성
19. 레지스터 쓰기/읽기 FSM의 상태 다이어그램을 텍스트 형식으로 그려줘
20. 데이지 체인 구성 시 첫째와 마지막 칩의 차이점
```

### 4.5 검증 시나리오

```
21. SPI 인터페이스 RTL 검증용 UVM 테스트케이스 목록 (정상/경계/에러 분류)
22. 셋업/홀드 위반을 검출하는 SystemVerilog Assertion 작성
23. 코드 커버리지 외에 추가 필요한 functional coverage point 제안
24. 이 칩 검증 시 흔히 놓치는 코너 케이스는?
25. 노이즈에 민감한 아날로그 핀 검증 시 주의사항
```

### 4.6 시스템 설계

```
26. 이 ADC를 STM32F4와 연결할 때 필요한 핀 매핑과 펌웨어 시퀀스
27. PCB 레이아웃 시 분리해야 할 그라운드 영역과 가드링 권고사항
28. 멀티 칩 동기 변환 시스템 구성 방법
29. EMC 인증 통과를 위한 칩 측 권고사항
30. 외장 부품(레퍼런스 IC, 클럭 IC) BOM 추천
```

### 4.7 문서화·보고

```
31. 이 칩의 핵심 특징을 5줄로 요약해줘 (영업용)
32. 사내 DRC 체크리스트 형식으로 정리 (전기/타이밍/전원)
33. 신입 엔지니어용 5분 학습 자료로 변환
34. PRD(제품 요구사항 문서)에 인용할 만한 핵심 스펙 5개
35. 경쟁 제품과의 차별점을 강조한 비교표
```

---

## 5. 인덱스 관리 — 갱신 주기와 방법 {#5-인덱스-관리}

RAG DB는 살아있는 자산입니다. 적절한 주기로 갱신해야 가치를 유지합니다.

### 5.1 인덱스 갱신이 필요한 4가지 상황

| 상황 | 빈도 | 방법 |
|---|---|---|
| **상황 1**: 신규 datasheet 추가 | 수시 | `--add` 단일 추가 |
| **상황 2**: 기존 datasheet 개정판 교체 | 분기/반기 | 청크 삭제 후 재추가 |
| **상황 3**: 임베딩 모델 변경 | 연 1회 미만 | 전체 `--reset` |
| **상황 4**: 인덱스 손상 의심 | 사고 시 | 전체 `--reset` |

### 5.2 상황 1: 신규 datasheet 추가 (가장 흔함)

새 datasheet 1권을 처리하면서 자동 추가되는 게 정상 흐름입니다:

```bash
bash run_pipeline.sh datasheets/vendors/ti/NEW_CHIP/NEW_CHIP.pdf
# 마지막 단계가 자동으로 인덱스 추가
```

수동으로 별도 추가하는 경우:

```bash
python scripts/04_build_index.py --add datasheets/vendors/ti/NEW_CHIP/NEW_CHIP.ko.md
```

**소요 시간**: datasheet 1권 (200~500청크) 기준 30초~3분.

### 5.3 상황 2: 개정판 교체 (분기/반기 권장)

제조사가 datasheet를 개정하면 RAG DB의 구버전 정보가 잘못된 답을 줍니다. 정기 점검이 필요합니다.

#### 점검 주기 권장: 분기 1회

매 분기 첫 주에 다음 체크리스트:

```bash
# 분기 점검 스크립트 (~/bin/quarterly_check.sh)
#!/bin/bash

echo "=== 분기 datasheet 개정 점검 ==="
echo ""

# 보유 datasheet 목록
for pdf in datasheets/vendors/*/*/*.pdf; do
    chip=$(basename "$pdf" .pdf)
    age_days=$(( ($(date +%s) - $(stat -c %Y "$pdf")) / 86400 ))
    
    # 6개월 이상 된 datasheet 표시
    if [ $age_days -gt 180 ]; then
        echo "⚠️  $chip: ${age_days}일 경과 — 제조사 사이트 확인 권장"
    fi
done
```

#### 개정판 발견 시 처리

```bash
# 1. 구버전 청크 인덱스에서 제거
python -c "
import chromadb
client = chromadb.PersistentClient(path='./datasheets/.chromadb')
col = client.get_collection('datasheets')

# 특정 파일의 모든 청크 ID 조회
results = col.get(where={'file_name': 'ADS1256.ko.md'})
print(f'삭제 대상: {len(results[\"ids\"])}청크')

# 삭제
if results['ids']:
    col.delete(ids=results['ids'])
    print('✓ 삭제 완료')
"

# 2. 신버전 파일 교체
mv ~/Downloads/ADS1256_RevD.pdf datasheets/vendors/ti/ADS1256/ADS1256.pdf
rm datasheets/vendors/ti/ADS1256/ADS1256.{md,ko.md,spec.xlsx}

# 3. 신버전 처리 + 인덱스 추가
bash run_pipeline.sh datasheets/vendors/ti/ADS1256/ADS1256.pdf
```

#### 자동화 스크립트 (`scripts/refresh_chip.sh` 만들기 권장)

```bash
#!/bin/bash
# refresh_chip.sh - datasheet 1권을 신버전으로 교체
set -e

if [ -z "$1" ] || [ -z "$2" ]; then
    echo "사용법: bash refresh_chip.sh <기존PDF> <새PDF>"
    echo "예: bash refresh_chip.sh datasheets/vendors/ti/ADS1256/ADS1256.pdf ~/Downloads/ADS1256_RevD.pdf"
    exit 1
fi

OLD_PDF="$1"
NEW_PDF="$2"
DIR=$(dirname "$OLD_PDF")
STEM=$(basename "$OLD_PDF" .pdf)

echo "1. 인덱스에서 구버전 청크 제거..."
python -c "
import chromadb
client = chromadb.PersistentClient(path='./datasheets/.chromadb')
col = client.get_collection('datasheets')
results = col.get(where={'file_name': '${STEM}.ko.md'})
if results['ids']:
    col.delete(ids=results['ids'])
    print(f'  ✓ ${STEM}.ko.md 청크 {len(results[\"ids\"])}개 삭제')
else:
    print('  (제거할 청크 없음)')
"

echo "2. 구 파일 백업 후 신버전 배치..."
BACKUP_DIR="$DIR/_backup_$(date +%Y%m%d)"
mkdir -p "$BACKUP_DIR"
mv "$DIR/$STEM".{md,ko.md,spec.xlsx,pdf} "$BACKUP_DIR/" 2>/dev/null || true
cp "$NEW_PDF" "$DIR/$STEM.pdf"

echo "3. 신버전 처리..."
bash run_pipeline.sh "$DIR/$STEM.pdf"

echo ""
echo "✅ 완료. 백업 위치: $BACKUP_DIR"
```

### 5.4 상황 3: 임베딩 모델 변경 (드물지만 중요)

더 좋은 임베딩 모델로 교체하실 때. 인덱스를 **반드시 처음부터 재구축**해야 합니다 (서로 다른 모델은 벡터 공간이 호환 안 됨).

```bash
# 1. config/.env 수정
sed -i 's|EMBEDDING_MODEL=.*|EMBEDDING_MODEL=Qwen/Qwen3-Embedding-4B|' config/.env

# 2. 04_build_index.py와 05_query.py의 instruction 수정 (모델별 권장값)
# Qwen3 권장:
# QUERY_INSTRUCTION = "Instruct: Given a query about ASIC datasheets...\nQuery: "

# 3. 인덱스 완전 재구축
python scripts/04_build_index.py --reset
```

**언제 변경할 가치가 있나:**
- 검색 결과가 자주 부정확해서 답변 품질이 저하될 때
- 새로운 SOTA 모델이 출시되어 명확한 우위 데이터가 있을 때
- 한국어 검색에서 영어 청크가 자주 누락되거나 그 반대일 때

**변경하지 말아야 할 때:**
- 단순히 호기심으로 (재인덱싱 시간 낭비)
- 검색 품질 문제가 임베딩이 아니라 청킹·번역 단계에서 비롯될 때

### 5.5 상황 4: 인덱스 손상 의심

다음 증상 발견 시 인덱스 재구축:

- 무관한 결과만 반환됨 (예: ADC 질문에 GPIO 답변)
- ChromaDB 에러 메시지 발생
- collection.count()가 비정상적으로 작거나 큼

```bash
# 진단
python -c "
import chromadb
client = chromadb.PersistentClient(path='./datasheets/.chromadb')
col = client.get_collection('datasheets')
print(f'총 청크 수: {col.count()}')

# 파일별 청크 분포
all_meta = col.get()['metadatas']
from collections import Counter
files = Counter(m.get('file_name') for m in all_meta)
for fname, cnt in sorted(files.items(), key=lambda x: -x[1]):
    print(f'  {fname}: {cnt}청크')
"

# 손상 확인되면 완전 재구축
python scripts/04_build_index.py --reset
```

### 5.6 인덱스 백업 (분기마다 권장)

ChromaDB는 단순 파일이라 디렉토리 통째로 백업하면 됩니다:

```bash
# 분기별 백업
DATE=$(date +%Y%m%d)
tar czf ~/backups/chromadb_${DATE}.tar.gz datasheets/.chromadb/

# 복원
cd ~/datasheet_rag
tar xzf ~/backups/chromadb_20260801.tar.gz
```

**권장 백업 주기**: 분기 1회 + 임베딩 모델 변경 직전.

### 5.7 인덱스 통계 확인

자주 쓰는 정보를 한 번에 확인하는 유틸:

```python
# scripts/index_stats.py
import chromadb
from pathlib import Path
from collections import Counter
import sys

sys.path.insert(0, str(Path(__file__).parent))
from _common import get_index_dir

client = chromadb.PersistentClient(path=str(get_index_dir()))
col = client.get_collection("datasheets")

print(f"=== Datasheet RAG Index 통계 ===\n")
print(f"총 청크 수: {col.count():,}")

if col.count() == 0:
    print("(인덱스 비어있음)")
    sys.exit()

all_meta = col.get()['metadatas']

# 파일별 분포
files = Counter(m.get('file_name', '?') for m in all_meta)
print(f"\n등록된 datasheet: {len(files)}개")
for fname, cnt in sorted(files.items(), key=lambda x: -x[1])[:20]:
    print(f"  {fname:40s} {cnt:4d}청크")

if len(files) > 20:
    print(f"  ... 외 {len(files) - 20}개")
```

```bash
python scripts/index_stats.py
```

### 5.8 갱신 주기 종합 권장

| 작업 | 권장 주기 | 트리거 |
|---|---|---|
| 신규 datasheet 추가 | 수시 | 새 칩 검토할 때마다 |
| 개정판 점검 | 분기 1회 | 분기 첫 주 정기 작업 |
| 인덱스 백업 | 분기 1회 | 점검과 함께 |
| 임베딩 모델 갱신 검토 | 반기 1회 | 6월/12월 |
| 전체 재인덱싱 | 연 1~2회 | 모델 변경 또는 손상 시 |
| 통계 확인 | 월 1회 | 월 첫 영업일 |

---

## 6. 프롬프팅 베스트 프랙티스 {#6-프롬프팅}

같은 데이터라도 질문 방식에 따라 답변 품질이 크게 달라집니다.

### 6.1 좋은 질문 vs 나쁜 질문

#### ❌ 나쁨: 너무 광범위
```
질문 > ADS1256에 대해 알려줘
```
→ 일반 소개만 받고 구체적 정보 없음

#### ✅ 좋음: 구체적 + 맥락 + 형식 지정
```
질문 > ADS1256의 SPI 인터페이스 중 RDATA 명령에 대해
       명령 코드, 응답 시퀀스, 타이밍 제약을 단계별로 설명해줘
```

### 6.2 프롬프트 구조 5요소

좋은 질의는 다음 요소를 갖춥니다:

1. **대상 명시**: "ADS1256의 SPI 인터페이스 중 RDATA"
2. **추출 항목**: "명령 코드, 응답 시퀀스, 타이밍"
3. **형식 지정**: "표로", "Verilog parameter로", "단계별로"
4. **단위·기준**: "ns 단위로", "AVDD=5V 기준"
5. **목적 (선택)**: "RTL 구현용", "검증 시나리오용"

### 6.3 자주 쓰는 형식 지정어

| 원하는 결과 | 명시할 표현 |
|---|---|
| Verilog 코드 | "Verilog parameter 형식으로", "SystemVerilog 의사코드로" |
| 표 | "표로 정리해줘. 컬럼은 X, Y, Z" |
| 단계별 시퀀스 | "단계별로", "순서대로 번호 매겨서" |
| 비교 분석 | "차이점을 표로", "장단점 비교" |
| 코드 예시 | "코드 예시 포함해서" |
| 요약 | "5줄로 요약", "핵심 3개만" |

### 6.4 멀티턴 활용 (06_chat.py)

복잡한 질문은 여러 턴에 나눠서 점진적으로 좁혀가세요:

```
턴 1: ADS1256 SPI 인터페이스의 모든 명령어를 표로 정리해줘
턴 2: 그중 데이터 변환 관련 명령어만 더 자세히 설명해줘
턴 3: SYNC 명령의 동작 시퀀스를 RTL 구현 관점에서 정리
턴 4: 그 시퀀스를 검증하기 위한 어써션을 SystemVerilog로 작성

# 새 주제로 전환 시
턴 5: /reset
턴 6: 이번엔 ADC의 노이즈 특성에 대해 ...
```

### 6.5 검색 정확도 높이는 팁

#### top-k 조정
검색 결과가 부족하면:
```bash
python scripts/05_query.py "타이밍 정리" --top-k 10
# 기본 5에서 10으로 증가
```

복잡한 질문일수록 top-k를 높이세요. 단, 너무 높으면 무관한 청크가 섞입니다.

#### 키워드 명시
모호한 표현보다 datasheet에 실제 등장하는 영문 용어를:

```
❌ "초기 설정 시간"
✅ "리셋 후 t_POR 또는 wake-up time"

❌ "데이터 안정 시간"
✅ "settling time 또는 t_settle"
```

#### 다중 검색어 결합
```
질문 > "DRDY", "data ready", "conversion complete" 신호의
       동작과 차이점을 정리해줘
```

---

## 7. 문제 해결 — 자주 만나는 상황 {#7-문제-해결}

### 7.1 검색 결과가 부정확

**증상**: 분명히 datasheet에 있는 내용인데 "명시되지 않음"이라고 답함.

**진단:**
```bash
# 1. 청크가 인덱스에 들어갔는지 확인
python scripts/index_stats.py

# 2. 직접 grep으로 원본에 있는지 확인
grep -i "drdy" datasheets/vendors/ti/ADS1256/ADS1256.ko.md
```

**해결책:**

원인별로 다릅니다:

| 원인 | 해결 |
|---|---|
| 청크가 인덱스에 없음 | `python scripts/04_build_index.py --add <file>` |
| 청킹 시 표가 깨짐 | `02_translate.py --max-chars 6000` 후 재인덱싱 |
| 키워드가 한국어로만 검색됨 | 영문 원어로 다시 질의 |
| 임베딩 모델이 한국어 약함 | 모델 변경 검토 (5.4 참조) |

### 7.2 답변에 datasheet 외 정보가 섞임

**증상**: LLM이 일반 지식으로 추측해서 답함.

**해결**: 시스템 프롬프트가 적용되도록 직접 인용 요청

```
질문 > 다음 질문에 대해 datasheet에 명시된 내용만 답하고,
       명시되지 않은 부분은 "datasheet에 명시되지 않음"이라고 표시해줘.
       
       ADS1256의 노이즈 레벨은?
```

### 7.3 표가 자꾸 깨짐

**증상**: 변환·번역 후 .md의 표가 부서져서 검색이 안 됨.

**해결**: 페이지 비전 모드 + DPI 상향

```bash
# DPI 300 → 400으로 (해상도 향상으로 표 인식 개선)
python scripts/01_convert.py datasheet.pdf --mode pages --dpi 400
```

여전히 안 되면 해당 페이지만 별도 추출 후 수동 보정:

```bash
# 14페이지만 PNG로
pdftoppm -png -r 400 -f 14 -l 14 datasheet.pdf page

# 페이지 14를 LLM으로 직접 분석
python -c "
from openai import OpenAI
import os, base64
client = OpenAI(api_key=os.environ['ZAI_API_KEY'], base_url='https://api.z.ai/api/paas/v4')
with open('page-14.png', 'rb') as f:
    img = base64.b64encode(f.read()).decode()
resp = client.chat.completions.create(
    model='glm-4.5v',
    messages=[{'role': 'user', 'content': [
        {'type': 'text', 'text': '이 페이지의 모든 표를 Markdown으로 변환해줘'},
        {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{img}'}}
    ]}]
)
print(resp.choices[0].message.content)
" > page14_tables.md
```

### 7.4 인덱싱이 너무 느림

**증상**: 청크당 5초 이상.

**해결책 우선순위:**

1. **swap 사용 여부 확인** — RAM 부족 시 디스크 스왑으로 100배 느려짐
   ```bash
   free -h
   # 사용 가능 메모리가 1GB 미만이면 다른 프로세스 종료
   ```

2. **batch_size 조정**
   ```python
   # 04_build_index.py
   embed_batch_size=4  # 8 → 4로 (RAM 여유 부족)
   ```

3. **임베딩 모델 다운그레이드**
   ```env
   EMBEDDING_MODEL=Qwen/Qwen3-Embedding-0.6B  # 568M → 600M (실제로는 더 가벼움)
   ```

### 7.5 멀티턴 대화에서 맥락 잃음

**증상**: 06_chat.py에서 이전 질문 내용을 잊어버림.

**해결**: 매 질의마다 명시적 맥락 추가

```
턴 1: ADS1256 SPI 명령 RDATA의 동작은?
턴 2: (앞서 말한 RDATA 명령에 대해) 그 명령의 응답 타이밍은?
       ↑ "(앞서 말한 X에 대해)" 명시
```

또는 질문이 너무 많아지면 `/reset` 후 핵심 내용 다시 입력:

```
턴 N: /reset
턴 N+1: 지금부터 ADS1256의 RDATA 명령에 대해서만 다룰 거야.
        앞서 다룬 명령 코드와 응답 시퀀스를 다시 정리하고,
        타이밍 위반 검출 어써션을 작성해줘.
```

---

## 8. 고급 활용 — 데이터 통합과 자동화 {#8-고급-활용}

### 8.1 사내 wiki 연동

생성된 .ko.md를 사내 위키(Confluence, GitLab Wiki, Obsidian)로 자동 동기화:

```bash
# 매일 새벽 3시 동기화 (cron)
0 3 * * * rsync -av ~/datasheet_rag/datasheets/vendors/ ~/wiki/datasheets/
```

Obsidian 사용 시 `~/datasheet_rag/datasheets`를 vault로 직접 열면 wiki-link로 칩 간 비교 노트 가능:

```markdown
# 24bit ADC 비교 노트
[[ADS1256.ko]]는 8채널인데 [[ADS1258.ko]]는 16채널.
대신 [[ADS1256.ko|ADS1256]]이 노이즈가 더 좋음.
```

### 8.2 RTL 코드와 인접 배치

ASIC 프로젝트 디렉토리 안에 datasheet 인덱스를 같이 둬서, 코드 리뷰 시 즉시 참조:

```
my_asic_project/
├── rtl/
│   ├── spi_master.sv
│   └── adc_controller.sv
├── verification/
│   └── tb_spi_master.sv
└── datasheets/                 ← 심볼릭 링크 또는 통합
    └── .chromadb/
```

VS Code 통합 (확장 기능 또는 단축키):

```bash
# .vscode/tasks.json에 등록
{
  "label": "Query Datasheet",
  "type": "shell",
  "command": "cd ${workspaceFolder} && python ~/datasheet_rag/scripts/05_query.py '${input:query}'"
}
```

### 8.3 코드 생성 파이프라인

datasheet → RTL 스켈레톤 자동 생성:

```bash
# generate_rtl_skeleton.sh
#!/bin/bash
CHIP=$1
INTERFACE=$2

python scripts/05_query.py "
$CHIP의 $INTERFACE 인터페이스를 마스터로 구동하는 SystemVerilog 모듈의
스켈레톤 코드를 작성해줘. 다음을 포함:
- 모든 타이밍 파라미터를 parameter로 정의
- 모든 명령어를 enum 또는 localparam으로 정의
- 기본 FSM 상태 정의
- 인터페이스 신호 declaration
- 주요 always 블록 골격 (구현 부분은 // TODO 표시)
" --top-k 10
```

```bash
bash generate_rtl_skeleton.sh ADS1256 SPI > rtl/ads1256_spi_master.sv
# 이후 // TODO 부분만 손으로 채우면 됨
```

### 8.4 검증 환경 자동 생성

```bash
# generate_uvm_tb.sh
python scripts/05_query.py "
$1의 $2 인터페이스용 UVM testbench의 핵심 구성요소를 SystemVerilog로 작성:
- agent (driver, monitor, sequencer)
- transaction class
- 기본 sequence 5개
- coverage 모델 골격
- assertion 5개 (타이밍 위반 검출)
" --top-k 10 > verification/$1_$2_tb.sv
```

### 8.5 정기 보고서 자동 생성

월간 datasheet 활용 보고서:

```bash
# monthly_report.sh
#!/bin/bash
MONTH=$(date +%Y-%m)
REPORT="reports/datasheet_${MONTH}.md"

mkdir -p reports
{
    echo "# Datasheet RAG 월간 보고서 - $MONTH"
    echo ""
    echo "## 인덱스 현황"
    python scripts/index_stats.py
    echo ""
    echo "## 신규 추가된 datasheet"
    find datasheets -name "*.pdf" -newer reports/.last_report -exec basename {} \;
    
    touch reports/.last_report
} > "$REPORT"

echo "✅ 생성: $REPORT"
```

cron 등록:
```bash
# 매월 1일 오전 9시
0 9 1 * * cd ~/datasheet_rag && bash monthly_report.sh
```

### 8.6 Slack/Teams 알림 통합

datasheet 처리 완료 알림:

```bash
# run_pipeline.sh 끝부분에 추가
SLACK_HOOK="https://hooks.slack.com/services/..."
curl -X POST -H 'Content-type: application/json' \
    --data "{\"text\":\"✅ Datasheet 처리 완료: $STEM ($(date))\"}" \
    "$SLACK_HOOK"
```

### 8.7 다른 RAG 도구로 데이터 export

ChromaDB 데이터를 다른 시스템으로 옮기실 때:

```python
# export_to_jsonl.py - LangChain, Haystack 등으로 마이그레이션용
import chromadb
import json
from pathlib import Path

client = chromadb.PersistentClient(path='./datasheets/.chromadb')
col = client.get_collection('datasheets')

all_data = col.get(include=['documents', 'metadatas', 'embeddings'])

with open('datasheets_export.jsonl', 'w', encoding='utf-8') as f:
    for i, doc_id in enumerate(all_data['ids']):
        record = {
            'id': doc_id,
            'text': all_data['documents'][i],
            'metadata': all_data['metadatas'][i],
            # 'embedding': all_data['embeddings'][i],  # 필요시 활성화
        }
        f.write(json.dumps(record, ensure_ascii=False) + '\n')

print(f'✅ 내보내기 완료: {len(all_data["ids"])}건')
```

---

## 📌 빠른 참조 — 가장 자주 쓰는 명령어 10개

```bash
# 1. 새 datasheet 풀 처리
bash run_pipeline.sh datasheets/vendors/<vendor>/<chip>/<chip>.pdf

# 2. 단발 질의
python scripts/05_query.py "질문..."

# 3. 대화형 질의
python scripts/06_chat.py

# 4. 단일 파일 인덱스 추가
python scripts/04_build_index.py --add <file.ko.md>

# 5. 전체 재인덱싱
python scripts/04_build_index.py --reset

# 6. 인덱스 통계
python scripts/index_stats.py

# 7. 보안 모드 전환 (NDA용)
sed -i 's/^LLM_PROVIDER=.*/LLM_PROVIDER=ollama/' config/.env

# 8. PDF만 텍스트로 빠르게 변환
python scripts/01_convert.py file.pdf --mode text

# 9. 인덱스 백업
tar czf ~/backups/chromadb_$(date +%Y%m%d).tar.gz datasheets/.chromadb/

# 10. 가상환경 활성화 (매 세션 시작)
source ~/venvs/ds_rag/bin/activate
```

---

## 🎯 마지막 조언

**6주 사용 로드맵 (제안):**

- **1주차**: 작은 칩 5개로 풀 파이프라인 익숙해지기
- **2주차**: 자주 쓰는 칩 20개 인덱싱 + 일상 질의 패턴 7가지 시도
- **3주차**: RTL 코드 작성 시 RAG 활용 (패턴 4 집중)
- **4주차**: UVM 검증 환경 구축 시 RAG 활용 (패턴 5,6 집중)
- **5주차**: 사내 wiki 연동 또는 자동화 스크립트 1개 추가
- **6주차**: 분기 점검 루틴 정착 + 본인만의 프롬프트 템플릿 5개 정리

처음에는 단순 검색 (패턴 1~2)으로 시작하고, **점진적으로 패턴 4~7로 발전**하시면 RAG의 진짜 가치를 체감하실 수 있습니다.

가장 중요한 점: **본인이 모르는 칩으로 처음부터 무리하게 시작하지 마세요.** 익숙한 칩으로 시스템 검증부터 마치고, 그 다음 새 칩 학습 도구로 활용하세요.
