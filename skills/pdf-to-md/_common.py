"""
공통 헬퍼 모듈
- LLM_PROVIDER 환경변수로 GLM/Ollama 동적 전환
- Anthropic SDK 기반 (Coding Plan 호환)
- 모든 스크립트가 import 해서 사용
"""
from __future__ import annotations
import os
import sys
from pathlib import Path
from typing import Tuple
from dotenv import load_dotenv

# 프로젝트 루트 / config / .env 자동 로드
ROOT = Path(__file__).resolve().parents[0]
ENV_FILE = ROOT / "config" / ".env"
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)
else:
    print(f"⚠️  {ENV_FILE} 없음. config/.env.example 복사 후 키 입력하세요.",
          file=sys.stderr)


def get_llm_config() -> Tuple[str, str, str, str]:
    """
    현재 LLM_PROVIDER 설정에 맞는 (api_key, base_url, text_model, vision_model) 반환.
    """
    provider = os.getenv("LLM_PROVIDER", "glm").lower()

    if provider == "glm":
        api_key = os.getenv("ZAI_API_KEY", "")
        if not api_key or api_key == "your_zai_api_key_here":
            raise RuntimeError(
                "ZAI_API_KEY가 설정되지 않았습니다. "
                "config/.env 파일에 실제 키를 입력하세요.\n"
                "발급: https://z.ai/manage-apikey/apikey-list"
            )
        return (
            api_key,
            os.getenv("ZAI_BASE_URL", "https://open.bigmodel.cn/api/anthropic"),
            os.getenv("GLM_TEXT_MODEL", "glm-5.1"),
            os.getenv("GLM_VISION_MODEL", "glm-5v-turbo"),
        )

    elif provider == "ollama":
        return (
            "ollama-local",
            os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
            os.getenv("OLLAMA_TEXT_MODEL", "qwen2.5:7b"),
            os.getenv("OLLAMA_VISION_MODEL", "qwen2.5vl:7b"),
        )

    else:
        raise ValueError(f"알 수 없는 LLM_PROVIDER: {provider} (glm 또는 ollama)")


def get_anthropic_client():
    """Anthropic SDK 클라이언트 (GLM Anthropic 호환 엔드포인트)."""
    from anthropic import Anthropic
    api_key, base_url, _, _ = get_llm_config()
    return Anthropic(api_key=api_key, base_url=base_url)


def get_openai_client():
    """OpenAI SDK 클라이언트 (markitdown 호환용, Ollama 모드에서 사용)."""
    from openai import OpenAI
    api_key, base_url, _, _ = get_llm_config()
    return OpenAI(api_key=api_key, base_url=base_url)


def print_provider_banner():
    """현재 사용 중인 LLM 제공자 표시 (보안 확인용)."""
    provider = os.getenv("LLM_PROVIDER", "glm").lower()
    _, base_url, text_model, vision_model = get_llm_config()
    print(f"🔌 LLM Provider: {provider.upper()}")
    print(f"   Base URL    : {base_url}")
    print(f"   Text Model  : {text_model}")
    print(f"   Vision Model: {vision_model}")
    if provider == "glm":
        print("   ⚠️  텍스트/이미지가 Z.ai 서버로 전송됩니다.")
    else:
        print("   🔒 모든 처리가 로컬에서 수행됩니다.")
    print()


def get_embedding_model_name() -> str:
    """임베딩 모델명 반환."""
    return os.getenv("EMBEDDING_MODEL", "Qwen/Qwen3-Embedding-4B")


def get_index_dir() -> Path:
    """ChromaDB 저장 경로."""
    p = Path(os.getenv("INDEX_DIR", "./datasheets/.chromadb")).expanduser()
    p.mkdir(parents=True, exist_ok=True)
    return p
