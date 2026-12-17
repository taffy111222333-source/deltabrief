from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """集中管理后端配置，默认从 src/backend/.env 加载。"""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 数据库连接串（默认使用 E 盘 SQLite 单文件；上云可改为 PostgreSQL）
    database_url: str = "sqlite:///../../data/db/deltabrief.db"

    # 大模型 API（兼容 OpenAI SDK 协议，默认 DeepSeek）
    llm_base_url: str = "https://api.deepseek.com"
    llm_api_key: str = ""
    llm_model: str = "deepseek-flash"
    llm_timeout_seconds: float = 120.0

    # 后台管理口令
    admin_token: str = "deltabrief-dev"

    # 允许跨域访问的前端地址（逗号分隔）
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_database_url(self) -> str:
        """
        将相对路径的 sqlite:/// URL 解析为相对于 BACKEND_DIR 的绝对路径，
        避免从不同工作目录启动 uvicorn 时把数据库建错位置。
        """
        url = self.database_url.strip()
        if url in ("sqlite://", "sqlite:///:memory:"):
            return url
        if url.startswith("sqlite:///"):
            raw_path = url[len("sqlite:///") :]
            path_obj = Path(raw_path)
            if not path_obj.is_absolute():
                path_obj = (BACKEND_DIR / path_obj).resolve()
            path_obj.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{path_obj.as_posix()}"
        return url


settings = Settings()
