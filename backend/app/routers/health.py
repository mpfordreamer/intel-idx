import time
from fastapi import APIRouter
from sqlalchemy import text
from app.schemas.response_schema import APIResponse, COMMON_ERROR_RESPONSES
from app.utils.db_session import async_session_factory
from app.utils.logger import get_logger

logger = get_logger("routers.health")
router = APIRouter(tags=["Health"])

START_TIME = time.time()


@router.get(
    "/health",
    summary="Check service and database health status",
    response_model=APIResponse[dict],
    responses=COMMON_ERROR_RESPONSES,
)
@router.get("/api/v1/health", include_in_schema=False)
async def health_check():
    """
    Verify API liveness, PostgreSQL connectivity, and Redis Stream queue metrics.

    **Data Source & Caching:** Live database ping and Redis Stream stats without caching.
    **Notes:** Returns `status: "degraded"` when PostgreSQL is unreachable.
    """
    db_ok = False
    try:
        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
        db_ok = True
    except Exception as e:
        logger.error("Health check DB connection failed", error=str(e))

    # Check Redis Stream queue health
    redis_data = {"status": "disconnected", "queue_length": 0, "dlq_length": 0}
    try:
        from app.utils.redis_stream import get_stream_stats
        redis_data = await get_stream_stats()
    except Exception as re_err:
        logger.debug(f"Health check Redis stream skipped: {re_err}")

    status_data = {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
        "redis_stream": redis_data,
        "uptime_seconds": round(time.time() - START_TIME, 2),
    }

    return APIResponse(
        success=db_ok,
        message="System Operational" if db_ok else "Degraded Service",
        data=status_data,
    )


@router.get(
    "/metrics",
    summary="Get application runtime uptime metrics",
    response_model=APIResponse[dict],
    responses=COMMON_ERROR_RESPONSES,
)
async def system_metrics():
    """
    Return lightweight runtime uptime telemetry for the backend API service.

    **Data Source & Caching:** In-memory process start timestamp without external I/O.
    **Notes:** Intended for lightweight uptime polling.
    """
    return APIResponse(
        success=True,
        message="Metrics fetched",
        data={
            "uptime_seconds": round(time.time() - START_TIME, 2),
            "service": "AlterAI Market ID",
        },
    )
