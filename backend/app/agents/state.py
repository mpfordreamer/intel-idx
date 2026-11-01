from typing import Any, TypedDict
from app.schemas.event_schema import ScrapedRawDocument


class AgentState(TypedDict, total=False):
    """
    LangGraph StateGraph payload passed across the intelligence pipeline.
    """
    # Input scraped document
    document: ScrapedRawDocument

    # SHA-256 deduplication check
    event_hash: str
    is_duplicate: bool

    # Structured Entity Dossier RAG
    emiten_dossier: str | None

    # Classifier output
    category: str  # BACKDOOR_LISTING, SMART_MONEY_MOVE, or IRRELEVANT
    event_nature: str | None  # REAL_CORPORATE_ACTION, INJECT_ASSET, OWNER_MOVE, BUYBACK, TURNAROUND_STORY, BUY_BIG_FUND, SELL_THE_NEWS, ROUTINE_NOISE
    confidence_score: float
    reasoning: str

    # Quantitative Extractor output
    extracted_data: dict[str, Any] | None

    # Impact analysis output
    impact_analysis: str | None

    # Recommendation class output
    recommendation_class: str | None
    multi_horizon: dict[str, str] | None
    invalidation_triggers: list[str] | None
    action_plan: str | None
    dynamic_narrative: str | None
    rating_score: int | None
    rating_tier: str | None
    rating_breakdown: dict[str, int] | None

    # Formatted WA message
    wa_formatted_message: str | None

    # Database event ID after saving
    saved_event_id: int | None

    # Notification status
    notified_subscribers_count: int
    error_message: str | None
