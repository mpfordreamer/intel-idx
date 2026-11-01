from sqlalchemy import Boolean, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class EmitenProfile(Base):
    """
    Stores structured factual profile and entity intelligence for IDX listed issuers (IHSG).
    Powers the Structured Entity Dossier RAG with sub-millisecond retrieval.
    """
    __tablename__ = "emiten_profiles"
    __table_args__ = (
        Index("ix_emiten_profiles_konglomerat", "konglomerat_group"),
        Index("ix_emiten_profiles_sector", "sector"),
    )

    ticker: Mapped[str] = mapped_column(
        String(10),
        primary_key=True,
        doc="Official 4-letter Indonesia Stock Exchange ticker (e.g. BREN, BBCA)",
    )
    company_name: Mapped[str] = mapped_column(
        String(250),
        nullable=False,
        doc="Official registered corporate name on BEI",
    )
    konglomerat_group: Mapped[str | None] = mapped_column(
        String(100),
        index=True,
        nullable=True,
        doc="Controlling conglomerate or smart money group (e.g. Barito Group / Prajogo Pangestu, Salim Group, Bayan / Low Tuck Kwong, Jhonlin / Haji Isam)",
    )
    sector: Mapped[str] = mapped_column(
        String(100),
        index=True,
        nullable=False,
        doc="1 of 11 official BEI sectors (e.g. Energy, Basic Materials, Financials)",
    )
    sub_sector: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        doc="Detailed industry sub-sector",
    )
    kbli_code: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        doc="Standard Indonesian Industrial Classification (KBLI) code",
    )
    market_cap_tier: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="TIER_3_SMALL_CAP",
        doc="TIER_1_BIG_CAP (>50T), TIER_2_MID_CAP (10T-50T), or TIER_3_SMALL_CAP (<10T)",
    )
    is_syariah: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        doc="Inclusion status in OJK Sharia Securities List (DES)",
    )
    last_corporate_action: Mapped[str | None] = mapped_column(
        String(250),
        nullable=True,
        doc="Brief summary of most recent major corporate action",
    )
    business_summary: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        doc="Concise 2-3 sentence overview of business model and core revenue streams",
    )

    def __repr__(self) -> str:
        return f"<EmitenProfile(ticker={self.ticker}, company_name={self.company_name}, konglomerat={self.konglomerat_group})>"


# Alias for IHSG domain naming
IHSGProfile = EmitenProfile
