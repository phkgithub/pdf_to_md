#!/usr/bin/env python3
"""
05_query.py — Datasheet RAG 질의

특징:
- Qwen3-Embedding으로 검색 → GLM/Ollama LLM으로 답변 생성
- 답변에 출처 문서명 + 유사도 점수 표시
- 단발 질의 (대화형은 06_chat.py)

사용 예:
  python 05_query.py "ADS1256의 SPI 최대 클럭 주파수는?"
  python 05_query.py "RTL 구현 시 필요한 타이밍 파라미터" --top-k 8
  python 05_query.py --interactive    # 대화형 (한 턴씩)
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
주어진 datasheet 발췌문(컨텍스트)만을 근거로 답변하세요.

답변 규칙:
- 컨텍스트에 없는 내용은 "datasheet에 명시되지 않음"이라고 답하기
- 신호명, 핀명, 레지스터명, 수치는 원문 표기 그대로 유지
- 단위(ns, MHz, V 등) 누락 금지
- RTL 구현 관련 질문이면 Verilog 파라미터 또는 의사코드로 정리
- 답변 마지막에 사용한 근거 청크의 핵심 문장 1~2개를 인용 형태로 표시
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
        sys.exit("❌ 인덱스가 비어있습니다. 04_build_index.py 실행 필요.")

    print(f"📚 인덱스 로드: {collection.count()} 청크")

    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_ctx = StorageContext.from_defaults(vector_store=vector_store)
    return VectorStoreIndex.from_vector_store(
        vector_store, storage_context=storage_ctx
    )


def ask(query_engine, question: str):
    """질의 1회 + 결과 출력."""
    print(f"\n{'='*60}")
    print(f"❓ {question}")
    print('='*60)

    response = query_engine.query(question)

    print(f"\n💬 답변:\n{response}\n")

    print("📎 참조 소스:")
    for i, node in enumerate(response.source_nodes, 1):
        meta = node.metadata
        fname = meta.get("file_name", "?")
        score = node.score if node.score is not None else 0.0
        # 청크 미리보기 (첫 100자)
        preview = node.text.strip().replace("\n", " ")[:100]
        print(f"  [{i}] {fname}  (유사도: {score:.3f})")
        print(f"      → {preview}...")
    print()


def main():
    ap = argparse.ArgumentParser(description="Datasheet RAG 질의")
    ap.add_argument("question", nargs="?", help="질문 (대화형 모드면 생략)")
    ap.add_argument("--top-k", type=int, default=5, help="검색할 청크 수 (기본 5)")
    ap.add_argument("--interactive", "-i", action="store_true", help="대화형 모드")
    args = ap.parse_args()

    if not args.question and not args.interactive:
        ap.print_help()
        sys.exit(1)

    print_provider_banner()
    setup_llamaindex()
    index = load_index()

    query_engine = index.as_query_engine(
        similarity_top_k=args.top_k,
        response_mode="compact",
        system_prompt=SYSTEM_PROMPT,
    )

    if args.interactive:
        print("\n💡 대화형 질의 모드 (exit/quit으로 종료)\n")
        while True:
            try:
                q = input("질문 > ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if q.lower() in ("exit", "quit", ""):
                break
            try:
                ask(query_engine, q)
            except Exception as e:
                print(f"❌ 오류: {e}\n")
    else:
        ask(query_engine, args.question)


if __name__ == "__main__":
    main()
