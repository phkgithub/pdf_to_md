# ASIC/RTL 도메인 용어집

번역 시 일관성 확보를 위한 표준 용어 매핑.
`02_translate.py`와 `03_extract_spec.py`가 이 파일을 프롬프트에 포함하여 사용.

## 클럭 / 타이밍

| 영문 | 한국어 표기 | 중국어 | 비고 |
|---|---|---|---|
| rising edge | 상승 엣지 | 上升沿 | |
| falling edge | 하강 엣지 | 下降沿 | |
| setup time | 셋업 타임 | 建立时间 | t_su |
| hold time | 홀드 타임 | 保持时间 | t_h |
| recovery time | 리커버리 타임 | 恢复时间 | |
| removal time | 리무벌 타임 | 移除时间 | |
| propagation delay | 전파 지연 | 传播延迟 | t_pd |
| clock skew | 클럭 스큐 | 时钟偏移 | |
| clock jitter | 클럭 지터 | 时钟抖动 | |
| duty cycle | 듀티 사이클 | 占空比 | |
| clock domain | 클럭 도메인 | 时钟域 | |
| clock domain crossing | 클럭 도메인 크로싱(CDC) | 跨时钟域 | |
| metastability | 메타스태빌리티 | 亚稳态 | |
| synchronization | 동기화 | 同步 | |
| asynchronous | 비동기 | 异步 | |
| latency | 레이턴시 | 延迟/时延 | 단순 시간이 아닌 사이클 수 의미일 때 |
| throughput | 처리량 | 吞吐量 | |

## 신호 / 인터페이스

| 영문 | 한국어 | 중국어 |
|---|---|---|
| assert | 어서트 | 置位/有效 |
| deassert | 디어서트 | 撤销/无效 |
| active high | 액티브 하이 | 高电平有效 |
| active low | 액티브 로우 | 低电평有效 |
| rising/falling edge triggered | 엣지 트리거 | 边沿触发 |
| level sensitive | 레벨 센서티브 | 电平敏感 |
| open drain | 오픈 드레인 | 开漏 |
| push-pull | 푸시풀 | 推挽 |
| tri-state | 트라이스테이트 / 3-상태 | 三态 |
| handshake | 핸드셰이크 | 握手 |
| backpressure | 백프레셔 | 反压 |
| daisy chain | 데이지 체인 | 菊花链 |

## 메모리 / 레지스터

| 영문 | 한국어 | 중국어 |
|---|---|---|
| register map | 레지스터 맵 | 寄存器映射 |
| bit field | 비트필드 | 位域 |
| read-only / RO | 읽기전용(RO) | 只读 |
| write-only / WO | 쓰기전용(WO) | 只写 |
| read-write / RW | 읽기쓰기(RW) | 读写 |
| write-1-to-clear / W1C | W1C(1쓰면 클리어) | 写1清零 |
| reset value | 리셋 값 | 复位值 |
| sticky bit | 스티키 비트 | 粘滞位 |
| volatile | 휘발성 | 易失性 |
| non-volatile | 비휘발성 | 非易失性 |

## 검증 (UVM/SV)

| 영문 | 한국어 | 중국어 |
|---|---|---|
| testbench | 테스트벤치 | 测试平台 |
| stimulus | 스티뮬러스 / 자극 | 激励 |
| coverage | 커버리지 | 覆盖率 |
| functional coverage | 기능 커버리지 | 功能覆盖率 |
| code coverage | 코드 커버리지 | 代码覆盖率 |
| assertion | 어써션 | 断言 |
| constrained random | 제약 랜덤 | 约束随机 |
| scoreboard | 스코어보드 | 记分板 |
| sequence / sequencer | 시퀀스 / 시퀀서 | 序列 / 序列发生器 |
| driver | 드라이버 | 驱动器 |
| monitor | 모니터 | 监视器 |
| agent | 에이전트 | 代理 |
| transaction | 트랜잭션 | 事务 |

## 통신 프로토콜

| 영문 | 한국어 표기 | 비고 |
|---|---|---|
| SPI | SPI | 원문 유지 |
| I2C / I²C | I2C | |
| UART | UART | |
| AXI / AXI4 | AXI / AXI4 | |
| AHB | AHB | |
| APB | APB | |
| chip select | 칩 셀렉트 (CS) | |
| master / slave | 마스터 / 슬레이브 (또는 host/target) | 최신 표준은 host/target |
| MOSI / MISO | MOSI / MISO | 원문 유지 |

## 전기적 특성

| 영문 | 한국어 | 중국어 |
|---|---|---|
| operating voltage | 동작 전압 | 工作电압 |
| supply voltage | 공급 전압 | 供电电压 |
| typical | 대표값 (typ) | 典型值 |
| min / max | 최소 / 최대 | 最小 / 最大 |
| absolute maximum rating | 절대 최대 정격 | 绝对最大额定值 |
| ESD protection | ESD 보호 | 静电保护 |
| leakage current | 누설 전류 | 漏电流 |
| quiescent current | 정지 전류 | 静态电流 |

## 일반 ASIC 용어

| 영문 | 한국어 |
|---|---|
| RTL | RTL |
| netlist | 넷리스트 |
| synthesis | 합성 |
| place and route / P&R | 배치배선 (P&R) |
| static timing analysis / STA | 정적 타이밍 분석 (STA) |
| design rule check / DRC | DRC |
| layout vs schematic / LVS | LVS |
| floorplan | 플로어플랜 |
| pad ring | 패드링 |
| corner case | 코너 케이스 |
| process corner | 프로세스 코너 (FF/SS/TT 등) |

## 번역 규칙 (요약)

1. 신호명, 핀명, 레지스터명은 **항상 원문 영문 그대로** (예: CLK, RESETn, DATA[7:0])
2. 약어 첫 등장: "한국어(약어)" → 이후엔 약어만
3. 단위와 수치는 원문 그대로 (3.3V, 100MHz, 10ns, ±5%)
4. Markdown 표 구조 절대 변경 금지
5. 코드 블록 안 내용 번역 금지
