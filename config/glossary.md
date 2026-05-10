# UVM / SystemVerilog 검증 용어집

## UVM (Universal Verification Methodology)

| 영문 | 한국어 | 설명 |
|------|--------|------|
| UVM | 유니버설 검증 방법론 | SystemVerilog 기반 표준 검증 방법론 |
| uvm_component | UVM 컴포넌트 | UVM 계층 구조의 기본 빌딩 블록 |
| uvm_test | UVM 테스트 | 테스트 최상위 클래스, uvm_component 상속 |
| uvm_env | UVM 환경 | 테스트벤치 구조를 담당하는 클래스 |
| uvm_agent | UVM 에이전트 | 드라이버, 모니터, 시퀀서를 묶는 컴포넌트 |
| uvm_driver | UVM 드라이버 | DUT에 트랜잭션을 구동하는 컴포넌트 |
| uvm_monitor | UVM 모니터 | DUT 신호를 관찰하여 데이터를 수집하는 컴포넌트 |
| uvm_sequencer | UVM 시퀀서 | 시퀀스를 생성하여 드라이버에 전달 |
| uvm_sequence | UVM 시퀀스 | 테스트 자극(stimulus)을 정의하는 클래스 |
| uvm_sequence_item | UVM 시퀀스 아이템 | 단일 트랜잭션 데이터 객체 |
| uvm_subscriber | UVM 서브스크라이버 | 분석 포트에 구독하는 컴포넌트 |
| uvm_analysis_port | UVM 분석 포트 | 옵저버 패턴 기반 다중 구독 데이터 포트 |
| uvm_tlm_analysis_fifo | UVM TLM 분석 FIFO | 두 개 이상의 분석 포트 구독을 위한 FIFO |
| uvm_config_db | UVM 컨피그 DB | 전역 설정 데이터 저장소 |
| uvm_factory | UVM 팩토리 | 동적 객체 생성 메커니즘 |
| uvm_object | UVM 객체 | UVM 데이터 객체의 기본 클래스 |
| uvm_pkg | UVM 패키지 | UVM 클래스 정의를 포함하는 패키지 |
| `uvm_component_utils | UVM 컴포넌트 유틸리티 매크로 | 클래스를 팩토리에 등록하는 매크로 |
| `uvm_object_utils | UVM 객체 유틸리티 매크로 | uvm_object 클래스를 팩토리에 등록 |
| `uvm_info | UVM 정보 매크로 | 정보 메시지 출력 |
| run_test() | 런 테스트 | UVM 시뮬레이션 시작 함수 |
| run_phase() | 런 페이즈 | 시뮬레이션 실행 단계 (시간 소모 가능) |
| build_phase() | 빌드 페이즈 | 테스트벤치 계층 구조를 하향식으로 구축 |
| connect_phase() | 커넥트 페이즈 | 컴포넌트 간 연결을 수행 (상향식) |
| end_of_elaboration_phase() | 엘라보레이션 종료 페이즈 | 구축 완료 후 조정 작업 |
| report_phase() | 리포트 페이즈 | 시뮬레이션 종료 후 결과 보고 |
| raise_objection | 이의 제기 (시작) | 테스트 종료 방지 메커니즘 활성화 |
| drop_objection | 이의 철회 (종료) | 테스트 종료 허용 |
| factory override | 팩토리 오버라이드 | 팩토리가 생성할 객체 타입을 치환 |

## SystemVerilog 기본

| 영문 | 한국어 | 설명 |
|------|--------|------|
| SystemVerilog | 시스템베릴로그 | 하드웨어 검증 및 설계 언어 |
| interface | 인터페이스 | 신호 그룹을 캡슐화하는 SystemVerilog 구조 |
| class | 클래스 | 객체 지향 프로그래밍의 기본 단위 |
| object | 객체 | 클래스의 인스턴스 |
| handle | 핸들 | 객체를 참조하는 변수 (포인터와 유사) |
| constructor (new) | 생성자 | 객체 메모리 할당 및 초기화 |
| extends | 상속 | 기존 클래스를 확장하여 새 클래스 생성 |
| super | 수퍼 | 부모 클래스의 멤버/메서드 참조 |
| virtual method | 가상 메서드 | 런타임에 실제 객체 타입의 메서드 호출 |
| pure virtual | 순수 가상 | 구현이 없는 추상 메서드, 하위 클래스에서 반드시 오버라이드 |
| abstract class | 추상 클래스 | 인스턴스화할 수 없는 기반 클래스 |
| polymorphism | 다형성 | 부모 타입 변수로 다양한 자식 객체 조작 |
| parameterized class | 매개변수화 클래스 | 타입을 매개변수로 받는 제네릭 클래스 |
| static variable | 정적 변수 | 클래스당 하나만 존재하는 전역 변수 |
| static method | 정적 메서드 | 인스턴스 없이 호출 가능한 메서드 |
| package | 패키지 | 클래스 및 변수 정의를 공유하는 네임스페이스 |
| $cast | 캐스트 | 부모 타입을 자식 타입으로 변환 |
| covergroup | 커버그룹 | 기능적 커버리지 측정 구조 |
| enumerated type | 열거형 | 명명된 값의 집합 타입 |
| fork/join_none | 포크/조인_논 | 비블로킹 병렬 스레드 실행 |
| semaphore | 세마포어 | 스레드 동기화 기법 |
| mailbox | 메일박스 | 스레드 간 데이터 전달 큐 |
| struct | 구조체 | 이종 데이터 필드를 묶는 사용자 정의 타입 |

## 검증 개념

| 영문 | 한국어 | 설명 |
|------|--------|------|
| testbench | 테스트벤치 | DUT를 검증하는 환경 |
| DUT (Design Under Test) | 테스트 대상 설계 | 검증할 하드웨어 모듈 |
| BFM (Bus Functional Model) | 버스 기능 모델 | 프로토콜을 캡슐화하는 인터페이스 |
| scoreboard | 스코어보드 | DUT 출력과 예측값을 비교하는 자동 검사기 |
| coverage | 커버리지 | 기능적/구조적 테스트 완료도 측정 |
| functional coverage | 기능적 커버리지 | 명세 기반 테스트 시나리오 달성도 |
| code coverage | 코드 커버리지 | RTL 코드 라인/분기 실행 비율 |
| constrained random stimulus | 제약 랜덤 자극 | 합법적이고 의미 있는 무작위 테스트 입력 |
| self-checking | 자가 검사 | 수동 파형 확인 없이 자동 결과 판정 |
| regression | 리그레이션 | 전체 테스트 스위트 일괄 실행 |
| stimulus | 자극 | DUT에 가해지는 테스트 입력 |
| transaction | 트랜잭션 | DUT와의 단일 상호작용 단위 |
| monitor | 모니터 | DUT 신호를 관찰하여 데이터를 추출하는 컴포넌트 |
| driver | 드라이버 | 트랜잭션을 신호 수준으로 변환하여 DUT에 구동 |
| sequence | 시퀀스 | 테스트 자극의 생성 순서를 정의 |
| sequencer | 시퀀서 | 시퀀스와 드라이버 사이의 중재자 |

## 통신 패턴

| 영문 | 한국어 | 설명 |
|------|--------|------|
| Observer pattern | 옵저버 패턴 | 한 객체가 여러 구독자에게 데이터 브로드캐스트 |
| Factory pattern | 팩토리 패턴 | 런타임에 타입 문자열로 객체 동적 생성 |
| TLM (Transaction-Level Modeling) | 트랜잭션 수준 모델링 | 트랜잭션 단위의 통신 추상화 |
| put port | 풋 포트 | 다른 스레드로 데이터를 송신하는 포트 |
| get port | 겟 포트 | 다른 스레드에서 데이터를 수신하는 포트 |
| TLM FIFO | TLM FIFO | put/get 포트를 연결하는 단일 요소 큐 |
| analysis port | 분석 포트 | 단방향 브로드캐스트 통신 포트 |
| analysis_export | 분석 익스포트 | 서브스크라이버의 구독 접속점 |
| analysis layer | 분석 계층 | 커버리지 및 스코어보드가 위치한 계층 |
| interthread communication | 스레드 간 통신 | 서로 다른 스레드 간 데이터 전달 |
| intrathread communication | 스레드 내 통신 | 단일 스레드 내에서의 메서드 호출 통신 |
| producer/consumer | 생산자/소비자 | 데이터 생성 스레드와 소비 스레드 패턴 |

## 객체 지향 프로그래밍

| 영문 | 한국어 | 설명 |
|------|--------|------|
| OOP (Object-Oriented Programming) | 객체 지향 프로그래밍 | 캡슐화, 상속, 다형성 기반 프로그래밍 패러다임 |
| instantiation | 인스턴스화 | 클래스로부터 객체를 생성 |
| data member | 데이터 멤버 | 클래스 내부의 변수 |
| method | 메서드 | 클래스 내부의 함수/태스크 |
| override | 오버라이드 | 부모 클래스의 메서드를 하위에서 재정의 |
| extension | 확장(상속) | 기존 클래스를 기반으로 새 클래스 정의 |
| encapsulation | 캡슐화 | 구현을 숨기고 인터페이스만 노출 |
| protected | 프로텍티드 | 하위 클래스에서만 접근 가능한 접근 제어자 |
| :: (scope resolution) | 범위 해결 연산자 | 클래스의 정적 멤버에 접근하는 연산자 |
| design pattern | 디자인 패턴 | 검증된 객체 지향 프로그래밍 해법 |
| UML (Unified Modeling Language) | 통합 모델링 언어 | 클래스 계층 구조를 시각적으로 표현 |

## 시뮬레이션

| 영문 | 한국어 | 설명 |
|------|--------|------|
| simulation | 시뮬레이션 | RTL 설계의 동작을 소프트웨어로 실행 |
| RTL (Register Transfer Level) | 레지스터 전송 수준 | 하드웨어 설계 기술 수준 |
| waveform | 웨이브폼 | 시간에 따른 신호 변화 그래프 |
| positive edge | 상승 엣지 | 클럭 신호가 LOW에서 HIGH로 전이 |
| negative edge | 하강 엣지 | 클럭 신호가 HIGH에서 LOW로 전이 |
| synchronous reset | 동기 리셋 | 클럭 엣지에 동기화된 리셋 |
| active-low | 액티브 로우 | LOW일 때 활성화되는 신호 |
| opcode | 옵코드 | 연산 종류를 지정하는 비트 필드 |
| operand | 오퍼랜드 | 연산의 대상이 되는 데이터 |
| ALU (Arithmetic Logic Unit) | 산술 논리 장치 | 산술 및 논리 연산을 수행하는 회로 |
