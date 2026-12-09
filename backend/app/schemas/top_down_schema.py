"""
Top-Down & Indonesian Macro Analysis Pydantic Schemas.

Represents the 3-tier institutional fundamental investment framework:
Tier 1: Macroeconomic Condition (7 Core Indonesian Macro Variables: PDB, Inflasi, Tingkat Bunga,
        Kurs Rupiah, Anggaran Defisit, Investasi Swasta, Neraca Perdagangan & Pembayaran).
Tier 2: Sectoral Condition (11 BEI Sectors, OJK Credit Growth, Tax & Fiscal Incentives).
Tier 3: Company Condition (Moat, Profitability ROE, PSP & Governance, Management Integrity).
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class IndonesianMacroVariables(BaseModel):
    """
    7 Variabel Ekonomi Makro Utama Indonesia (Kondisi Makroekonomi).
    """
    gdp_growth_pct: float = Field(..., description="1. PDB: Pertumbuhan ekonomi RI YoY (%)")
    gdp_assessment: str = Field(..., description="Evaluasi tren ekspansi ekonomi nasional")

    inflation_pct: float = Field(..., description="2. Inflasi: IHK YoY (%)")
    inflation_assessment: str = Field(..., description="Evaluasi stabilitas harga di batas sasaran Bank Indonesia (2.5% ± 1%)")

    bi_rate_pct: float = Field(..., description="3. Tingkat Bunga: Suku bunga acuan BI-Rate (%)")
    interest_rate_stance: str = Field(..., description="Sikap kebijakan moneter BI (Hawkish / Netral / Dovish)")

    usd_idr_rate: float = Field(..., description="4. Kurs Rupiah: Nilai tukar spot USD/IDR")
    fx_momentum: str = Field(..., description="Tren apresiasi/depresiasi dan volatilitas Rupiah")

    fiscal_deficit_pct: float = Field(..., description="5. Anggaran Defisit: Defisit APBN terhadap PDB (%)")
    fiscal_assessment: str = Field(..., description="Kesehatan anggaran fiskal & belanja modal pemerintah (< 3% PDB)")

    private_investment_status: str = Field(..., description="6. Investasi Swasta: Realisasi PMDN/PMA & proyek hilirisasi")

    trade_balance_usd_b: float = Field(..., description="7. Neraca Perdagangan: Surplus ekspor bulanan (Miliar USD)")
    trade_assessment: str = Field(..., description="Kinerja transaksi berjalan didorong ekspor komoditas bernilai tambah")


class SectoralConditionItem(BaseModel):
    """
    Tingkat 2: Kondisi Sektoral Industri BEI (IDX-IC).
    """
    sector_name: str = Field(..., description="Nama sektor BEI (misal: Financials, Basic Materials, Energy)")
    stance: Literal["OVERWEIGHT", "NEUTRAL", "UNDERWEIGHT"] = Field(..., description="Sikap alokasi sektor")
    business_model_outlook: str = Field(..., description="Model bisnis industri & tren rantai pasok")
    credit_growth_outlook: str = Field(..., description="Tingkat pertumbuhan kredit industri per OJK")
    tax_and_incentive_support: str = Field(..., description="Insentif fiskal/pajak (PPN DTP, tax holiday, dsb.)")
    ease_of_investment: str = Field(..., description="Kemudahan investasi & regulasi sektor")


class TopDownStockPick(BaseModel):
    """
    Tingkat 3: Kondisi Emiten Pilihan Hasil Kurasi Top-Down.
    """
    ticker: str = Field(..., description="Simbol emiten (misal: BBCA, INCO)")
    company_name: str = Field(..., description="Nama lengkap perusahaan")
    sector: str = Field(..., description="Sektor industri BEI")
    price: float = Field(..., description="Harga saham terkini")
    recommendation: str = Field(..., description="Rekomendasi taktis (BUY, HOLD WATCH, AVOID)")
    trading_style: Literal["DAILY_TRADE", "SWING_TRADE", "INVESTING"] = Field(..., description="Gaya trading/investasi")

    # 3-Tier Top-Down Attribution
    macro_fit: str = Field(..., description="Relevansi terhadap 7 variabel makro (misal: inflasi rendah / kurs stabil)")
    sector_fit: str = Field(..., description="Kekuatan sektor & dukungan insentif industri OJK")
    company_strengths: str = Field(..., description="Model bisnis perusahaan, profitabilitas ROE, dan integritas manajemen")

    primary_catalyst: str = Field(..., description="Katalis pemicu utama")
    tactical_action: str = Field(..., description="Arahan tindakan kualitatif")


class TopDownIHSGAnalysisResponse(BaseModel):
    """
    Respon Utuh Sintesis Top-Down Analysis Pasar Modal Indonesia (IHSG).
    """
    success: bool = True
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    macroeconomic_condition: IndonesianMacroVariables
    sectoral_conditions: List[SectoralConditionItem]
    top_down_stock_picks: List[TopDownStockPick]
    executive_mentor_summary: str = Field(..., description="Sintesis 1 paragraf bahasa manusia untuk investor umum")


class EvaluatedVariableItem(BaseModel):
    """
    Evaluasi variabel makroekonomi inti dengan perbandingan historis.
    """
    variable_name: str = Field(description="Nama variabel contoh: 'Kurs Rupiah (USD/IDR)'")
    variable_name_en: Optional[str] = None
    raw_display: str = Field(description="Nilai tampilan angka riil")
    previous_display: Optional[str] = None
    delta_display: Optional[str] = None
    weight: float = Field(default=1/7, description="Bobot evaluasi 1/7")
    individual_score: float = Field(ge=0.0, le=100.0, description="Skor evaluasi 0-100")
    weighted_score: float = Field(description="individual_score * 1/7")
    health_status: Literal["PRIMA", "SEHAT", "MODERAT", "WASPADA"]
    assessment: str = Field(description="Ulasan ringkas Indonesia")
    assessment_en: Optional[str] = None


class IndonesianMacroSubagentOutput(BaseModel):
    """
    Data Output Bersih Analisis AI IHSG berbasis komparasi data historis.
    """
    composite_macro_score: float = Field(ge=0.0, le=100.0, description="Skor komposit terbobot total 0-100")
    macro_health_label: str = Field(description="Label kesehatan sederhana contoh: 'Tekanan Defensif'")
    macro_health_label_en: Optional[str] = None
    stance_badge: Literal["BULLISH", "SIDEWAYS", "BEARISH"] = Field(description="Badge sentimen")
    ihsg_direction: str = Field(description="Arah IHSG")
    ihsg_direction_en: Optional[str] = None
    market_index_summary: Optional[str] = None
    market_index_summary_en: Optional[str] = None
    summary_conclusion: str = Field(
        ...,
        description="Kesimpulan komprehensif objektif dalam Bahasa Indonesia"
    )
    summary_conclusion_en: Optional[str] = None
    evaluated_variables: List[EvaluatedVariableItem]
    leading_sectors: List[str] = Field(default_factory=list)
    leading_sectors_en: Optional[List[str]] = None
    risk_factors: List[str] = Field(default_factory=list)
    risk_factors_en: Optional[List[str]] = None
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class TradableStockProxy(BaseModel):
    """
    Saham Ekuitas BEI yang Berkorelasi Erat dengan Pergerakan Harga Komoditas.
    """
    ticker: str = Field(description="Kode saham BEI contoh: ARCI, ANTM")
    company_name: str = Field(description="Nama lengkap emiten")
    relevance_reason: str = Field(description="Alasan keterkaitan fundamental dengan komoditas")
    relevance_reason_en: Optional[str] = None
    current_price: Optional[float] = None
    change_pct: Optional[float] = None
    quant_score: Optional[float] = None
    rl_calibrated_score: Optional[float] = None
    applied_rl_weight: Optional[float] = None


class CommodityProxyItem(BaseModel):
    """
    Item Radar Komoditas Acuan Dunia & Proksi Saham BEI.
    """
    commodity_id: str = Field(description="ID komoditas contoh: gold, copper, nickel")
    commodity_name: str = Field(description="Nama komoditas contoh: Emas Fisik (XAU/USD)")
    commodity_name_en: Optional[str] = None
    current_price: float
    price_unit: str
    change_pct: float
    catalyst_badge: str = Field(description="Label badge terbaik contoh: 'Gold Catalyst'")
    is_rallying: bool = Field(description="True jika pergerakan positif")
    applied_rl_weight: Optional[float] = None
    tradable_stocks: List[TradableStockProxy]


class CommodityProxyRadarResponse(BaseModel):
    """
    Response Payload Radar Proksi Saham Komoditas BEI.
    """
    success: bool = True
    commodities: List[CommodityProxyItem]
    rl_applied_weight: Optional[float] = None
    rl_sample_count: Optional[int] = None
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# US Macro & Wall Street Subagent Schemas

class USMacroIndicatorItem(BaseModel):
    """
    Indikator Makroekonomi Inti Amerika Serikat (S&P 500 & The Fed).
    """
    indicator_name: str = Field(description="Nama indikator contoh: 'Suku Bunga (The Fed)'")
    indicator_name_en: Optional[str] = None
    raw_display: str = Field(description="Nilai tampilan angka contoh: '4.75% - 5.00%'")
    previous_display: Optional[str] = None
    delta_display: Optional[str] = None
    weight: float = Field(default=1/7, description="Bobot evaluasi")
    individual_score: float = Field(ge=0.0, le=100.0)
    weighted_score: float
    health_status: Literal["PRIMA", "SEHAT", "MODERAT", "WASPADA"]
    assessment: str
    assessment_en: Optional[str] = None


class USTradableStockProxy(BaseModel):
    """
    Saham Ekuitas Wall Street / S&P 500 yang Menjadi Proksi Katalis Sektoral.
    """
    ticker: str = Field(description="Ticker US contoh: NVDA, AAPL")
    company_name: str = Field(description="Nama lengkap perusahaan")
    relevance_reason: str = Field(description="Alasan keterkaitan fundamental")
    relevance_reason_en: Optional[str] = None
    current_price: Optional[float] = None
    change_pct: Optional[float] = None


class USSectorProxyItem(BaseModel):
    """
    Item Radar Sektor Unggulan Wall Street & Proksi Saham S&P 500.
    """
    theme_id: str = Field(description="ID tema contoh: mega_tech, semis, banking")
    theme_name: str = Field(description="Nama tema contoh: Mega-Cap Big Tech & AI")
    theme_name_en: Optional[str] = None
    catalyst_badge: str = Field(description="Label badge contoh: 'AI Infra Catalyst'")
    momentum_pct: float
    is_positive: bool = True
    tradable_stocks: List[USTradableStockProxy]


class USMacroSubagentOutput(BaseModel):
    """
    Data Output Bersih Analisis AI Makro Wall Street (S&P 500 & NASDAQ).
    """
    composite_macro_score: float = Field(ge=0.0, le=100.0, description="Skor komposit makro AS")
    macro_health_label: str = Field(description="Label kesehatan sederhana")
    macro_health_label_en: Optional[str] = None
    stance_badge: Literal["BULLISH", "SIDEWAYS", "BEARISH"]
    wall_street_direction: str = Field(description="Arah pergerakan S&P 500")
    wall_street_direction_en: Optional[str] = None
    market_index_summary: Optional[str] = None
    market_index_summary_en: Optional[str] = None
    summary_conclusion: str = Field(description="Kesimpulan analisis AI makro Wall Street")
    summary_conclusion_en: Optional[str] = None
    evaluated_indicators: List[USMacroIndicatorItem]
    leading_sectors: List[str]
    leading_sectors_en: Optional[List[str]] = None
    risk_factors: List[str]
    risk_factors_en: Optional[List[str]] = None
    sector_proxies: List[USSectorProxyItem] = Field(default_factory=list)
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


