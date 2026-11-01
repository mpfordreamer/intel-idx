from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class BroadcastWebsiteFeedItem(BaseModel):
    """
    Structured JSON schema for website / frontend broadcast feed ingestion.
    Fully typed for TypeScript consumption on Next.js frontend / Connect Dashboard.
    """
    id: str = Field(description="Unique broadcast event UUID or hash")
    category: Literal["idx", "us", "macro", "btc", "xau"] = Field(description="Market category domain")
    title: str = Field(description="Headline alert title")
    headline_recommendation: str = Field(
        description="Clean standardized recommendation (STRONG BUY AKUMULASI, BUY, HOLD WATCH, AVOID)"
    )
    summary: str = Field(description="Concise thesis summary")
    raw_markdown: str = Field(description="Formatted content with bold/bullet markdown for display")
    key_metrics: Dict[str, Any] = Field(default_factory=dict, description="Numerical metrics dict (Price, P/E, F-Score, etc.)")
    published_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Timestamp in ISO 8601 UTC")
    author: str = Field(default="IDX-Intel AI Autonomous Agent", description="Author or system agent identity")
    platforms_delivered: List[str] = Field(default_factory=list, description="Platforms where delivered: ['whatsapp', 'telegram', 'discord', 'website']")


class PlatformBroadcastRequest(BaseModel):
    """
    Payload for platform-specific broadcast endpoints.
    """
    category: Literal["idx", "us", "macro", "btc", "xau"] = Field(
        default="idx", description="Market domain: idx, us, macro, btc, or xau"
    )
    message: Optional[str] = Field(
        default=None, description="Optional custom broadcast text. If omitted, generates live AI market intelligence"
    )
    target: Optional[str] = Field(
        default=None, description="Optional target override (e.g. phone/chatId for WA, chatId for TG, webhook URL for Discord)"
    )
    also_broadcast_to: Optional[List[Literal["whatsapp", "telegram", "discord", "website"]]] = Field(
        default=None, description="Optional list of other platforms to simultaneously broadcast to"
    )


class MultiChannelBroadcastRequest(BaseModel):
    """
    Payload for unified multi-channel broadcast endpoint.
    """
    category: Literal["idx", "us", "macro", "btc", "xau"] = Field(
        default="idx", description="Market domain: idx, us, macro, btc, or xau"
    )
    channels: List[Literal["whatsapp", "telegram", "discord", "website"]] = Field(
        default=["whatsapp", "telegram", "discord", "website"],
        description="List of target platforms for simultaneous multi-channel dispatch",
    )
    message: Optional[str] = Field(
        default=None, description="Optional custom broadcast text. If omitted, generates live AI market intelligence"
    )
    target_overrides: Optional[Dict[str, str]] = Field(
        default=None, description="Optional per-platform overrides, e.g. {'whatsapp': '6285183071646@c.us'}"
    )


class BroadcastChannelResult(BaseModel):
    delivered: bool
    target: Optional[str] = None
    detail: Optional[str] = None


class BroadcastResponse(BaseModel):
    status: Literal["success", "partial_success", "failed"]
    category: str
    headline_recommendation: Optional[str] = None
    title: Optional[str] = None
    summary: Optional[str] = Field(default=None, description="Ringkasan analisis berita")
    news_analysis: Optional[str] = Field(default=None, description="Teks analisis berita lengkap")
    key_metrics: Dict[str, Any] = Field(default_factory=dict, description="Metrik kuantitatif pasar")
    message_snippet: Optional[str] = Field(default=None, description="Snippet pesan singkat")
    platforms_dispatched: Dict[str, BroadcastChannelResult]
    feed_item: Optional[BroadcastWebsiteFeedItem] = Field(
        default=None, description="Structured website feed item if website channel was targeted"
    )
    snapshot_id: Optional[str] = Field(
        default=None, description="Database audit UUID stored in PostgreSQL market_intelligence_snapshots"
    )
    timestamp: str


class WebsiteFeedListResponse(BaseModel):
    total: int
    category: Optional[str] = None
    items: List[BroadcastWebsiteFeedItem]

