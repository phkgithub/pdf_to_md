#!/usr/bin/env python3
"""
04_build_index.py — Qwen3-Embedding-4B로 한국어 .md 인덱스 구축

특징:
- 다국어 강력 (한/중/영 혼재 OK)
- Markdown 헤딩 단위 청킹 (datasheet 섹션 보존)
- ChromaDB 영구 저장 (재실행 시 누적 가능)
- 첫 실행 시 모델 자동 다운로드 (~8GB, 5~15분)

사용 예:
  python 04_build_index.py                          # ./datasheets 전체 재인덱싱
  python 04_build_index.py --add new_chip.ko.md     # 단일 파일 추가
  python 04_build_index.py --reset                  # 인덱스 초기화 후 재구축
"""
from __future__ import annotations
import sys
import argparse
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import get_embedding_model_name, get_index_dir


# snowflake-arctic-embed 권장 instruction 형식
# - 모델 카드 권고: query에는 "query: " prefix, document는 prefix 없음
# - 다른 모델로 전환 시 _common.py의 EMBEDDING_MODEL에 따라 분기 가능하게 확장
QUERY_INSTRUCTION = "query: "
DOC_INSTRUCTION = ""


def build_settings():
    """LlamaIndex 전역 설정 — 임베딩 모델만 설정 (LLM은 질의 시점에서)."""
    from llama_index.core import Settings
    from llama_index.embeddings.huggingface import HuggingFaceEmbedding

    model_name = get_embedding_model_name()
    print(f"🧠 임베딩 모델: {model_name}")
    print("   (첫 실행 시 자동 다운로드, 모델 ~1.2GB)")

    # CPU 추론에 맞춘 설정. GPU 있으면 device="cuda" 자동 감지됨
    Settings.embed_model = HuggingFaceEmbedding(
        model_name=model_name,
        query_instruction=QUERY_INSTRUCTION,
        text_instruction=DOC_INSTRUCTION,
        embed_batch_size=8,    # 568M 모델은 16GB RAM에서 8 배치 가능
        trust_remote_code=True,
    )
    Settings.llm = None  # 인덱싱엔 LLM 불필요


def get_vector_store():
    """ChromaDB 벡터 스토어 (영구 저장)."""
    import chromadb
    from llama_index.vector_stores.chroma import ChromaVectorStore

    index_dir = get_index_dir()
    print(f"💾 인덱스 위치: {index_dir}")

    chroma_client = chromadb.PersistentClient(path=str(index_dir))
    collection = chroma_client.get_or_create_collection("datasheets")
    return ChromaVectorStore(chroma_collection=collection), chroma_client


def cmd_build(args):
    """./datasheets 전체 재인덱싱."""
    from llama_index.core import (
        VectorStoreIndex, SimpleDirectoryReader, StorageContext,
    )
    from llama_index.core.node_parser import MarkdownNodeParser

    build_settings()
    vector_store, chroma_client = get_vector_store()

    if args.reset:
        try:
            chroma_client.delete_collection("datasheets")
            print("🗑️  기존 인덱스 삭제 완료")
            vector_store, _ = get_vector_store()
        except Exception as e:
            print(f"   (초기화 스킵: {e})")

    storage_ctx = StorageContext.from_defaults(vector_store=vector_store)

    # .ko.md만 로드 (번역 완료본 기준)
    src_dir = Path("./datasheets").expanduser().resolve()
    if not src_dir.exists():
        sys.exit(f"❌ 디렉토리가 없습니다: {src_dir}")

    print(f"📂 스캔: {src_dir}")
    docs = SimpleDirectoryReader(
        input_dir=str(src_dir),
        recursive=True,
        required_exts=[".md"],
        # *.ko.md 만 받고 싶으면 file_extractor 커스텀 가능
    ).load_data()
    # .ko.md 파일만 필터링
    docs = [d for d in docs if d.metadata.get("file_name", "").endswith(".ko.md")]
    print(f"   대상 문서: {len(docs)}개")

    if not docs:
        sys.exit("❌ .ko.md 파일이 없습니다. 02_translate.py 먼저 실행하세요.")

    # Markdown 헤딩 단위 청킹
    parser = MarkdownNodeParser()
    nodes = parser.get_nodes_from_documents(docs)
    print(f"📊 청크: {len(nodes)}개")

    # 인덱스 구축 (이 단계에서 임베딩 계산 — 시간 많이 걸림)
    print(f"\n⏳ 인덱싱 시작 (CPU에서 청크당 1~5초)...")
    t_start = time.time()
    index = VectorStoreIndex(nodes, storage_context=storage_ctx, show_progress=True)
    elapsed = time.time() - t_start

    print(f"\n✅ 인덱스 구축 완료")
    print(f"   문서: {len(docs)}개, 청크: {len(nodes)}개, 소요: {elapsed:.0f}s")
    print(f"   다음 단계: python 05_query.py \"질문...\"")


def cmd_add(args):
    """단일 파일을 기존 인덱스에 추가."""
    from llama_index.core import (
        VectorStoreIndex, SimpleDirectoryReader, StorageContext,
    )
    from llama_index.core.node_parser import MarkdownNodeParser

    src = Path(args.add).expanduser().resolve()
    if not src.exists():
        sys.exit(f"❌ 파일이 없습니다: {src}")

    build_settings()
    vector_store, _ = get_vector_store()
    storage_ctx = StorageContext.from_defaults(vector_store=vector_store)

    docs = SimpleDirectoryReader(input_files=[str(src)]).load_data()
    parser = MarkdownNodeParser()
    nodes = parser.get_nodes_from_documents(docs)

    # 기존 인덱스에 추가
    index = VectorStoreIndex.from_vector_store(
        vector_store, storage_context=storage_ctx
    )
    index.insert_nodes(nodes)
    print(f"✅ 추가 완료: {src.name} ({len(nodes)} 청크)")


def main():
    ap = argparse.ArgumentParser(description="ChromaDB 인덱스 구축")
    ap.add_argument("--add", help="단일 파일 추가 모드")
    ap.add_argument("--reset", action="store_true", help="기존 인덱스 삭제 후 재구축")
    args = ap.parse_args()

    if args.add:
        cmd_add(args)
    else:
        cmd_build(args)


if __name__ == "__main__":
    main()
