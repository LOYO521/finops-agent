"""应用配置：统一从环境变量 / .env 读取，字段与 .env.example 对齐。"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # 应用
    app_env: str = "dev"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"
    api_key: str = "change-me"
    cors_origins: list[str] = ["http://localhost:5173"]

    # 阿里云（只读 RAM 子账号）
    alibaba_cloud_access_key_id: str = ""
    alibaba_cloud_access_key_secret: str = ""
    alibaba_cloud_region_id: str = "cn-hangzhou"
    # 可选：限定 ECS 资源同步扫描的地域（逗号分隔，如 cn-hangzhou,cn-chengdu）；留空自动发现全部地域
    alibaba_cloud_regions: str = ""

    # LLM / Embedding（对话可选百炼或 DeepSeek 国内版；Embedding 仅百炼提供）
    llm_provider: str = "dashscope"  # dashscope（阿里云百炼）| deepseek（DeepSeek 国内版）
    dashscope_api_key: str = ""
    llm_model: str = "qwen-plus"
    deepseek_api_key: str = ""
    deepseek_base_url: str = DEEPSEEK_BASE_URL
    deepseek_model: str = "deepseek-chat"
    embedding_model: str = "text-embedding-v3"
    embedding_dim: int = 1024

    # 存储
    sqlite_path: str = "data/sqlite/finops.db"
    milvus_host: str = "127.0.0.1"
    milvus_port: int = 19530
    milvus_collection: str = "finops_knowledge"
    # 知识库目录覆盖（环境变量 KNOWLEDGE_DIR；留空则用 <项目根>/data/raw/knowledge）
    knowledge_dir_override: str = Field(
        default="",
        validation_alias=AliasChoices("KNOWLEDGE_DIR", "knowledge_dir_override"),
    )
    # 网页上传单个文档大小上限（MB）
    knowledge_upload_max_mb: int = 20

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip().startswith("["):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("llm_provider", mode="before")
    @classmethod
    def _normalize_provider(cls, value: object) -> object:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized not in {"dashscope", "deepseek"}:
                raise ValueError(
                    "LLM_PROVIDER 仅支持 dashscope（百炼）或 deepseek（DeepSeek 国内版）"
                )
            return normalized
        return value

    @property
    def chat_api_key(self) -> str:
        """当前提供商的对话 Key；deepseek 时不回退百炼 Key，避免 endpoint/key 错配。"""
        if self.llm_provider == "deepseek":
            return self.deepseek_api_key
        return self.dashscope_api_key

    @property
    def chat_base_url(self) -> str:
        if self.llm_provider == "deepseek":
            return self.deepseek_base_url or DEEPSEEK_BASE_URL
        return DASHSCOPE_BASE_URL

    @property
    def chat_model(self) -> str:
        if self.llm_provider == "deepseek":
            return self.deepseek_model
        return self.llm_model

    @property
    def sqlite_uri(self) -> str:
        path = Path(self.sqlite_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{path.as_posix()}"

    @property
    def alibaba_cloud_region_list(self) -> list[str]:
        return [item.strip() for item in self.alibaba_cloud_regions.split(",") if item.strip()]

    @property
    def knowledge_dir(self) -> Path:
        raw = self.knowledge_dir_override.strip()
        if raw:
            path = Path(raw)
            return path if path.is_absolute() else PROJECT_ROOT / path
        return PROJECT_ROOT / "data" / "raw" / "knowledge"

    @property
    def idle_rules_path(self) -> Path:
        return PROJECT_ROOT / "config" / "idle_rules.yaml"

    @property
    def tag_policy_path(self) -> Path:
        return PROJECT_ROOT / "config" / "tag_policy.yaml"

    @property
    def llm_pricing_path(self) -> Path:
        return PROJECT_ROOT / "config" / "llm_pricing.yaml"


@lru_cache
def get_settings() -> Settings:
    return Settings()
