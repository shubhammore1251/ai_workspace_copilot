from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "AI Workspace Copilot API"
    environment: str = "development"

    database_url: str = ""

    frontend_origins: str = "http://localhost:3000"
    
    openai_api_key: str = ""
    
    open_ai_model: str = "gpt-5-nano"

    openai_vision_model: str = "gpt-4o-mini"

    openai_model_timeout: int = 60

    # Media extraction can optionally use Hugging Face hosted inference.
    # Embeddings remain on the configured OpenAI model to avoid mixing vector spaces.
    media_provider: str = "openai"
    huggingface_api_token: str = ""
    huggingface_vision_model: str = "Salesforce/blip-image-captioning-large"

    nemo_guardrails_enabled: bool = True
    answer_cache_enabled: bool = True
    answer_cache_ttl_seconds: int = 900
    answer_cache_similarity: float = 0.96
    spam_model_enabled: bool = True
    session_cookie_name: str = "awc_session"
    session_idle_minutes: int = 30
    session_absolute_hours: int = 168
    secure_cookies: bool = False
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    csrf_secret_key: str = ""
    # chroma_mode: str = "local"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_vector_size: int = 1536

    composio_api_key: str = ""
    tavily_api_key: str = ""

    composio_gmail_auth_config_id: str = ""
    composio_slack_auth_config_id: str = ""
    composio_hubspot_auth_config_id: str = ""
    composio_trello_auth_config_id: str = ""
    composio_zendesk_auth_config_id: str = ""

    composio_callback_url: str = ""
    
    b2_key_id: str = ""
    b2_application_key: str = ""
    b2_bucket_name: str = ""
    b2_endpoint_url: str = ""
    b2_region: str = ""
    b2_file_prefix: str = ""
    
    chroma_persist_directory: str = ".chroma"
    openai_embedding_model: str = "text-embedding-3-small"

    redis_url: str = "redis://redis:6379/0"
    support_email_poll_interval_seconds: int = 300  # 5 minutes
    support_insights_refresh_interval_seconds: int = 3600  # 1 hour


    # SMTP email delivery for account verification and password recovery.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "AI Workspace Copilot"
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    email_otp_expiry_minutes: int = 10
    email_otp_max_attempts: int = 5

    # Comma-separated bootstrap list. Matching accounts are promoted to admin at login.
    admin_emails: str = ""
    admin_bootstrap_secret: str = ""
    admin_mfa_encryption_key: str = ""
    admin_mfa_session_minutes: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()