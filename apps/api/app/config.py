from pydantic import model_validator
from pydantic_settings import BaseSettings

# Known placeholders from .env.example / deploy templates — must not be used when ENV=production
_INSECURE_SECRET_VALUES = frozenset({
    "change-me-in-production",
    "change-me-in-production-use-openssl-rand-hex-32",
    "change-me-qr-secret",
    "change-me-qr-secret-use-openssl-rand-hex-32",
    "change-this-secret-key",
    "change-this-qr-secret",
})

_MIN_PRODUCTION_SECRET_LEN = 32


def _is_production_env(env: str) -> bool:
    return env.strip().lower() in ("production", "prod")


def validate_production_secrets(
    *,
    env: str,
    secret_key: str,
    qr_secret: str,
) -> None:
    """Refuse to start in production with default or weak signing keys."""
    if not _is_production_env(env):
        return

    def check(name: str, value: str) -> None:
        trimmed = value.strip()
        if len(trimmed) < _MIN_PRODUCTION_SECRET_LEN:
            raise RuntimeError(
                f"{name} must be at least {_MIN_PRODUCTION_SECRET_LEN} characters when ENV=production. "
                "Generate one with: openssl rand -hex 32"
            )
        if trimmed in _INSECURE_SECRET_VALUES or trimmed.lower() in _INSECURE_SECRET_VALUES:
            raise RuntimeError(
                f"{name} must not use the example placeholder when ENV=production. "
                "Generate a unique value with: openssl rand -hex 32"
            )

    check("SECRET_KEY", secret_key)
    check("QR_SECRET", qr_secret)


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://attendance:attendance@localhost:5432/attendance"
    DATABASE_URL_SYNC: str = "postgresql+psycopg://attendance:attendance@localhost:5432/attendance"

    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    QR_SECRET: str = "change-me-qr-secret"
    # QR tokens have no expiry; rotation happens via the refresh endpoint
    # which bumps Unit.qr_token_version.  Same token toggles check-in/out.
    SCAN_DEBOUNCE_SECONDS: int = 3

    # Day-boundary auto-checkout (Dashboard Day-end + Generate backfill).
    # Disabled while Manual correction is the preferred way to close days.
    # Set True to re-enable later without restoring deleted code.
    AUTO_CHECKOUT_ENABLED: bool = False

    CSV_EXPORT_MAX_ROWS: int = 50_000
    CSV_EXPORT_PAGE_SIZE: int = 5_000

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:8081"

    ENV: str = "development"

    # Baked in at image build time (docker-publish.yml: tag name or
    # branch-sha). Surfaced on /api/health and the Swagger docs.
    APP_VERSION: str = "dev"

    LOGIN_RATE_LIMIT: str = "5/minute"
    # Ceiling on web sign-ins from one address, on top of the per-account LOGIN_RATE_LIMIT.
    LOGIN_SHARED_RATE_LIMIT: str = "300/minute"
    SCAN_RATE_LIMIT: str = "30/minute"

    # Storage backend for rate limiting. When unset the limiter falls back to
    # in-memory storage, which only counts correctly within a single process.
    # Set this (e.g. "redis://redis:6379/0") so limits are shared across
    # multiple API replicas behind a load balancer.
    REDIS_URL: str | None = None

    # Local image uploads (location photos, later unit photos). Docker prod
    # should mount a volume at /data/uploads and set UPLOAD_DIR accordingly.
    UPLOAD_DIR: str = "uploads"
    UPLOAD_MAX_BYTES: int = 10 * 1024 * 1024
    UPLOAD_MAX_DIMENSION: int = 1600
    UPLOAD_JPEG_QUALITY: int = 82
    ATTACHMENTS_PER_MONTH: int = 2
    MAX_DETAIL_PHOTOS: int = 10

    # Runtime brand for the web UI (public /api/branding). Same image can serve
    # a different brand per server; "aqua" is the production look.
    APP_BRAND: str = "aqua"

    # Inventory alerts / reporting
    INVENTORY_ENABLED: bool = False
    INVENTORY_ALERTS_ENABLED: bool = True
    INVENTORY_INVOICE_OVERDUE_DAYS: int = 30
    INVENTORY_ALERT_INTERVAL_HOURS: int = 24

    # CPA audit timesheets (Job Management sidebar group)
    JOB_MANAGEMENT_ENABLED: bool = False

    # QR, attendance, summaries, payroll, services, invoices, credit notes, receipts.
    # CCTH turns this off. CPA and the tuition centre leave it on.
    OFFICE_SCAN_BILLING_ENABLED: bool = True

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @model_validator(mode="after")
    def _enforce_production_secrets(self) -> "Settings":
        validate_production_secrets(
            env=self.ENV,
            secret_key=self.SECRET_KEY,
            qr_secret=self.QR_SECRET,
        )
        return self


settings = Settings()
