"""
Application configuration — loads all environment variables with validation.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    # ── LLM ──
    openai_api_key: str = Field(default="", description="OpenAI / LLM gateway API key")
    openai_base_url: str = Field(default="https://api.openai.com/v1", description="Base URL (swap for Gemini / OpenRouter)")
    openai_model: str = Field(default="gpt-4o", description="Model name")

    # ── Retell ──
    retell_api_key: str = Field(default="", description="Retell API key")

    # ── Supabase ──
    supabase_url: str = Field(default="", description="Supabase project URL")
    supabase_key: str = Field(default="", description="Supabase service-role key")

    # ── Google Calendar ──
    google_calendar_id: str = Field(default="primary", description="Google Calendar ID")
    google_credentials_path: str = Field(default="credentials.json", description="Path to Google OAuth credentials")

    # ── Calendly ──
    calendly_api_key: str = Field(default="", description="Calendly personal access token")
    calendly_event_type_url: str = Field(default="", description="Calendly event type scheduling URL")

    # ── Slack ──
    slack_webhook_url: str = Field(default="", description="Slack incoming webhook URL")

    # ── Server ──
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)
    public_url: str = Field(default="", description="Public ngrok URL")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "case_sensitive": False, "extra": "ignore"}


settings = Settings()
