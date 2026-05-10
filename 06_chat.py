#!/usr/bin/env python3
"""
06_chat.py — 멀티턴 대화형 RAG

특징:
  - 이전 질문/답변 컨텍스트 유지 ("그러면 그 조건에서는?" 같은 후속 질문 가능)
  - condense_plus_context 모드 (이전 대화 요약 + 새 검색 결합)
  - 각 답변마다 참조 소스 표시
  - 명령어: /reset (대화 초기화), /sources (마지막 출처 다시 보기), /exit

사용 예:
  python 06_chat.py
  python 06_chat.py --top-k 8
"""
from __future__ import annotations
import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import (
    get_openai_client, get_llm_config,
    get_embedding_model_name, get_index_dir,
    print_provider_banner,
)


SYSTEM_PROMPT = """당신은 ASIC 설계 전문가 어시스턴트입니다.
대화의 맥락을 유지하면서 datasheet 발췌문(컨텍스트)에 근거해 답변하세요.

답변 규칙:
- 컨텍스트에 없는 내용은 "datasheet에 명시되지 않음"이라고 답하기
- 신호명, 핀명, 레지스터명, 수치는 원문 표기 그대로 유지
- 단위(ns, MHz, V 등) 누락 금지
- 이전 질문에서 언급된 칩/신호의 맥락을 이어가며 답변
- RTL 구현 관련 질문이면 Verilog 파라미터/의사코드로 정리
"""

QUERY_INSTRUCTION = "query: "


def setup_llamaindex():
    """전역 설정 — 임베딩 + LLM."""
    from llama_index.core import Settings
    from llama_index.embeddings.huggingface import HuggingFaceEmbedding
    from llama_index.llms.openai_like import OpenAILike

    api_key, base_url, text_model, _ = get_llm_config()

    Settings.embed_model = HuggingFaceEmbedding(
        model_name=get_embedding_model_name(),
        query_instruction=QUERY_INSTRUCTION,
        text_instruction="",
        embed_batch_size=8,
        trust_remote_code=True,
    )
    Settings.llm = OpenAILike(
        model=text_model,
        api_base=base_url,
        api_key=api_key,
        is_chat_model=True,
        temperature=0.1,
        max_tokens=2000,
    )


def load_index():
    """기존 ChromaDB 인덱스 로드."""
    import chromadb
    from llama_index.core import VectorStoreIndex, StorageContext
    from llama_index.vector_stores.chroma import ChromaVectorStore

    index_dir = get_index_dir()
    chroma_client = chromadb.PersistentClient(path=str(index_dir))

    try:
        collection = chroma_client.get_collection("datasheets")
    except Exception:
        sys.exit(
            f"❌ 인덱스가 없습니다: {index_dir}\n"
            f"   먼저 04_build_index.py를 실행하세요."
        )

    if collection.count() == 0:
        sys.exit("❌ 인덱스가 비어있습니다.")

    print(f"📚 인덱스 로드: {collection.count()} 청크")

    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_ctx = StorageContext.from_defaults(vector_store=vector_store)
    return VectorStoreIndex.from_vector_store(
        vector_store, storage_context=storage_ctx
    )


def make_chat_engine(index, top_k: int):
    """대화 엔진 — condense_plus_context: 대화 압축 + 새 검색 결합."""
    return index.as_chat_engine(
        chat_mode="condense_plus_context",
        similarity_top_k=top_k,
        system_prompt=SYSTEM_PROMPT,
        verbose=False,
    )


def print_sources(response):
    """참조 소스 출력."""
    if not hasattr(response, "source_nodes") or not response.source_nodes:
        print("  (이번 답변에는 검색된 소스가 없습니다)")
        return
    for i, node in enumerate(response.source_nodes, 1):
        meta = node.metadata
        fname = meta.get("file_name", "?")
        score = node.score if node.score is not None else 0.0
        preview = node.text.strip().replace("\n", " ")[:80]
        print(f"  [{i}] {fname}  (유사도: {score:.3f})")
        print(f"      → {preview}...")


def print_help():
    print("""
명령어:
  /reset     - 대화 컨텍스트 초기화 (새 주제 시작 시)
  /sources   - 마지막 답변의 참조 소스 다시 보기
  /help      - 이 도움말
  /exit      - 종료 (또는 Ctrl+D)
""")


def main():
    ap = argparse.ArgumentParser(description="대화형 RAG")
    ap.add_argument("--top-k", type=int, default=5, help="검색할 청크 수")
    args = ap.parse_args()

    print_provider_banner()
    setup_llamaindex()
    index = load_index()
    chat_engine = make_chat_engine(index, args.top_k)

    print("\n💬 대화형 datasheet 질의 모드")
    print("   /help 로 명령어 보기, /exit 로 종료\n")

    last_response = None

    while True:
        try:
            q = input("질문 > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n종료합니다.")
            break

        if not q:
            continue

        # 명령어 처리
        if q.lower() in ("/exit", "exit", "quit", "/quit"):
            print("종료합니다.")
            break
        if q.lower() in ("/help", "help"):
            print_help()
            continue
        if q.lower() in ("/reset", "reset"):
            chat_engine.reset()
            last_response = None
            print("🔄 대화 컨텍스트 초기화됨\n")
            continue
        if q.lower() in ("/sources", "sources"):
            if last_response is None:
                print("  (아직 답변이 없습니다)\n")
            else:
                print("\n📎 마지막 답변의 참조 소스:")
                print_sources(last_response)
                print()
            continue

        # 실제 질의
        try:
            response = chat_engine.chat(q)
            last_response = response
            print(f"\n💬 {response.response}\n")

            # 간단한 소스 요약 (파일명만)
            if response.source_nodes:
                files = list({n.metadata.get("file_name", "?")
                             for n in response.source_nodes})
                print(f"   📎 참조: {', '.join(files[:3])}"
                      f"{' 외' if len(files) > 3 else ''}  "
                      f"(/sources 로 상세 보기)\n")
        except Exception as e:
            print(f"❌ 오류: {e}\n")


if __name__ == "__main__":
    main()
