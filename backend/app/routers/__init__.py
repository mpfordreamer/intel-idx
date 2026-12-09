from app.routers.health import router as health_router
from app.routers.api_keys import router as api_keys_router
from app.routers.webhook import router as webhook_router
from app.routers.monitor import router as monitor_router
from app.routers.chat import router as chat_router
from app.routers.sectors import router as sector_router
from app.routers.idx import router as idx_router
from app.routers.us import router as us_router
from app.routers.macro import router as macro_router
from app.routers.btc import router as btc_router
from app.routers.crypto import router as crypto_router
from app.routers.xau import router as xau_router
from app.routers.waha import router as waha_router
from app.routers.broadcast import router as broadcast_router
from app.routers.news import router as news_router
from app.routers.broker import router as broker_router
from app.routers.auth import router as auth_router
from app.routers.admin import router as admin_router

__all__ = [
    "health_router",
    "api_keys_router",
    "webhook_router",
    "monitor_router",
    "chat_router",
    "sector_router",
    "idx_router",
    "us_router",
    "macro_router",
    "btc_router",
    "crypto_router",
    "xau_router",
    "waha_router",
    "broadcast_router",
    "news_router",
    "broker_router",
    "auth_router",
    "admin_router",
]

