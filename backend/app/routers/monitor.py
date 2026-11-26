from fastapi import APIRouter, Header, HTTPException, Query, status, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.schemas.response_schema import APIResponse
from app.services.agent import AgentExecutionService
from app.services.scraper import ScraperCoordinatorService
from app.repositories.event_repository import EventRepository
from app.utils.logger import get_logger
from app.utils.db_session import get_db_session

logger = get_logger("routers.monitor")
settings = get_settings()
router = APIRouter(prefix="/api/v1", tags=["Monitoring & Scraping"])

scraper_coordinator = ScraperCoordinatorService()


@router.post(
    "/monitor",
    summary="Trigger manual scraper and AI pipeline cycle",
    status_code=status.HTTP_200_OK,
)
async def trigger_monitor_cycle(
    x_api_key: str | None = Header(default=None, alias="X-Api-Key"),
):
    """
    Manually trigger corporate action collection across all 6 scrapers
    and process unindexed documents through the LangGraph AI intelligence pipeline.
    """
    try:
        if settings.API_KEY_SECRET and x_api_key != settings.API_KEY_SECRET:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API Key")

        logger.info("Manual monitor cycle triggered")
        new_docs = await scraper_coordinator.collect_new_documents()

        results = []
        for doc in new_docs:
            res = await AgentExecutionService.process_document(doc)
            if res:
                results.append(res)

        logger.info(f"Monitor cycle complete. Processed {len(results)} valid documents.")

        return APIResponse(
            success=True,
            message=f"Processed {len(new_docs)} new corporate action documents",
            data={
                "new_documents_count": len(new_docs),
                "results": results,
            },
        )
    except Exception as e:
        import traceback
        logger.error(f"Error in monitor endpoint: {e}")
        logger.error(traceback.format_exc())
        return APIResponse(
            success=False,
            message=f"Internal Server Error: {e}",
            data=None
        )


@router.get(
    "/events",
    summary="Get latest analyzed corporate action events",
    status_code=status.HTTP_200_OK,
)
async def get_recent_events(
    db: AsyncSession = Depends(get_db_session)
):
    """
    Fetch the latest 50 analyzed corporate events from the database via EventRepository.
    """
    try:
        repo = EventRepository(db)
        events = await repo.get_recent_events(limit=50)
        
        results = []
        for event in events:
            source_name = EventRepository.resolve_source_name(event.source_url)
            extracted_json = event.extracted_json or {}
            rating_score = extracted_json.get("rating_score")
            rating_tier = extracted_json.get("rating_tier")
            rating_breakdown = extracted_json.get("rating_breakdown")

            results.append({
                "title": event.title,
                "publication_date": event.publication_date.isoformat() if event.publication_date else None,
                "source_name": source_name,
                "ticker": event.ticker,
                "category": event.event_type,
                "recommendation": event.recommendation_class,
                "rating_score": rating_score,
                "rating_tier": rating_tier,
                "rating_breakdown": rating_breakdown,
                "impact_analysis": event.impact_analysis,
                "wa_formatted_message": event.wa_formatted_message,
                "saved_event_id": str(event.id),
                "notified_count": 0,
            })
            
        return APIResponse(
            success=True,
            message="Fetched recent corporate events",
            data={
                "new_documents_count": 0,
                "results": results,
            },
        )
    except Exception as e:
        import traceback
        logger.error(f"Error in GET /events endpoint: {e}")
        logger.error(traceback.format_exc())
        return APIResponse(
            success=False,
            message=f"Internal Server Error: {e}",
            data=None
        )


@router.get(
    "/monitor/circuit-breakers",
    summary="Get scraper and LLM circuit breaker states",
    status_code=status.HTTP_200_OK,
)
async def get_circuit_breaker_statuses():
    """
    Returns real-time distributed circuit breaker states across all scrapers and AI inferencing clients.
    """
    from app.utils.circuit_breaker import CircuitBreaker
    from app.utils.llm_circuit_breaker import LLMCircuitBreaker
    statuses = await CircuitBreaker.get_all_statuses()
    return APIResponse(
        success=True,
        message="Circuit breaker statuses retrieved",
        data={
            "circuit_breakers": statuses,
            "llm_circuit_breaker": LLMCircuitBreaker.get_status(),
            "total_circuits": len(statuses),
        },
    )


@router.get(
    "/monitor/dlq",
    summary="Get Redis Stream queue and DLQ statistics",
    status_code=status.HTTP_200_OK,
)
async def get_dead_letter_queue_status():
    """
    Returns Redis Stream ingestion queue metrics and Dead Letter Queue (DLQ) backlog.
    """
    from app.utils.redis_stream import get_stream_stats
    stats = await get_stream_stats()
    return APIResponse(
        success=True,
        message="Queue and DLQ statistics retrieved",
        data=stats,
    )


@router.get(
    "/monitor/daily-quotas",
    summary="Get daily alert rate-limit quotas",
    status_code=status.HTTP_200_OK,
)
async def get_daily_hold_watch_quota_status():
    """
    Returns current daily HOLD_WATCH and AVOID alert quotas and usage for US and IDX markets in WITA.
    """
    from app.agents.nodes.notification_node import get_daily_quota_stats
    stats = await get_daily_quota_stats()
    return APIResponse(
        success=True,
        message="Daily alert quota statistics retrieved (WITA)",
        data=stats,
    )


@router.get(
    "/monitor/llm-health",
    summary="Check multi-tier LLM provider health and latency",
    status_code=status.HTTP_200_OK,
)
async def get_multi_tier_llm_health():
    """
    Returns real-time health and latency metrics for all 3 LLM tiers:
    Tier 1 (Gemini), Tier 2 (Groq), Tier 3 (Docker Local Qwen).
    """
    from app.services.llm_factory import LLMFactory
    health_report = await LLMFactory.test_all_tiers_health()
    return APIResponse(
        success=True,
        message="Multi-tier LLM health diagnostic completed",
        data=health_report,
    )


@router.get(
    "/monitor/system-audit",
    summary="Execute system reliability audit",
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/monitor/hermes-system-audit",
    include_in_schema=False,
    status_code=status.HTTP_200_OK,
)
async def get_system_audit(
    engine: str | None = Query(
        default=None,
        description="Audit engine: 'hermes' (comprehensive SRE report) or 'langgraph' (fast telemetry summary)"
    ),
):
    """
    Executes autonomous system reliability and architecture audit via Dual-Engine:
    - 'hermes'    : Comprehensive SRE audit report, root-cause hypotheses, and mitigation recommendations.
    - 'langgraph' : Instant operational telemetry summary (< 300ms).
    Default engine is controlled via DEFAULT_ANALYSIS_ENGINE in .env.
    """
    from app.services.engine_orchestrator import EngineOrchestrator

    orchestrator = EngineOrchestrator()
    audit_report = await orchestrator.execute_system_audit(engine=engine)
    return APIResponse(
        success=True,
        message=f"Autonomous system audit completed via {audit_report.engine}",
        data=audit_report.model_dump(),
    )

