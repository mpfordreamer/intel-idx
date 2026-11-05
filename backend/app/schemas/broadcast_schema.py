from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Union
from pydantic import BaseModel, Field


class BroadcastWebsiteFeedItem(BaseModel):
    """
    Structured JSON schema for website / frontend broadcast feed ingestion.
    Fully typed for TypeScript consumption on Next.js frontend / Connect Dashboard.
    """
    id: str = Field(description="Unique broadcast event UUID or hash")
    category: str = Field(description="Market category domain (idx, us, macro, btc, xau, commodity, etc.)")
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
    category: str = Field(
        default="idx", description="Market domain: idx, us, macro, btc, xau, commodity, crypto_screener, crypto_signal, or custom"
    )
    message: Optional[str] = Field(
        default=None, description="Optional custom broadcast text. If omitted, generates live AI market intelligence"
    )
    target: Optional[Union[str, List[str]]] = Field(
        default=None, description="Optional target override (e.g. phone/chatId for WA, chatId for TG, webhook URL for Discord), supports single or array"
    )
    also_broadcast_to: Optional[List[Literal["whatsapp", "telegram", "discord", "website"]]] = Field(
        default=None, description="Optional list of other platforms to simultaneously broadcast to"
    )


class MultiChannelBroadcastRequest(BaseModel):
    """
    Payload for unified multi-channel broadcast endpoint.
    """
    category: str = Field(
        default="idx", description="Market domain: idx, us, macro, btc, xau, commodity, crypto_screener, crypto_signal, or custom"
    )
    channels: List[Literal["whatsapp", "telegram", "discord", "website"]] = Field(
        default=["whatsapp", "telegram", "discord", "website"],
        description="List of target platforms for simultaneous multi-channel dispatch",
    )
    message: Optional[str] = Field(
        default=None, description="Optional custom broadcast text. If omitted, generates live AI market intelligence"
    )
    target_overrides: Optional[Dict[str, Union[str, List[str]]]] = Field(
        default=None, description="Optional per-platform overrides, e.g. {'whatsapp': ['120363...1@g.us', '120363...2@g.us']}"
    )


class BroadcastChannelResult(BaseModel):
    delivered: bool
    target: Optional[str] = None
    targets_delivered: List[str] = Field(default_factory=list, description="List of successful destination targets")
    targets_failed: List[str] = Field(default_factory=list, description="List of failed destination targets")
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


class UpdateBroadcastConfigRequest(BaseModel):
    channels_config: Dict[str, Dict[str, Any]] = Field(
        description="Category to platform destination mapping, e.g. {'xau': {'whatsapp': ['120363...']}}"
    )


class BroadcastConfigResponse(BaseModel):
    status: str = "success"
    waha_session: str
    waha_status: Dict[str, Any]
    discovered_chats: List[Dict[str, Any]]
    channels_config: Dict[str, Dict[str, Any]]


