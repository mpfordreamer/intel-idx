import os
from functools import lru_cache
from pathlib import Path
from pydantic import Field, field_validator

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
except ImportError:
    # Graceful fallback when pydantic-settings is not yet installed in runtime
    from dotenv import load_dotenv
    _env_root = Path(__file__).resolve().parent.parent.parent / ".env"
    _env_backend = Path(__file__).resolve().parent.parent / ".env"
    if _env_root.exists():
        load_dotenv(_env_root)
    if _env_backend.exists():
        load_dotenv(_env_backend)

    from pydantic import BaseModel
    class BaseSettings(BaseModel):
        def __init__(self, **kwargs):
            # Populate field defaults from environment variables if not passed
            for field_name, field_info in self.model_fields.items():
                if field_name not in kwargs:
                    env_val = os.getenv(field_name)
                    if env_val is not None:
                        # Simple type casting for bool and int
                        ann = getattr(field_info, "annotation", None)
                        if ann is bool:
                            kwargs[field_name] = env_val.lower() in ("true", "1", "yes")
                        elif ann is int:
                            try:
                                kwargs[field_name] = int(env_val)
                            except ValueError:
                                kwargs[field_name] = env_val
                        else:
                            kwargs[field_name] = env_val
            super().__init__(**kwargs)

    SettingsConfigDict = None


class Settings(BaseSettings):
    """
    Centralized Application Configuration loaded from environment variables or .env file.
    Uses Pydantic v2 BaseSettings for type-safe validation.
    """
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), env_file_encoding="utf-8", extra="ignore") if SettingsConfigDict else None

    # Application Meta
    ENVIRONMENT: str = Field(default="development", description="Run environment (development/staging/production)")
    APP_NAME: str = Field(default="AlterAI Market ID", description="Application service name")
    DEBUG: bool = Field(default=True, description="Enable debug logging and tracebacks")

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug(cls, v):
        if isinstance(v, str):
            if v.lower() in ("release", "false", "0", "no", "prod", "production"):
                return False
            if v.lower() in ("debug", "true", "1", "yes", "dev", "development"):
                return True
        return bool(v)
    PORT: int = Field(default=8002, description="HTTP API listening port")
    API_KEY_SECRET: str | None = Field(default=None, description="API Key for manual triggers")
    REQUIRE_PUBLIC_API_KEY: bool = Field(
        default=False,
        description="Require Bearer/X-Api-Key authentication for external public API requests",
    )
    CORS_ORIGINS: str = Field(
        default="*",
        description="Allowed CORS origins comma-separated, e.g. 'http://localhost:3000,http://localhost:5173' or '*' in dev",
    )

    # Database & Cache Persistence
    DATABASE_URL: str = Field(
        description="Async SQLAlchemy database connection string",
    )
    REDIS_URL: str = Field(
        description="Redis connection URL for caching and rate limiting",
    )

    # AI Router Mode Switcher ("default"/9router global; "bifrost" for IHSG Macro & Gold; "hermes" for Tanya AI Terminal)
    AI_ROUTER_MODE: str = Field(
        default="default",
        description="Global AI router default ('default', 'bifrost', 'hermes', or '9router')",
    )
    XAU_AI_ROUTER_MODE: str = Field(
        default="bifrost",
        description="AI router mode for /gold-analysis (XAU): 'default', 'bifrost', 'hermes', or '9router'",
    )
    IHSG_AI_ROUTER_MODE: str = Field(
        default="bifrost",
        description="AI router mode for /ihsg (IDX macro): 'default', 'bifrost', 'hermes', or '9router'",
    )
    STOCKS_AI_ROUTER_MODE: str = Field(
        default="9router",
        description="AI router mode for single-stock ticker forensics (/idx/stocks & /us/stocks)",
    )
    BROADCAST_AI_ROUTER_MODE: str = Field(
        default="9router",
        description="AI router mode for all broadcast and worker pipeline jobs",
    )
    HERMES_DEEP_ROUTER_MODE: str = Field(
        default="hermes",
        description="AI router mode for Hermes Agent Terminal / deep chat",
    )

    # Remote Hermes Agent Configuration
    HERMES_BASE_URL: str | None = Field(default=None, description="Hermes OpenAI-compatible base URL (/v1)")
    HERMES_API_URL: str | None = Field(default=None, description="Hermes base API URL (without /v1)")
    HERMES_CHAT_ENDPOINT: str | None = Field(default=None, description="Hermes chat completions endpoint")
    HERMES_GATEWAY_URL: str | None = Field(default=None, description="Hermes Gateway base URL")
    HERMES_API_KEY: str | None = Field(default=None, description="API Key for Hermes authentication")
    HERMES_MODEL: str = Field(default="hermes", description="Target Hermes Model name")
    HERMES_API_SERVER_KEY: str | None = Field(default=None, description="API server key for Hermes Gateway")
    HERMES_TEAM_ENABLED: bool = Field(
        default=False,
        description="Let scheduled Macro Advisor and Gold Analysis jobs use parallel Hermes sub-agents",
    )

    # BIFROST GATEWAY (IHSG Macro & Gold XAU Primary Router)
    BIFROST_BASE_URL: str | None = Field(default=None, description="Bifrost OpenAI-compatible gateway URL")
    BIFROST_API_KEY: str | None = Field(default=None, description="Bifrost Virtual API Key")
    LLM_MODEL_NAME: str = Field(default="default", description="Target model identifier for Bifrost gateway")

    # 9ROUTER / OpenAI-compatible Free Combo Gateway (Broadcast, Landing Chat, Stock Tickers, Failover)
    OPENAI_BASE_URL: str | None = Field(default=None, description="OpenAI-compatible base URL (9Router)")
    OPENAI_API_KEY: str | None = Field(default=None, description="OpenAI-compatible API key (9Router)")
    OPENAI_MODEL: str | None = Field(default=None, description="OpenAI-compatible model identifier (e.g. free-model-combo)")
    NINE_ROUTER_BASE_URL: str | None = Field(default=None, description="9Router OpenAI-compatible gateway URL")
    NINE_ROUTER_API_KEY: str | None = Field(default=None, description="9Router API Key")
    NINE_ROUTER_MODEL: str = Field(default="free-model-combo", description="Target model identifier for 9Router gateway")

    # Other LLM Providers (Commented out - routed through Bifrost Gateway)
    # LLM_PROVIDER: str = Field(default="tiered", description="LLM Provider Strategy (tiered/gemini/groq/orcarouter/local)")
    # LLM_MODEL: str = Field(default="qwen2.5:7b", description="Default fallback LLM Model string")
    # LLM_MODEL_URL: str = Field(default="http://11.20.2.201:11434/v1", description="Default OpenAI compatible base URL")
    # ORCAROUTER_API_KEY: str = Field(default="ollama", description="Default API Key")
    # OLLAMA_BASE_URL: str = Field(default="http://11.20.2.201:11434", description="Ollama API base URL")
    #
    # GEMINI_API_KEY: str | None = Field(default=None, description="Google AI Studio API Key")
    # GEMINI_MODEL: str = Field(default="gemini-3.8-flash", description="Google Gemini 3.8 Flash model identifier")
    # GEMINI_BASE_URL: str = Field(default="https://generativelanguage.googleapis.com/v1beta/openai/", description="Google AI Studio OpenAI-compatible endpoint")
    #
    # GROQ_API_KEY: str | None = Field(default=None, description="Groq Cloud API Key")
    # GROQ_MODEL: str = Field(default="openai/gpt-oss-120b", description="Groq model identifier")
    # GROQ_BASE_URL: str = Field(default="https://api.groq.com/openai/v1", description="Groq API endpoint")
    #
    # LOCAL_QWEN_MODEL: str = Field(default="qwen2.5:7b", description="Local Docker Qwen model identifier")
    # LOCAL_QWEN_URL: str = Field(default="http://11.20.2.201:11434/v1", description="Local Qwen API base URL")
    # LOCAL_QWEN_API_KEY: str = Field(default="ollama", description="Local Qwen API key")
    #
    # HERMES_BASE_URL: str = Field(default="http://127.0.0.1:8642/v1", description="Hermes OpenAI-compatible base URL")
    # HERMES_CHAT_ENDPOINT: str = Field(default="http://127.0.0.1:8642/v1/chat/completions", description="Hermes chat completions endpoint")
    # HERMES_MODEL: str = Field(default="hermes", description="Target Hermes Model name")
    # HERMES_GATEWAY_URL: str = Field(default="http://localhost:8642", description="Nous Research Hermes Agent Gateway URL")
    @property
    def NINE_ROUTER_EFFECTIVE_URL(self) -> str:
        raw = (self.NINE_ROUTER_BASE_URL or "").strip().rstrip("/")
        if raw:
            return raw
        openai_url = (self.OPENAI_BASE_URL or "").strip().rstrip("/")
        bifrost_url = (self.BIFROST_BASE_URL or "").strip().rstrip("/")
        if openai_url and openai_url != bifrost_url:
            return openai_url
        return ""

    @property
    def NINE_ROUTER_EFFECTIVE_KEY(self) -> str:
        return (self.NINE_ROUTER_API_KEY or self.OPENAI_API_KEY or "").strip()

    @property
    def NINE_ROUTER_EFFECTIVE_MODEL(self) -> str:
        return (self.OPENAI_MODEL or self.NINE_ROUTER_MODEL or "free-model-combo").strip()

    @property
    def LLM_PROVIDER(self) -> str:
        return "9router" if self.NINE_ROUTER_EFFECTIVE_URL else "bifrost"

    @property
    def LLM_MODEL(self) -> str:
        if self.NINE_ROUTER_EFFECTIVE_URL:
            return self.NINE_ROUTER_EFFECTIVE_MODEL
        return self.LLM_MODEL_NAME

    @property
    def LLM_MODEL_URL(self) -> str:
        if self.NINE_ROUTER_EFFECTIVE_URL:
            return self.NINE_ROUTER_EFFECTIVE_URL
        return (self.BIFROST_BASE_URL or self.OPENAI_BASE_URL or "").strip().rstrip("/")

    @property
    def ORCAROUTER_API_KEY(self) -> str:
        if self.NINE_ROUTER_EFFECTIVE_URL:
            return self.NINE_ROUTER_EFFECTIVE_KEY
        return (self.BIFROST_API_KEY or self.OPENAI_API_KEY or "").strip()

    # Qdrant Vector Database Configuration
    QDRANT_URL: str = Field(default="http://qdrant:6333", description="Qdrant Vector Database REST URL")

    # Finnhub Financial API Configuration
    FINNHUB_API_KEY: str | None = Field(default=None, description="Finnhub Financial API Key for US market data")

    # Optional Broker Summary Providers & RL Calibration Control (Never commit real tokens)
    STOCKBIT_BEARER_TOKEN: str | None = Field(default=None, description="Optional user-supplied Stockbit Terminal Bearer JWT")
    GOAPI_KEY: str | None = Field(default=None, description="Optional GoAPI IDX broker summary API key")
    PTB_API_KEY: str | None = Field(default=None, description="Optional PTB SDK IDX broker summary API key")
    RL_CALIBRATION_ENABLED: bool = Field(default=True, description="Enable Bounded Discounted Hedge RL calibration")

    # Web Account Authentication, RBAC & Seed Configuration (Populate secrets only via gitignored .env / .dockerenv)
    AUTH_JWT_SECRET: str | None = Field(default=None, description="HMAC-SHA256 signing secret for web auth access tokens")
    AUTH_TOKEN_TTL_SECONDS: int = Field(default=604800, description="JWT access token lifetime in seconds (default 7 days)")
    AUTH_COOKIE_NAME: str = Field(default="ternak_access_token", description="HttpOnly cookie name for web auth sessions")
    AUTH_SEED_ACCOUNTS_JSON: str | None = Field(default=None, description="Optional JSON array of bootstrap accounts loaded from gitignored env")
    TURNSTILE_SITE_KEY: str | None = Field(default=None, description="Optional Cloudflare Turnstile sitekey")
    TURNSTILE_SECRET_KEY: str | None = Field(default=None, description="Optional Cloudflare Turnstile secret key")
    TURNSTILE_ALLOWED_HOSTS: str | None = Field(
        default=None,
        description="Optional comma-separated hostnames authorized in Cloudflare Turnstile; hosts outside this list skip Turnstile when set",
    )
    APP_PUBLIC_URL: str = Field(
        default="http://localhost:3001",
        description="Primary public frontend URL used for activation and password reset links",
    )
    APP_PUBLIC_URLS: str = Field(
        default="https://alteraimarket.com,https://www.alteraimarket.com,https://aimarket.id,https://www.aimarket.id,http://localhost:3001,http://127.0.0.1:3001,http://localhost:8045,http://127.0.0.1:8045,http://43.156.248.9:8045",
        description="Comma-separated trusted frontend origins allowed when composing email links",
    )
    EMAIL_VERIFICATION_REQUIRED: bool = Field(
        default=False,
        description="Require email activation for newly registered accounts when SMTP is configured",
    )
    EMAIL_VERIFICATION_TTL_SECONDS: int = Field(
        default=86400,
        description="Activation token lifetime in seconds (default 24 hours)",
    )
    PASSWORD_RESET_TTL_SECONDS: int = Field(
        default=1800,
        description="Password reset token lifetime in seconds (default 30 minutes)",
    )
    SMTP_HOST: str | None = Field(default=None, description="SMTP server hostname (e.g. smtp.gmail.com)")
    SMTP_PORT: int = Field(default=587, description="SMTP port (587 for STARTTLS, 465 for SSL)")
    SMTP_USE_TLS: bool = Field(default=True, description="Enable STARTTLS encryption for SMTP")
    SMTP_USER: str | None = Field(default=None, description="SMTP login username / Gmail address")
    SMTP_PASSWORD: str | None = Field(default=None, description="SMTP password / Gmail App Password")
    SMTP_FROM_EMAIL: str | None = Field(default=None, description="Sender email address for outgoing auth emails")
    SMTP_FROM_NAME: str = Field(default="AlterAI Market ID", description="Display name for outgoing auth emails")
    GMAIL_WEBHOOK_URL: str | None = Field(
        default=None,
        description="Optional Google Apps Script HTTPS Web App URL to send Gmail over port 443",
    )
    GMAIL_WEBHOOK_SECRET: str | None = Field(
        default=None,
        description="Shared secret verified by the Google Apps Script Gmail webhook",
    )
    BREVO_API_KEY: str | None = Field(
        default=None,
        description="Optional Brevo REST API key to send transactional email over HTTPS port 443",
    )
    AUTH_RATE_LIMIT_ENABLED: bool = Field(
        default=True,
        description="Enable per-IP Redis rate limits on authentication endpoints",
    )

    # [CONFIG] DEFAULT AI ANALYSIS ENGINE SELECTION
    # Options:
    #   - "hermes"    : Active AI router (Bifrost) for deep cognitive forensics & dossiers
    #   - "langgraph" : LangGraph / LLMFactory for fast quantitative & deterministic logic
    DEFAULT_ANALYSIS_ENGINE: str = Field(
        default="hermes",
        description="Default engine for market intelligence and forensics ('hermes' or 'langgraph')"
    )

    # WAHA (WhatsApp HTTP API) Configuration
    WAHA_BASE_URL: str = Field(
        default="http://waha:3000" if os.path.exists("/.dockerenv") else "http://localhost:3002",
        description="WAHA container base URL",
    )
    WAHA_API_KEY: str = Field(description="X-Api-Key authentication header")
    WAHA_SESSION_ID: str = Field(default="default", description="WAHA WhatsApp session ID")
    WAHA_WEBHOOK_SECRET: str = Field(description="Webhook authentication secret")
    DEFAULT_WHATSAPP_PHONE: str = Field(default="6285128071646", description="Default WhatsApp phone number for direct alerts")
    BROADCAST_CHAT_ID: str = Field(default="120363412465787334@g.us", description="Target WhatsApp Group ID for alerts")
    BROADCAST_CHAT_ID_SP500: str | None = Field(default="120363433329604841@g.us", description="Target WhatsApp Group ID for S&P 500 & Global alerts")
    BROADCAST_CHAT_ID_ANNOUNCEMENTS: str | None = Field(default="120363404584826450@g.us", description="Target WhatsApp Group ID for Global Macro & Announcements")
    BROADCAST_CHAT_ID_CRYPTO: str | None = Field(default=None, description="Dedicated Target WhatsApp Group ID for Crypto & WhaleAlpha alerts")
    BROADCAST_CHAT_ID_XAU: str | None = Field(default=None, description="Dedicated Target WhatsApp Group ID for Gold / Bullion alerts")
    BROADCAST_CHAT_ID_COMMODITY: str | None = Field(default=None, description="Dedicated Target WhatsApp Group ID for Global Commodity alerts (separate from Ternak News)")
    BROADCAST_CHAT_ID_MINDSET: str | None = Field(default="120363430810440986@g.us", description="Target WhatsApp Group ID for General Group Ternak Saham Community Mindset & Weekly Macro Summary")
    BROADCAST_CHANNELS_CONFIG: str | None = Field(default=None, description="JSON string mapping categories to multi-target platforms (WhatsApp, Telegram, Discord)")
    ALWAYS_NOTIFY_WA: bool = Field(default=False, description="Send all events to WA regardless of category for testing")

    @field_validator(
        "BROADCAST_CHAT_ID",
        "BROADCAST_CHAT_ID_SP500",
        "BROADCAST_CHAT_ID_ANNOUNCEMENTS",
        "BROADCAST_CHAT_ID_CRYPTO",
        "BROADCAST_CHAT_ID_XAU",
        "BROADCAST_CHAT_ID_COMMODITY",
        "BROADCAST_CHAT_ID_MINDSET",
        mode="before",
    )
    @classmethod
    def clean_chat_id(cls, v):
        if isinstance(v, str):
            v = v.split("#")[0].strip()
            if not v:
                return v
            if "@" not in v and v.startswith("120363"):
                return f"{v}@g.us"
            if v.startswith("120363") and v.endswith("@c.us"):
                return f"{v[:-5]}@g.us"
        return v

    # Telegram Bot API Configuration
    TELEGRAM_BOT_TOKEN: str | None = Field(default=None, description="Telegram Bot Token from @BotFather")
    TELEGRAM_CHAT_ID_IDX: str | None = Field(default=None, description="Target Telegram Chat/Channel ID for IDX Alerts")
    TELEGRAM_CHAT_ID_US: str | None = Field(default=None, description="Target Telegram Chat/Channel ID for Wall Street Alerts")
    TELEGRAM_CHAT_ID_MACRO: str | None = Field(default=None, description="Target Telegram Chat/Channel ID for Macro Alerts")
    TELEGRAM_CHAT_ID_CRYPTO: str | None = Field(default=None, description="Target Telegram Chat/Channel ID for Bitcoin Alerts")
    TELEGRAM_CHAT_ID_GOLD: str | None = Field(default=None, description="Target Telegram Chat/Channel ID for Gold Alerts")

    # Discord Webhook Configuration
    DISCORD_WEBHOOK_URL_IDX: str | None = Field(default=None, description="Discord Webhook URL for IDX Alerts")
    DISCORD_WEBHOOK_URL_US: str | None = Field(default=None, description="Discord Webhook URL for Wall Street Alerts")
    DISCORD_WEBHOOK_URL_MACRO: str | None = Field(default=None, description="Discord Webhook URL for Macro Alerts")
    DISCORD_WEBHOOK_URL_CRYPTO: str | None = Field(default=None, description="Discord Webhook URL for Crypto Alerts")
    DISCORD_WEBHOOK_URL_GOLD: str | None = Field(default=None, description="Discord Webhook URL for Gold Alerts")

    # Ternak Saham News Daily Broadcast Schedule (Default: 07:00 WIB / 00:00 UTC)
    TERNAK_NEWS_DAILY_ENABLED: bool = Field(default=True, description="Enable automatic daily broadcast for Ternak Saham News")
    TERNAK_NEWS_CRON_HOUR_WIB: int = Field(default=7, description="Daily broadcast hour in WIB (0-23, default 7 for 07:00 WIB)")
    TERNAK_NEWS_CRON_MINUTE_WIB: int = Field(default=0, description="Daily broadcast minute in WIB (0-59, default 0)")
    TERNAK_NEWS_DAILY_CATCHUP_ENABLED: bool = Field(default=True, description="Enable startup catch-up if local Docker was offline at 07:00 WIB")
    TERNAK_NEWS_STARTUP_DELAY_SECONDS: int = Field(default=15, description="Delay in seconds after boot before checking catch-up to ensure WAHA socket is ready")

    # Scheduler & Throttling
    ENABLE_BACKGROUND_WORKER: bool = Field(
        default=True,
        description="Run APScheduler cron jobs, Redis stream consumers, and Playwright scrapers inside this process",
    )
    SCRAPE_INTERVAL_MINUTES: int = Field(default=5, description="Interval for RSS and announcement scraping")
    RATE_LIMIT_COMMANDS_PER_MINUTE: int = Field(
        default=10, description="Max interactive WA commands per minute per phone number"
    )
    REDIS_CACHE_TTL_SECONDS: int = Field(
        default=600, description="TTL in seconds for summary and ticker cache (10 minutes)"
    )

    @property
    def WAHA_API_URL(self) -> str:
        return self.WAHA_BASE_URL

    @property
    def WAHA_SESSION(self) -> str:
        return self.WAHA_SESSION_ID


@lru_cache
def get_settings() -> Settings:
    """
    Singleton pattern for Settings instance using lru_cache.
    """
    return Settings()
