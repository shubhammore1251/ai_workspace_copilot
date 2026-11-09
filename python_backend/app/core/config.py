from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "AI Workspace Copilot API"
    environment: str = "development"

    database_url: str = ""

    frontend_origins: str = "http://localhost:3000"
    
    openai_api_key: str = ""
    
    open_ai_model: str = "gpt-5-nano"

    openai_vision_model: str = "gpt-4o-mini"
    openai_transcription_model: str = "gpt-4o-mini-transcribe"

    openai_model_timeout: int = 60

    # Media extraction can optionally use Hugging Face hosted inference.
    # Embeddings remain on the configured OpenAI model to avoid mixing vector spaces.
    media_provider: str = "openai"
    huggingface_api_token: str = ""
    huggingface_vision_model: str = "Salesforce/blip-image-captioning-large"
    huggingface_audio_model: str = "openai/whisper-large-v3-turbo"

    session_cookie_name: str = "awc_session"
    session_idle_minutes: int = 30
    session_absolute_hours: int = 168
    secure_cookies: bool = False

    csrf_secret_key: str = ""
    chroma_mode: str = "local"
    
    composio_api_key: str = ""
    tavily_api_key: str = ""

    # composio_gmail_auth_config_id: str = ""
    # composio_google_sheets_auth_config_id: str = ""
    # composio_google_drive_auth_config_id: str = ""
    # composio_trello_auth_config_id: str = ""
    # composio_microsoft_teams_auth_config_id: str = ""
    # composio_jira_auth_config_id: str = ""
    # composio_google_calendar_auth_config_id: str = ""
    # composio_slack_auth_config_id: str = ""
    # composio_outlook_auth_config_id: str = ""
    # composio_notion_auth_config_id: str = ""
    # composio_hubspot_auth_config_id: str = ""
    # composio_zendesk_auth_config_id: str = ""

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
    celery_task_default_queue: str = "awc-default"
    celery_task_max_retries: int = 3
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

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

