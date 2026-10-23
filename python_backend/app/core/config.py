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

    session_cookie_name: str = "awc_session"
    session_idle_minutes: int = 30
    session_absolute_hours: int = 168
    secure_cookies: bool = False

    csrf_secret_key: str = ""
    chroma_mode: str = "local"
    
    composio_api_key: str = ""
    tavily_api_key: str = ""

    composio_google_drive_auth_config_id: str = ""
    composio_google_sheets_auth_config_id: str = ""
    composio_gmail_auth_config_id: str = ""

    composio_callback_url: str = ""
    
    b2_key_id: str = ""
    b2_application_key: str = ""
    b2_bucket_name: str = ""
    b2_endpoint_url: str = ""
    b2_region: str = ""
    b2_file_prefix: str = ""
    
    chroma_persist_directory: str = ".chroma"
    openai_embedding_model: str = "text-embedding-3-small"

    # GitHub App: configure read-only repository permissions and expiring user tokens.
    github_app_slug: str = ""
    github_app_client_id: str = ""
    github_app_client_secret: str = ""
    github_oauth_callback_url: str = "http://localhost:8000/api/v1/github/oauth/callback"
    github_setup_callback_url: str = "http://localhost:8000/api/v1/github/setup"
    github_frontend_success_url: str = ""
    github_token_encryption_key: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

