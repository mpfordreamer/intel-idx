"""
xau_service.py — Dedicated Service Layer for Spot Gold & Precious Metals Intelligence.
Encapsulates Spot Gold (XAU/USD) macro driver synthesis (US TIPS real yields, DXY, Central Bank Demand),
simple Wall Street Gold ETF recommendations, BEI mining stocks, and multi-channel dual schema output.
Follows Controller-Service pattern: controllers have zero business logic.
"""

import asyncio
import hashlib
import json
import re
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timezone

from app.config import get_settings
from app.schemas.arbitrage_schema import (
    ArbitrageCatalystTemplate,
    ArbitrageEvaluateRequest,
    ArbitrageEvaluateResponse,
    ArbitrageSubMetric,
    CrossAssetImpactMatrix,
    InstrumentImpactItem,
)
from app.scrapers.arbitrage_news_scraper import ArbitrageNewsScraper
from app.services.hermes import (
    clean_institutional_markdown,
    clear_team_result,
    load_team_result,
    run_team,
    save_team_result,
    team_slot_key,
)
from app.services.technical_indicator_service import TechnicalIndicatorService
from app.services.trading_council_service import TradingCouncilService
from app.utils.logger import get_logger

logger = get_logger("services.xau")
settings = get_settings()

GOLD_TEAM_CATALYSTS: Tuple[str, ...] = ("PPI", "CPI", "NFP", "FOMC")
GOLD_SPECIALISTS: Tuple[str, ...] = (
    "Real yields, the dollar and Fed policy",
    "Central bank demand and geopolitics",
    "Price technicals and liquidity",
    "Risk challenger: argue against the most likely verdict",
)
_GOLD_TEAM_INSTRUCTIONS = (
    "Role: senior gold (XAU/USD) analyst. Judge gold after each US release: PPI, CPI, NFP and FOMC.\n"
    "hermes_score is 0-100: 0 very bearish for gold, 50 neutral, 100 very bullish.\n"
    "Write short, plain sentences for everyday investors. Fields ending in _id are Indonesian, _en English.\n"
    "summary: two sentences with the verdict and its strongest evidence. "
    "invalidation: one sentence with the numeric level or release that would prove it wrong. "
    "note: one sentence on that release. "
    "null or an empty figures list means the data is not available, never zero: say so plainly.\n"
    "Return JSON only:\n"
    '{"summary_id":"...","summary_en":"...","invalidation_id":"...","invalidation_en":"...",'
    '"catalysts":{"PPI":{"hermes_score":55,"note_id":"...","note_en":"..."},"CPI":{...},"NFP":{...},"FOMC":{...}}}'
)


def is_complete_gold_verdict(verdict: Dict[str, Any]) -> bool:
    """Require every text the page shows and a numeric score for all four releases."""
    catalysts = verdict.get("catalysts")
    return (
        all(verdict.get(f"{name}_{lang}") for name in ("summary", "invalidation") for lang in ("id", "en"))
        and isinstance(catalysts, dict)
        and all(
            isinstance(catalysts.get(name), dict)
            and type(catalysts[name].get("hermes_score")) in (int, float)
            and catalysts[name].get("note_id")
            and catalysts[name].get("note_en")
            for name in GOLD_TEAM_CATALYSTS
        )
    )


def _release_signature(res: ArbitrageEvaluateResponse) -> str:
    """Fingerprint of the released figures, so a team result is dropped once a figure changes."""
    figures = [[m.key, m.actual, m.forecast, m.previous] for m in res.evaluated_metrics]
    return hashlib.sha256(json.dumps(figures).encode()).hexdigest()[:16]


class XAUService:
    """
    Dedicated Service Layer for Spot Gold (XAU/USD) & Bullion Macro Intelligence.
    """

    def __init__(self):
        self._arbitrage_scraper = ArbitrageNewsScraper()
        self._council_service = TradingCouncilService()

    async def get_gold_intelligence(self) -> Dict[str, Any]:
        """
        All-in-one Spot Gold intelligence combining live macro drivers, 1Q/1Y historical trends,
        Wall Street Gold ETFs, domestic BEI mining stocks, and clean social output.
        """
        gold_data = None
        xau_hist: Dict[str, Any] = {}
        dxy_hist: Dict[str, Any] = {}
        tnx_hist: Dict[str, Any] = {}
        try:
            from app.services.fundamental_service import FundamentalAIService, or_na
            from app.services.hermes_service import HermesService
            import asyncio

            fund_svc = FundamentalAIService()
            hermes_svc = HermesService()
            fund_res, xau_h, dxy_h, tnx_h = await asyncio.gather(
                fund_svc.get_xau_fundamental(),
                hermes_svc._fetch_yahoo_historical_trend("GC=F"),
                hermes_svc._fetch_yahoo_historical_trend("DX-Y.NYB"),
                hermes_svc._fetch_yahoo_historical_trend("^TNX"),
                return_exceptions=True,
            )
            if not isinstance(fund_res, Exception):
                gold_data = fund_res
            if isinstance(xau_h, dict):
                xau_hist = xau_h
            if isinstance(dxy_h, dict):
                dxy_hist = dxy_h
            if isinstance(tnx_h, dict):
                tnx_hist = tnx_h
        except Exception as e:
            logger.warning(f"Live gold intelligence fetch error: {e}")

        if not gold_data or not getattr(gold_data, "spot_price_usd", 0):
            return {
                "status": "degraded",
                "asset": "Spot Gold (XAU/USD)",
                "price_usd": None,
                "change_24h_pct": None,
                "recommendation": "HOLD WATCH",
                "macro_drivers": {},
                "historical_trends": {"xau": xau_hist, "dxy": dxy_hist, "us10y": tnx_hist},
                "us_etf_picks": [],
                "idx_mining_stocks": [
                    {"ticker": "ANTM", "name": "PT Aneka Tambang Tbk", "role": "Produsen & pemurni emas batangan resmi BEI"},
                    {"ticker": "BRMS", "name": "PT Bumi Resources Minerals Tbk", "role": "Tambang emas Grup Bakrie & Salim"},
                    {"ticker": "MDKA", "name": "PT Merdeka Copper Gold Tbk", "role": "Tambang emas Tujuh Bukit & Proyek Pani"},
                ],
                "thesis": "Data live Spot Gold (XAU/USD) sedang dalam sinkronisasi. Menunggu kutipan pasar terverifikasi.",
                "social_text": "Spot Gold (XAU/USD) sedang menunggu pembaruan kutipan live dari pasar.",
                "formatted_social_text": "Spot Gold (XAU/USD) sedang menunggu pembaruan kutipan live dari pasar.",
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }

        spot_price = float(gold_data.spot_price_usd)
        change_24h = float(gold_data.change_24h_pct)
        tips_yield = gold_data.us_10y_tips_real_yield_pct
        dxy = gold_data.dxy_dollar_index
        cb_tonnes = gold_data.central_bank_net_accumulation_tonnes
        aisc = float(gold_data.aisc_mining_floor_usd)
        rec = gold_data.recommendation
        thesis = gold_data.thesis
        safe_haven = gold_data.safe_haven_regime

        us_etf_picks = [
            {
                "ticker": "$GLD",
                "name": "SPDR Gold Shares",
                "recommendation": rec,
                "catalysts": "ETF emas fisik likuiditas tinggi dengan dukungan cadangan batangan teraudit.",
            },
            {
                "ticker": "$IAU",
                "name": "iShares Gold Trust",
                "recommendation": rec,
                "catalysts": "Struktur biaya pengelolaan rendah untuk eksposur emas jangka menengah-panjang.",
            },
            {
                "ticker": "$GDX",
                "name": "VanEck Gold Miners ETF",
                "recommendation": rec,
                "catalysts": "Sensitivitas tinggi terhadap pelebaran margin tambang saat harga spot bertahan di atas AISC.",
            },
        ]

        idx_mining_stocks = [
            {"ticker": "ANTM", "name": "PT Aneka Tambang Tbk", "role": "Produsen & pemurni emas batangan resmi BEI"},
            {"ticker": "BRMS", "name": "PT Bumi Resources Minerals Tbk", "role": "Tambang emas Grup Bakrie & Salim"},
            {"ticker": "MDKA", "name": "PT Merdeka Copper Gold Tbk", "role": "Tambang emas Tujuh Bukit & Proyek Pani"},
        ]

        q1_pct = xau_hist.get("pct_1q")
        y1_pct = xau_hist.get("pct_1y")
        horizon_line = (
            f"• Tren Historis XAU: 1Q {q1_pct:+.1f}% | 1Y {y1_pct:+.1f}%\n"
            if q1_pct is not None and y1_pct is not None
            else ""
        )

        social_text = (
            f"🟡 *GOLD MACRO RADAR: XAU/USD*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🎯 Rekomendasi : {rec}\n"
            f"• Harga Spot: ${spot_price:,.2f}/oz ({change_24h:+0.2f}%)\n"
            f"{horizon_line}"
            f"• Estimasi Real Yield 10Y: {or_na(tips_yield, '.2f', '%')}\n"
            f"• Indeks Dolar AS DXY: {or_na(dxy)}\n"
            f"• Biaya Tambang Acuan (AISC): ~${aisc:,.0f}/oz\n\n"
            f"🏦 *Proksi ETF Emas Wall Street:*\n"
            f"• $GLD: Likuiditas pasar primer terbesar\n"
            f"• $IAU: Eksposur pasif berbiaya rendah\n"
            f"• $GDX: Beta produsen tambang emas global\n\n"
            f"🇮🇩 *Proksi Saham Tambang BEI:*\n"
            f"• $ANTM: Produsen resmi emas batangan\n"
            f"• $BRMS: Ekspansi produksi emas domestik\n"
            f"• $MDKA: Aset emas Tujuh Bukit & Pani\n\n"
            f"💡 *Tesis Makro:* {thesis}\n\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"⚡ _Powered by © Ternak Automation_\n\n"
            f"_Disclaimer: Analisis berbasis data bursa & kecerdasan buatan. Bukan ajakan transaksi mengikat. Do Your Own Research (DYOR)._"
        ).strip()

        return {
            "status": "success",
            "asset": "Spot Gold (XAU/USD)",
            "price_usd": spot_price,
            "change_24h_pct": change_24h,
            "recommendation": rec,
            "macro_drivers": {
                "us_10y_tips_real_yield_pct": tips_yield,
                "dxy_dollar_index": dxy,
                "central_bank_net_accumulation_tonnes": cb_tonnes,
                "aisc_mining_floor_usd": aisc,
                "safe_haven_regime": safe_haven,
            },
            "historical_trends": {
                "xau": xau_hist,
                "dxy": dxy_hist,
                "us10y": tnx_hist,
            },
            "us_etf_picks": us_etf_picks,
            "idx_mining_stocks": idx_mining_stocks,
            "thesis": thesis,
            "social_text": social_text,
            "formatted_social_text": social_text,
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }

    async def get_news(self) -> Dict[str, Any]:
        """
        Returns real-time Gold and precious metals news headlines.
        Loads from dedicated GoldNewsScraper cache (cache/macro/) or fetches live.
        Guarantees zero cross-contamination with domestic/Indonesian news.
        """
        from app.scrapers.gold_news_scraper import GoldNewsScraper
        scraper = GoldNewsScraper()
        docs = scraper.load_from_cache()
        if not docs:
            docs = await scraper.scrape()

    # =========================================================================
    # Arbitrase 4 News Engine for High-Impact XAU/USD Catalysts
    # =========================================================================

    def get_arbitrage_catalyst_templates(self) -> List[ArbitrageCatalystTemplate]:
        """
        Returns pre-calibrated 4-metric templates for the 4 Tier-1 US economic releases:
        PPI, CPI, NFP, and FOMC.
        """
        return [
            ArbitrageCatalystTemplate(
                catalyst_id="PPI",
                catalyst_name="US Producer Price Index (PPI)",
                schedule_context="Bulanan (Pertengahan Bulan), Pukul 19:30 / 20:30 WIB",
                dominant_rule="Core PPI mengukur inflasi biaya input pabrik tanpa distorsi energi/pangan. Divergensi antara Headline dan Core kerap memicu jebakan arah (fakeout spike).",
                metrics=[
                    ArbitrageSubMetric(
                        key="ppi_mom",
                        name="US PPI MoM (Headline)",
                        category="headline",
                        previous="0.2%",
                        forecast="0.3%",
                        actual="0.4%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                    ArbitrageSubMetric(
                        key="core_ppi_mom",
                        name="US Core PPI MoM (Inti)",
                        category="core",
                        previous="0.2%",
                        forecast="0.2%",
                        actual="0.1%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                    ArbitrageSubMetric(
                        key="ppi_yoy",
                        name="US PPI YoY (Headline)",
                        category="headline",
                        previous="2.7%",
                        forecast="2.8%",
                        actual="3.0%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                    ArbitrageSubMetric(
                        key="core_ppi_yoy",
                        name="US Core PPI YoY (Inti)",
                        category="core",
                        previous="3.1%",
                        forecast="3.0%",
                        actual="2.9%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                ],
            ),
            ArbitrageCatalystTemplate(
                catalyst_id="CPI",
                catalyst_name="US Consumer Price Index (CPI)",
                schedule_context="Bulanan (Minggu Kedua/Ketiga), Pukul 19:30 / 20:30 WIB",
                dominant_rule="Core CPI MoM adalah jangkar acuan kebijakan suku bunga FOMC. Selisih 0.1% terhadap konsensus menggerakkan tren multi-minggu Emas.",
                metrics=[
                    ArbitrageSubMetric(
                        key="cpi_mom",
                        name="US CPI MoM (Headline)",
                        category="headline",
                        previous="0.2%",
                        forecast="0.2%",
                        actual="0.3%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                    ArbitrageSubMetric(
                        key="core_cpi_mom",
                        name="US Core CPI MoM (Inti)",
                        category="core",
                        previous="0.3%",
                        forecast="0.3%",
                        actual="0.2%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                    ArbitrageSubMetric(
                        key="cpi_yoy",
                        name="US CPI YoY (Headline)",
                        category="headline",
                        previous="2.6%",
                        forecast="2.6%",
                        actual="2.8%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                    ArbitrageSubMetric(
                        key="core_cpi_yoy",
                        name="US Core CPI YoY (Inti)",
                        category="core",
                        previous="3.3%",
                        forecast="3.3%",
                        actual="3.2%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                ],
            ),
            ArbitrageCatalystTemplate(
                catalyst_id="NFP",
                catalyst_name="US Non-Farm Payrolls (Ketenagakerjaan)",
                schedule_context="Jumat Pertama Setiap Bulan, Pukul 19:30 / 20:30 WIB",
                dominant_rule="Jika headline NFP bertambah namun Tingkat Pengangguran (U-3) naik atau Upah melambat, penguatan Dolar awal adalah jebakan yang cepat di-reversal oleh Emas.",
                metrics=[
                    ArbitrageSubMetric(
                        key="nfp_change",
                        name="Non-Farm Employment Change",
                        category="headline",
                        previous="142K",
                        forecast="150K",
                        actual="175K",
                        unit="K",
                        higher_is_bullish_usd=True,
                    ),
                    ArbitrageSubMetric(
                        key="unemployment_rate",
                        name="Unemployment Rate (Pengangguran)",
                        category="core",
                        previous="4.1%",
                        forecast="4.1%",
                        actual="4.3%",
                        unit="%",
                        higher_is_bullish_usd=False,  # Angka lebih tinggi = pengangguran naik = Dovish USD / Bullish Gold
                    ),
                    ArbitrageSubMetric(
                        key="hourly_earnings_mom",
                        name="Average Hourly Earnings MoM",
                        category="inflation",
                        previous="0.4%",
                        forecast="0.3%",
                        actual="0.2%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                    ArbitrageSubMetric(
                        key="hourly_earnings_yoy",
                        name="Average Hourly Earnings YoY",
                        category="inflation",
                        previous="3.8%",
                        forecast="3.8%",
                        actual="3.7%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                ],
            ),
            ArbitrageCatalystTemplate(
                catalyst_id="FOMC",
                catalyst_name="FOMC Rate Decision & Policy Projections",
                schedule_context="8 Kali Setahun (Kamis Dini Hari), Pukul 01:00 / 01:30 WIB",
                dominant_rule="Keputusan suku bunga sering kali dipatahkan oleh proyeksi Dot Plot atau nada bicara Ketua Fed Jerome Powell pada konferensi pers menit ke-30.",
                metrics=[
                    ArbitrageSubMetric(
                        key="fed_funds_rate",
                        name="Fed Funds Target Rate Change",
                        category="rate",
                        previous="5.00%",
                        forecast="4.75%",
                        actual="4.75%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                    ArbitrageSubMetric(
                        key="dot_plot_terminal",
                        name="Dot Plot 2026 Terminal Projection",
                        category="projection",
                        previous="3.40%",
                        forecast="3.40%",
                        actual="3.65%",
                        unit="%",
                        higher_is_bullish_usd=True,
                    ),
                    ArbitrageSubMetric(
                        key="statement_qt_guidance",
                        name="Balance Sheet QT Reduction Pace",
                        category="guidance",
                        previous="Hold",
                        forecast="Hold",
                        actual="Slowdown ($25B)",
                        unit="bps",
                        higher_is_bullish_usd=False,
                    ),
                    ArbitrageSubMetric(
                        key="powell_presser_tone",
                        name="Powell Presser Policy Stance",
                        category="sentiment",
                        previous="Neutral",
                        forecast="Neutral",
                        actual="Cautious Dovish",
                        unit="score",
                        higher_is_bullish_usd=False,
                    ),
                ],
            ),
        ]

    async def get_arbitrage_news(self, catalyst_id: str = "PPI", limit: int = 10) -> List[Dict[str, Any]]:
        """
        Retrieves real-time verified news headlines specifically filtered for the selected
        high-impact catalyst (PPI, CPI, NFP, or FOMC) from TradingView, Fed Wire, and Financial Wire.
        """
        return await self._arbitrage_scraper.scrape_catalyst_news(catalyst_id, limit=limit)

    @staticmethod
    def _matches_catalyst_metric(cat_id: str, m_key: str, title_lower: str) -> bool:
        if cat_id == "PPI":
            if m_key == "ppi_mom":
                return "ppi mom" in title_lower and "core" not in title_lower
            if m_key == "core_ppi_mom":
                return "core ppi mom" in title_lower
            if m_key == "ppi_yoy":
                return "ppi yoy" in title_lower and "core" not in title_lower
            if m_key == "core_ppi_yoy":
                return "core ppi yoy" in title_lower
        elif cat_id == "CPI":
            if m_key == "cpi_mom":
                return "cpi mom" in title_lower and "core" not in title_lower
            if m_key == "core_cpi_mom":
                return "core cpi mom" in title_lower
            if m_key == "cpi_yoy":
                return "cpi yoy" in title_lower and "core" not in title_lower
            if m_key == "core_cpi_yoy":
                return "core cpi yoy" in title_lower
        elif cat_id == "NFP":
            if m_key in ("nfp_change", "nfp"):
                return ("non farm payrolls" in title_lower or "nonfarm payrolls" in title_lower) and "private" not in title_lower
            if m_key == "unemployment_rate":
                return "unemployment rate" in title_lower and "u6" not in title_lower
            if m_key == "hourly_earnings_mom":
                return "hourly earnings" in title_lower and "mom" in title_lower
            if m_key == "hourly_earnings_yoy":
                return "hourly earnings" in title_lower and "yoy" in title_lower
        elif cat_id == "FOMC":
            if m_key == "fed_funds_rate":
                return "interest rate" in title_lower or "fed funds" in title_lower
            if m_key in ("dot_plot_terminal", "dot_plot_2026"):
                return "economic projections" in title_lower or "dot plot" in title_lower
        return False

    async def sync_catalyst_metrics_from_calendar(self, catalyst_id: str) -> Optional[ArbitrageCatalystTemplate]:
        """
        Queries official TradingView economic calendar events (2+ year history) and syncs
        actual, forecast, previous, plus 1-Quarter (1Q) and 1-Year (1Y) comparison baselines.
        """
        cat_id = catalyst_id.upper().strip()
        templates = self.get_arbitrage_catalyst_templates()
        target_template = next((t for t in templates if t.catalyst_id == cat_id), None)
        if not target_template:
            return None

        try:
            events = await self._council_service.fetch_live_economic_calendar()
        except Exception as e:
            logger.debug(f"Calendar fetch failed during arbitrage auto-sync: {e}")
            events = []

        if not events:
            return target_template

        def _clean_val(v: Any) -> str:
            if v is None:
                return "-"
            s = re.sub(r"^(Konsensus|Sebelumnya)\s*", "", str(v).strip(), flags=re.IGNORECASE).strip()
            if not s or s.lower() in ("-", "—", "–", "n/a", "na", "null", "none"):
                return "-"
            return s

        sorted_events = sorted(events, key=lambda ev: (ev.get("date", "") or "", ev.get("time", "") or ""), reverse=True)
        latest_date: Optional[str] = None

        for metric in target_template.metrics:
            m_key = metric.key.lower()
            matched_series = [
                ev for ev in sorted_events
                if ev.get("country", "").upper() in ("US", "USD")
                and self._matches_catalyst_metric(cat_id, m_key, str(ev.get("title", "")).lower())
            ]

            if matched_series:
                released_series = [ev for ev in matched_series if _clean_val(ev.get("actual")) != "-"]
                newest = released_series[0] if released_series else matched_series[0]
                upcoming_with_fc = next(
                    (ev for ev in matched_series if _clean_val(ev.get("actual")) == "-" and _clean_val(ev.get("forecast")) != "-"),
                    None,
                )

                act = _clean_val(newest.get("actual"))
                fc = _clean_val((upcoming_with_fc or newest).get("forecast"))
                prev = _clean_val(newest.get("previous"))
                if act != "-":
                    metric.actual = act
                    metric.is_live = True
                    target_template.is_live_synced = True
                    latest_date = newest.get("date") or latest_date
                if fc != "-":
                    metric.forecast = fc
                elif len(released_series) >= 2:
                    # Fallback to weighted trend projection from released calendar prints when consensus is missing
                    nums: List[float] = []
                    for rel_ev in released_series[:3]:
                        clean_num = re.sub(r"[^\d\.\-+]", "", _clean_val(rel_ev.get("actual")))
                        if clean_num and clean_num not in ("-", "+", "."):
                            try:
                                nums.append(float(clean_num))
                            except ValueError:
                                pass
                    if nums:
                        weights = [0.5, 0.3, 0.2][:len(nums)]
                        proj = sum(v * w for v, w in zip(nums, weights)) / sum(weights)
                        unit_sfx = "" if metric.unit == "score" else metric.unit
                        metric.forecast = f"{proj:.2f}{unit_sfx}" if unit_sfx == "%" else f"{proj:.0f}{unit_sfx}"

                if prev != "-":
                    metric.previous = prev

                if len(released_series) >= 4:
                    q_ev = released_series[3]
                    metric.trend_1q_summary = f"1Q lalu ({q_ev.get('date', '-')[:7]}): {_clean_val(q_ev.get('actual'))}"
                elif len(released_series) >= 2:
                    q_ev = released_series[-1]
                    metric.trend_1q_summary = f"Rilis awal ({q_ev.get('date', '-')[:7]}): {_clean_val(q_ev.get('actual'))}"

                if len(released_series) >= 12:
                    y_ev = released_series[11]
                    metric.trend_1y_summary = f"1Y lalu ({y_ev.get('date', '-')[:7]}): {_clean_val(y_ev.get('actual'))}"
                elif len(released_series) >= 6:
                    y_ev = released_series[-1]
                    metric.trend_1y_summary = f"Histori terjauh ({y_ev.get('date', '-')[:7]}): {_clean_val(y_ev.get('actual'))}"

        if latest_date:
            target_template.as_of_date = latest_date
        return target_template

    def _synthesize_council_desks_for_arbitrage(
        self,
        catalyst_name: str,
        macro_regime: str,
        alignment_type: str,
        headline_bias: str,
        core_bias: str,
        hawkish_count: int,
        dovish_count: int,
        expected_pips: str,
        invalidation_condition: str,
        horizon_summary: str = "",
        is_en: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Synthesizes viewpoints across all 15 specialist desks calibrated to the active macro regime,
        latest-vs-previous momentum, and anti-slop copywriting standards (zero PROCESSING stubs).
        """
        is_bull_trap_sell = alignment_type == "DIVERGENCE_SPLIT" and headline_bias == "DOVISH_USD"
        is_bear_trap_buy = alignment_type == "DIVERGENCE_SPLIT" and headline_bias == "HAWKISH_USD"
        is_stagflation = macro_regime == "STAGFLATION_TRAP"
        is_tightening = macro_regime == "TIGHTENING_SHOCK"
        is_easing = macro_regime == "DISINFLATION_EASING"

        if is_tightening:
            regime_stance = "BEARISH"
            regime_pips = expected_pips
        elif is_easing or is_stagflation or is_bear_trap_buy:
            regime_stance = "BULLISH"
            regime_pips = expected_pips
        elif is_bull_trap_sell:
            regime_stance = "BEARISH"
            regime_pips = expected_pips
        elif hawkish_count > dovish_count:
            regime_stance = "BEARISH"
            regime_pips = expected_pips
        elif dovish_count > hawkish_count:
            regime_stance = "BULLISH"
            regime_pips = expected_pips
        else:
            regime_stance = "NEUTRAL"
            regime_pips = expected_pips

        ctx_note = f" {horizon_summary}" if horizon_summary else ""

        def _desk(d_id: int, name: str, title: str, bias: str, conv: int, pips: str, thesis: str) -> Dict[str, Any]:
            return {
                "id": d_id,
                "name": name,
                "title": title,
                "bias": bias,
                "conviction": conv,
                "pips": pips,
                "thesis": thesis,
                "status": "EVALUATED",
            }

        if is_en:
            if is_stagflation:
                vance_thesis = (
                    f"{catalyst_name} signals stagflationary friction: inflation persists while labor or core demand cools.{ctx_note} "
                    f"Across post-1971 cycles, this underpins safe-haven bullion demand as long as real yields fail to break higher ({invalidation_condition})."
                )
                vance_conv = 84
            elif is_bear_trap_buy:
                vance_thesis = (
                    f"{catalyst_name} headline accelerated while the core gauge cooled.{ctx_note} "
                    f"Bond desks prioritize core trend once initial liquidity spikes fade; wait for an M15 close before scaling long ({invalidation_condition})."
                )
                vance_conv = 83
            elif is_bull_trap_sell:
                vance_thesis = (
                    f"{catalyst_name} headline softened while sticky core inflation stayed elevated.{ctx_note} "
                    f"Initial gold rallies remain fragile if Treasury yields rebound; respect the invalidation boundary ({invalidation_condition})."
                )
                vance_conv = 81
            elif is_tightening:
                vance_thesis = (
                    f"All {catalyst_name} prints skewed hawkish ({hawkish_count} Hawkish vs {dovish_count} Dovish).{ctx_note} "
                    f"Rising real-yield opportunity cost pressures non-yielding gold until Treasury yields stabilize ({invalidation_condition})."
                )
                vance_conv = 86
            elif is_easing:
                vance_thesis = (
                    f"Coordinated cooling across {catalyst_name} ({dovish_count} Dovish) eases US 10Y real yields.{ctx_note} "
                    f"Institutional buyers tend to accumulate measured pullbacks while DXY stays capped ({invalidation_condition})."
                )
                vance_conv = 87
            else:
                vance_thesis = (
                    f"{catalyst_name} split evenly ({hawkish_count} Hawkish vs {dovish_count} Dovish) without clear directional dominance.{ctx_note} "
                    f"Avoid chasing early breakouts until structure clears the consolidation band ({invalidation_condition})."
                )
                vance_conv = 64

            powell_bias = "BEARISH" if is_tightening else ("BULLISH" if is_easing else "NEUTRAL")
            powell_conv = 84 if powell_bias != "NEUTRAL" else 76
            powell_thesis = (
                f"The FOMC weighs sustained core trend in {catalyst_name} against its dual mandate rather than reacting to one monthly headline."
                if powell_bias == "NEUTRAL"
                else f"Broad {catalyst_name} alignment shifts Fed rate-path expectations toward {'higher-for-longer restraint' if powell_bias == 'BEARISH' else 'measured policy easing'}."
            )
            buffett_bias = "NEUTRAL" if not (is_easing or is_stagflation) else "BULLISH"
            buffett_thesis = (
                "Gold produces no cash flow or coupon; its relative appeal rises only when real rates are eroded by inflation and investors seek fiat purchasing-power protection."
            )
            return [
                _desk(1, "Dean Vance", "50-Year Veteran Macro Lead", regime_stance, vance_conv, regime_pips, vance_thesis),
                _desk(2, "Macro Rates Desk", "US Yields & Dollar Specialist", regime_stance, max(0, vance_conv - 2), regime_pips, f"US 10Y real yields and DXY dictate gold holding cost post-{catalyst_name}. Watch whether yields hold beyond last quarter's range."),
                _desk(3, "Geopolitical Desk", "Regional Risk & Conflict Analyst", "BULLISH" if not is_tightening else "NEUTRAL", 76, "Scenario +0.5% to +1.2%" if not is_tightening else "±0.4% Neutral", "Geopolitical risk premia and trade fragmentation sustain physical safe-haven demand even amid Dollar swings."),
                _desk(4, "Risk Management Desk", "Market Trap & Liquidity Specialist", "NEUTRAL" if alignment_type != "HARMONIC_ALIGNED" else regime_stance, 85, "ATR Risk Guard", f"Execution discipline prohibits minute-0 entries on {catalyst_name}. Keep sizing conservative and honor invalidation ({invalidation_condition})."),
                _desk(5, "Central Bank Reserves", "Sovereign Bullion Flow Analyst", "BULLISH" if not is_tightening else "NEUTRAL", 82, "Structural Bid", "Multi-year central bank reserve diversification continues absorbing sharp dips into major support zones."),
                _desk(6, "Technical & SMC Desk", "Order Block & FVG Specialist", regime_stance, max(64, vance_conv - 3), regime_pips, f"SMC tracks opening liquidity sweeps and M15 Break of Structure after {catalyst_name}; enter only on closed confirmation candles."),
                _desk(7, "Options Volatility Desk", "Implied Vol & StdDev Analyst", "NEUTRAL", 79, regime_pips, f"XAU implied volatility typically expands ahead of {catalyst_name} before compressing once core numbers clear."),
                _desk(8, "Commodities & Inflation", "Energy & Supply Chain Analyst", "BULLISH" if (is_stagflation or is_easing) else ("BEARISH" if is_tightening else "NEUTRAL"), 74, "Energy-CPI Pass-Through", "Energy and input supply conditions govern whether headline inflation feeds into core pricing next quarter."),
                _desk(9, "Institutional Flow Desk", "CFTC COT Positioning Analyst", regime_stance, 75, regime_pips, f"Managed-money futures desks assess crowded net-long exposure before adding or trimming contracts on {catalyst_name}."),
                _desk(10, "Global Liquidity Desk", "World M2 Money Supply Analyst", "BULLISH" if (is_easing or is_stagflation) else "NEUTRAL", 77, "1Q - 1Y Horizon", "Global central bank balance-sheet liquidity and fiscal deficits support scarce monetary assets across 1Q-1Y trends."),
                _desk(11, "Retail Sentiment Desk", "Contrarian Positioning Analyst", regime_stance if alignment_type == "DIVERGENCE_SPLIT" else "NEUTRAL", 72, "Contrarian Signal", "Immediate retail knee-jerk positioning at release frequently diverges from institutional hedging at extremes."),
                _desk(12, "Catalyst Wire Desk", "News Cascade Sequencing Analyst", regime_stance, 78, regime_pips, f"Weights {catalyst_name} hierarchy against prior 1Q and 1Y trajectory before validating trend continuation."),
                _desk(13, "Chief Investment Strategist", "Multi-Asset Portfolio Director", regime_stance if macro_regime != "CONSOLIDATION" else "NEUTRAL", 76, "Portfolio Balance", "Adjusts hedge weight gradually against Treasuries and cash equivalents as real rates shift."),
                _desk(14, "Warren Buffett", "Intrinsic Value & Moat Strategist", buffett_bias, 70, "Multi-Year Horizon", buffett_thesis),
                _desk(15, "Jerome Powell", "Fed Monetary Reaction Official", powell_bias, powell_conv, "Rate Path Guidance", powell_thesis),
            ]

        if is_stagflation:
            vance_thesis = (
                f"Data {catalyst_name} menunjukkan tekanan stagflasi: inflasi bertahan namun daya serap tenaga kerja/inti melemah.{ctx_note} "
                f"Dalam pola siklus pasca-1971, kondisi ini mendukung permintaan lindung nilai emas selama yield riil gagal menembus puncak baru ({invalidation_condition})."
            )
            vance_conv = 84
        elif is_bear_trap_buy:
            vance_thesis = (
                f"Angka headline {catalyst_name} memanas tetapi komponen inti justru mendingin.{ctx_note} "
                f"Pelaku pasar obligasi biasanya menilai tren inti setelah gejolak awal mereda; tunggu penutupan candle M15 sebelum masuk beli ({invalidation_condition})."
            )
            vance_conv = 83
        elif is_bull_trap_sell:
            vance_thesis = (
                f"Angka headline {catalyst_name} tampak melunak sementara inflasi inti tetap kaku.{ctx_note} "
                f"Kenaikan awal emas berisiko tertahan jika yield obligasi AS kembali naik; pertahanan posisi beli gugur bila harga menembus batas invalidasi ({invalidation_condition})."
            )
            vance_conv = 81
        elif is_tightening:
            vance_thesis = (
                f"Seluruh indikator {catalyst_name} bergerak hawkish ({hawkish_count} Hawkish vs {dovish_count} Dovish).{ctx_note} "
                f"Kenaikan biaya peluang imbal hasil riil mendorong dana jangka pendek keluar dari emas hingga muncul sinyal stabilisasi obligasi ({invalidation_condition})."
            )
            vance_conv = 86
        elif is_easing:
            vance_thesis = (
                f"Pendinginan serempak pada {catalyst_name} ({dovish_count} Dovish) membuka ruang penurunan yield riil US 10Y.{ctx_note} "
                f"Pembeli institusional cenderung menambah eksposur pada koreksi terukur selama DXY tetap tertekan ({invalidation_condition})."
            )
            vance_conv = 87
        else:
            vance_thesis = (
                f"Rilis {catalyst_name} terpecah ({hawkish_count} Hawkish vs {dovish_count} Dovish) tanpa dominasi arah jelas.{ctx_note} "
                f"Hindari mengejar breakout dini sebelum struktur harga mengonfirmasi arah di luar rentang konsolidasi ({invalidation_condition})."
            )
            vance_conv = 64

        powell_bias = "BEARISH" if is_tightening else ("BULLISH" if is_easing else "NEUTRAL")
        powell_conv = 84 if powell_bias != "NEUTRAL" else 76
        powell_thesis = (
            f"Komite FOMC menimbang konsistensi tren inti {catalyst_name} terhadap mandat ganda ketenagakerjaan dan stabilitas harga, bukan sekadar satu angka headline bulanan."
            if powell_bias == "NEUTRAL"
            else f"Keselarasan data {catalyst_name} memperkuat ekspektasi jalur suku bunga The Fed ke arah {'pengetatan lebih lama' if powell_bias == 'BEARISH' else 'pelonggaran bertahap'}."
        )

        buffett_bias = "NEUTRAL" if not (is_easing or is_stagflation) else "BULLISH"
        buffett_thesis = (
            "Emas tidak menghasilkan arus kas atau kupon; daya tariknya meningkat hanya saat suku bunga riil tergerus inflasi dan investor membutuhkan perlindungan daya beli mata uang fiat."
        )

        desks = [
            _desk(1, "Dean Vance", "Kepala Analis Makro 50 Tahun", regime_stance, vance_conv, regime_pips, vance_thesis),
            _desk(2, "Analis Suku Bunga Makro", "Spesialis Imbal Hasil & Dolar AS", regime_stance, max(0, vance_conv - 2), regime_pips, f"Arah US 10Y dan DXY menjadi penentu utama biaya peluang memegang XAU/USD pasca {catalyst_name}. Perhatikan apakah yield bertahan melampaui rilis 1Q lalu."),
            _desk(3, "Analis Geopolitik Global", "Analis Risiko Kawasan & Perang", "BULLISH" if not is_tightening else "NEUTRAL", 76, "Skenario +0.5% s/d +1.2%" if not is_tightening else "±0.4% Netral", "Premi risiko geopolitik dan fragmentasi perdagangan menjaga minat aset lindung nilai fisik meski volatilitas Dolar meningkat."),
            _desk(4, "Analis Manajemen Risiko", "Analis Jebakan Pasar & Likuiditas", "NEUTRAL" if alignment_type != "HARMONIC_ALIGNED" else regime_stance, 85, "Batas Risiko ATR", f"Disiplin eksekusi melarang entry pada menit ke-0 rilis {catalyst_name}. Tetapkan ukuran posisi konservatif dan patuhi batas pembatalan ({invalidation_condition})."),
            _desk(5, "Analis Cadangan Bank Sentral", "Analis Devisa Emas Bank Sentral", "BULLISH" if not is_tightening else "NEUTRAL", 82, "Penopang Struktural", "Mandat diversifikasi cadangan devisa bank sentral berjalan pada horison multi-tahun dan cenderung menyerap pelemahan tajam menuju zona support."),
            _desk(6, "Analis Teknis & Smart Money", "Analis Order Block & FVG", regime_stance, max(64, vance_conv - 3), regime_pips, f"Skenario SMC memantau penyapuan likuiditas sesi awal dan pembentukan Break of Structure pada M15 pasca {catalyst_name}; eksekusi hanya valid setelah candle konfirmasi tertutup."),
            _desk(7, "Analis Volatilitas Pasar", "Analis Opsi & Deviasi Standar", "NEUTRAL", 79, regime_pips, f"Volatilitas tersirat opsi XAU biasanya melebar sesaat sebelum {catalyst_name} lalu mengalami volatilitas crush setelah angka inti terserap pasar."),
            _desk(8, "Analis Komoditas & Inflasi", "Analis Pasokan Energi & Minyak", "BULLISH" if (is_stagflation or is_easing) else ("BEARISH" if is_tightening else "NEUTRAL"), 74, "Transmisi Energi & CPI", "Harga energi dan rantai pasok menentukan apakah tekanan inflasi headline akan menjalar ke komponen inti pada kuartal berikutnya."),
            _desk(9, "Analis Arus Dana Institusi", "Analis Komitmen Pedagang COT", regime_stance, 75, regime_pips, f"Manajer aset berjangka mengevaluasi apakah posisi net-long spekulatif sudah terlalu padat sebelum menambah atau memangkas kontrak saat {catalyst_name} keluar."),
            _desk(10, "Analis Likuiditas Global", "Analis Pasokan Uang M2 Dunia", "BULLISH" if (is_easing or is_stagflation) else "NEUTRAL", 77, "Horison 1Q - 1Y", "Ekspansi neraca bank sentral utama dan defisit fiskal AS menopang daya beli aset moneter langka dalam tren 1 kuartal hingga 1 tahun."),
            _desk(11, "Analis Sentimen Pasar Ritel", "Analis Kontrarian Posisi Ritel", regime_stance if alignment_type == "DIVERGENCE_SPLIT" else "NEUTRAL", 72, "Sinyal Kontrarian", "Reaksi spontan mayoritas ritel di detik awal headline kerap berlawanan dengan posisi lindung nilai meja institusi di zona ekstrem."),
            _desk(12, "Analis Rantai Katalis Berita", "Pelacak Dampak Berita Berantai", regime_stance, 78, regime_pips, f"Mengukur bobot hirarki data {catalyst_name} terhadap tren rilis kuartal terakhir (1Q) dan tahunan (1Y) sebelum memvalidasi lanjutan tren."),
            _desk(13, "Kepala Strategi Investasi", "Pengarah Alokasi Portofolio", regime_stance if macro_regime != "CONSOLIDATION" else "NEUTRAL", 76, "Penyeimbang Portofolio", "Menyesuaikan porsi aset lindung nilai secara bertahap terhadap obligasi pemerintah dan instrumen kas sesuai pergeseran suku bunga riil."),
            _desk(14, "Warren Buffett", "Tokoh Investasi Nilai Intrinsik", buffett_bias, 70, "Horison Multi-Tahun", buffett_thesis),
            _desk(15, "Jerome Powell", "Pejabat Reaksi Kebijakan The Fed", powell_bias, powell_conv, "Panduan Suku Bunga", powell_thesis),
        ]
        return desks

    def _get_live_or_cached_xau_spot(self) -> Optional[float]:
        """Read latest non-synthetic XAU spot price from live state or disk snapshot without 2024 hardcoded baselines."""
        try:
            from app.services.realtime_stream_service import LIVE_PRICES_STATE
            live_px = float(LIVE_PRICES_STATE.get("XAU", {}).get("price") or 0.0)
            if live_px > 500.0:
                return live_px
        except Exception:
            pass
        try:
            from app.services.fundamental_service import FundamentalAIService
            cached = FundamentalAIService.load_from_disk_cache("XAU", "MACRO")
            if isinstance(cached, dict) and cached.get("spot_price_usd"):
                px = float(cached["spot_price_usd"])
                if px > 500.0:
                    return px
        except Exception:
            pass
        return None

    @staticmethod
    def _format_spot_calibrated_move(pct_low: float, pct_high: float, direction_sign: str, spot_px: Optional[float]) -> str:
        """Express expected scenario sensitivity in % and spot-calibrated pips (1 pip = $0.10/oz)."""
        pct_str = f"{direction_sign}{pct_low:.1f}% s/d {direction_sign}{pct_high:.1f}%"
        if spot_px and spot_px > 500.0:
            pips_low = int(round((spot_px * (pct_low / 100.0)) * 10, -1))
            pips_high = int(round((spot_px * (pct_high / 100.0)) * 10, -1))
            return f"{direction_sign}{pips_low} s/d {direction_sign}{pips_high} Pips ({pct_str} Spot ${spot_px:,.0f})"
        return f"{pct_str} (Skenario Sensitivitas ATR)"

    def evaluate_arbitrage_4_news(self, request: ArbitrageEvaluateRequest) -> ArbitrageEvaluateResponse:
        """
        Evaluates 4 composite sub-metrics of a high-impact release using Latest vs Forecast AND
        Latest vs Previous momentum, 4-Quadrant macro regime classification, and spot-calibrated scenarios.
        """
        is_en = (getattr(request, "lang", "id") or "id").strip().lower().startswith("en")
        templates = {t.catalyst_id: t for t in self.get_arbitrage_catalyst_templates()}
        template = templates.get(request.catalyst_id.upper(), templates["PPI"])
        metrics_to_eval = request.metrics if request.metrics and len(request.metrics) == 4 else template.metrics

        def _parse_num(val_str: Optional[str]) -> Optional[float]:
            if not val_str:
                return None
            clean = re.sub(r"[^\d\.\-+]", "", str(val_str))
            if not clean or clean in ("-", "+", "."):
                return None
            try:
                return float(clean)
            except (ValueError, TypeError):
                return None

        evaluated: List[ArbitrageSubMetric] = []
        hawkish_count = 0
        dovish_count = 0
        neutral_count = 0
        decelerating_core_count = 0
        labor_softening = False
        headline_bias = "NEUTRAL"
        core_bias = "NEUTRAL"

        for m in metrics_to_eval:
            m_copy = m.model_copy()
            act_num = _parse_num(m_copy.actual)
            fc_num = _parse_num(m_copy.forecast)
            prev_num = _parse_num(m_copy.previous)
            unit_suffix = "" if m_copy.unit == "score" else m_copy.unit

            if act_num is not None and prev_num is not None:
                d_prev = round(act_num - prev_num, 3)
                m_copy.delta_vs_previous = f"{d_prev:+.2f}{unit_suffix}".replace(".00", "")
                if abs(d_prev) < 0.001:
                    m_copy.momentum_direction = "FLAT"
                elif d_prev > 0:
                    m_copy.momentum_direction = "ACCELERATING"
                else:
                    m_copy.momentum_direction = "DECELERATING"
            else:
                m_copy.momentum_direction = m_copy.momentum_direction or "FLAT"

            if act_num is not None and fc_num is not None:
                diff = round(act_num - fc_num, 3)
                m_copy.delta_vs_forecast = f"{diff:+.2f}{unit_suffix}".replace(".00", "")
                prev_note = (
                    f" (vs Previous {m_copy.previous}: {m_copy.momentum_direction})"
                    if m_copy.previous and is_en
                    else (f" (vs Sebelumnya {m_copy.previous}: {m_copy.momentum_direction})" if m_copy.previous else "")
                )
                if abs(diff) < 0.001:
                    m_copy.individual_bias = "NEUTRAL"
                    m_copy.bias_explanation = (
                        f"Actual {m_copy.actual} matched consensus ({m_copy.forecast}){prev_note}."
                        if is_en
                        else f"Aktual {m_copy.actual} sejalan dengan konsensus ({m_copy.forecast}){prev_note}."
                    )
                    neutral_count += 1
                else:
                    is_above = diff > 0
                    if m_copy.higher_is_bullish_usd:
                        bias = "HAWKISH_USD" if is_above else "DOVISH_USD"
                    else:
                        bias = "DOVISH_USD" if is_above else "HAWKISH_USD"

                    m_copy.individual_bias = bias
                    if bias == "HAWKISH_USD":
                        hawkish_count += 1
                        m_copy.bias_explanation = (
                            f"Actual {m_copy.actual} beat consensus {m_copy.forecast}{prev_note}, lifting USD yields and pressuring Gold short term."
                            if is_en
                            else f"Aktual {m_copy.actual} melampaui estimasi {m_copy.forecast}{prev_note}, cenderung mengangkat Dolar AS dan menekan Emas jangka pendek."
                        )
                    else:
                        dovish_count += 1
                        m_copy.bias_explanation = (
                            f"Actual {m_copy.actual} missed consensus {m_copy.forecast}{prev_note}, capping USD strength and supporting Gold."
                            if is_en
                            else f"Aktual {m_copy.actual} melemah dibanding estimasi {m_copy.forecast}{prev_note}, cenderung menahan Dolar AS dan mendukung Emas."
                        )
            else:
                act_str = str(m_copy.actual or "").lower()
                if any(k in act_str for k in ("hawkish", "hike", "higher")):
                    m_copy.individual_bias = "HAWKISH_USD"
                    hawkish_count += 1
                    m_copy.bias_explanation = (
                        f"Restrictive policy tone ({m_copy.actual}) supports the US Dollar."
                        if is_en
                        else f"Nada kebijakan ketat ({m_copy.actual}) mendukung Dolar AS."
                    )
                elif any(k in act_str for k in ("dovish", "cut", "slowdown")):
                    m_copy.individual_bias = "DOVISH_USD"
                    dovish_count += 1
                    m_copy.bias_explanation = (
                        f"Accommodative policy tone ({m_copy.actual}) creates upside room for Gold."
                        if is_en
                        else f"Nada kebijakan longgar ({m_copy.actual}) memberi ruang bagi Emas."
                    )
                else:
                    m_copy.individual_bias = "NEUTRAL"
                    neutral_count += 1
                    m_copy.bias_explanation = (
                        "Aligned within consensus expectations."
                        if is_en
                        else "Selaras dalam rentang ekspektasi konsensus."
                    )

            if m_copy.category == "core" and m_copy.momentum_direction == "DECELERATING":
                decelerating_core_count += 1
            if "unemployment" in m_copy.key.lower() and m_copy.individual_bias == "DOVISH_USD":
                labor_softening = True
            if m_copy.category == "headline" and m_copy.individual_bias != "NEUTRAL":
                headline_bias = m_copy.individual_bias
            if m_copy.category in ("core", "rate") and m_copy.individual_bias != "NEUTRAL":
                core_bias = m_copy.individual_bias

            evaluated.append(m_copy)

        composite_ratio = f"{hawkish_count} Hawkish vs {dovish_count} Dovish"
        if neutral_count > 0:
            composite_ratio += f" ({neutral_count} {'Neutral' if is_en else 'Netral'})"

        spot_px = self._get_live_or_cached_xau_spot()

        # 4-Quadrant Macro Regime Detection (incorporating Stagflation & Previous-Trend Deceleration)
        is_stagflation = (
            (request.catalyst_id.upper() == "NFP" and labor_softening and hawkish_count >= 1)
            or (headline_bias == "HAWKISH_USD" and decelerating_core_count >= 1 and core_bias != "HAWKISH_USD")
        )

        if hawkish_count == 4 and not is_stagflation:
            macro_regime = "TIGHTENING_SHOCK"
            alignment_type = "HARMONIC_ALIGNED"
            headline_trap_risk = "LOW"
            trap_warning = None
            xau_verdict = "🎯 Rekomendasi : STRONG SELL DUMP"
            expected_pips = self._format_spot_calibrated_move(0.9, 1.6, "-", spot_px)
            invalidation_condition = (
                "An H1 close back above the pre-release high invalidates downside pressure."
                if is_en
                else "Penutupan candle H1 menembus kembali ke atas high pra-rilis membatalkan tekanan jual."
            )
            tactical_action = (
                f"All 4 metrics of {template.catalyst_name} ran hot simultaneously, lifting US real yields. Avoid catching falling knives long; enter defensive shorts only if retests reject resistance."
                if is_en
                else f"Keempat metrik {template.catalyst_name} memanas serempak dan menguatkan imbal hasil riil AS. Hindari menangkap pisau jatuh pada sisi beli; eksekusi posisi defensif hanya bila retest gagal menembus resistance."
            )
            institutional_summary = (
                f"Unanimous 4/4 tightening across {template.catalyst_name} raises the opportunity cost of holding non-yielding Gold."
                if is_en
                else f"Pengetatan serempak 4/4 pada {template.catalyst_name} meningkatkan biaya peluang memegang emas tanpa kupon."
            )
        elif dovish_count == 4:
            macro_regime = "DISINFLATION_EASING"
            alignment_type = "HARMONIC_ALIGNED"
            headline_trap_risk = "LOW"
            trap_warning = None
            xau_verdict = "🎯 Rekomendasi : STRONG BUY RALLY"
            expected_pips = self._format_spot_calibrated_move(1.0, 1.8, "+", spot_px)
            invalidation_condition = (
                "An H1 close back below the London session swing low invalidates the upside expansion setup."
                if is_en
                else "Penutupan H1 kembali di bawah swing low sesi London membatalkan skenario ekspansi naik."
            )
            tactical_action = (
                f"All 4 metrics of {template.catalyst_name} cooled together, pressuring US 10Y and DXY. Consider scaling in on intraday support pullbacks after opening 5-minute volatility settles."
                if is_en
                else f"Keempat metrik {template.catalyst_name} mendingin bersamaan, menekan US 10Y dan DXY. Pertimbangkan akumulasi bertahap saat koreksi menguji area support intraday setelah volatilitas 5 menit pertama mereda."
            )
            institutional_summary = (
                f"Broad 4/4 cooling in {template.catalyst_name} eases real-rate expectations and drives inflows into Spot Gold."
                if is_en
                else f"Pelambatan menyeluruh 4/4 pada {template.catalyst_name} melonggarkan ekspektasi suku bunga riil dan mendorong aliran masuk ke Emas Spot."
            )
        elif is_stagflation:
            macro_regime = "STAGFLATION_TRAP"
            alignment_type = "DIVERGENCE_SPLIT"
            headline_trap_risk = "HIGH"
            trap_warning = (
                "STAGFLATION TRAP ALERT (Growth vs Inflation Divergence): Headline appears hot, but labor softening or core deceleration vs previous period encourages safe-haven bullion inflows."
                if is_en
                else "WASPADA JEBAKAN STAGFLASI (Divergensi Pertumbuhan vs Inflasi): Headline terlihat panas, tetapi pelemahan tenaga kerja atau deselerasi komponen inti terhadap periode sebelumnya membuka peluang aliran dana safe haven masuk ke Emas."
            )
            xau_verdict = "🎯 Rekomendasi : BUY"
            expected_pips = self._format_spot_calibrated_move(0.6, 1.2, "+", spot_px)
            invalidation_condition = (
                "Sustained US 10Y yield breakout paired with DXY strength holding beyond 15 minutes post-release invalidates long bias."
                if is_en
                else "Jika yield US 10Y melonjak berkelanjutan dan DXY bertahan menguat melampaui 15 menit pasca rilis, bias beli dibatalkan."
            )
            tactical_action = (
                f"Do not sell Gold blindly on hot {template.catalyst_name} headlines. Wait 15 minutes for bond desks to price cooling core/labor trends before scaling into long exposure."
                if is_en
                else f"Jangan langsung menjual emas hanya karena headline {template.catalyst_name} panas. Tunggu 15 menit pasca rilis untuk memastikan pasar obligasi menyerap pelemahan komponen tenaga kerja/inti sebelum masuk beli bertahap."
            )
            institutional_summary = (
                f"Stagflation signal on {template.catalyst_name}: cost pressure combined with cooling real activity historically supports safe-haven Gold demand."
                if is_en
                else f"Sinyal stagflasi pada {template.catalyst_name}: kombinasi tekanan biaya dan perlambatan sektor riil secara historis menopang Emas sebagai lindung nilai."
            )
        elif (hawkish_count >= 1 and dovish_count >= 1) and (headline_bias != core_bias and headline_bias != "NEUTRAL" and core_bias != "NEUTRAL"):
            macro_regime = "DIVERGENCE_SPLIT"
            alignment_type = "DIVERGENCE_SPLIT"
            headline_trap_risk = "HIGH"
            if headline_bias == "HAWKISH_USD" and core_bias == "DOVISH_USD":
                trap_warning = (
                    "HEADLINE TRAP ALERT (Sell Trap): Headline printed hot while Core cooled. Institutional desks typically fade opening volatility in favor of softer Core trend."
                    if is_en
                    else "WASPADA JEBAKAN HEADLINE (Sell Trap): Angka headline memanas tetapi komponen inti (Core) mendingin. Meja institusi sering menunggu reaksi awal mereda sebelum menilai tren inflasi inti."
                )
                xau_verdict = "🎯 Rekomendasi : TRAP REVERSAL BUY"
                expected_pips = self._format_spot_calibrated_move(0.7, 1.3, "+", spot_px)
                invalidation_condition = (
                    "A clean break below pre-release support backed by rising US 10Y yields invalidates the reversal long."
                    if is_en
                    else "Tembus bersih di bawah support pra-rilis disertai penguatan US 10Y membatalkan skenario pembalikan beli."
                )
                tactical_action = (
                    f"Avoid selling minute-0 spikes on {template.catalyst_name}. Wait for an M15 candle close above demand before considering long entries."
                    if is_en
                    else f"Hindari entry sell pada menit ke-0 rilis {template.catalyst_name}. Tunggu candle M15 tertutup di atas area permintaan sebelum menimbang posisi beli."
                )
                institutional_summary = (
                    f"{template.catalyst_name} divergence: bond desks weight cooling Core inflation more heavily than volatile headline prints."
                    if is_en
                    else f"Divergensi {template.catalyst_name}: pasar obligasi memberi bobot lebih besar pada inflasi inti yang melandai dibanding headline."
                )
            else:
                trap_warning = (
                    "HEADLINE TRAP ALERT (Bull Trap): Headline softened while sticky Core remained hot. Opening Gold bounces stay vulnerable if yields rebound."
                    if is_en
                    else "WASPADA JEBAKAN HEADLINE (Bull Trap): Angka headline melambat namun data inti tetap kaku. Penguatan awal emas rentan tertahan apabila imbal hasil obligasi kembali naik."
                )
                xau_verdict = "🎯 Rekomendasi : TRAP REVERSAL SELL"
                expected_pips = self._format_spot_calibrated_move(0.6, 1.2, "-", spot_px)
                invalidation_condition = (
                    "An H1 close above the opening release high invalidates the fade-short scenario."
                    if is_en
                    else "Penutupan H1 di atas high pembukaan menggugurkan skenario pembalikan turun."
                )
                tactical_action = (
                    f"Avoid chasing early spikes when {template.catalyst_name} headline cools but Core stays sticky. Watch resistance rejection before opening defensive shorts."
                    if is_en
                    else f"Hindari mengejar reli pembukaan saat headline {template.catalyst_name} melambat sementara inti tetap tinggi. Amati penolakan harga pada resistance terdekat sebelum mengambil posisi defensif."
                )
                institutional_summary = (
                    f"Divergence in {template.catalyst_name}: sticky Core persistence limits room for aggressive monetary easing."
                    if is_en
                    else f"Divergensi terdeteksi pada {template.catalyst_name}: kekakuan data inti membatasi ruang pelonggaran moneter."
                )
        elif hawkish_count > dovish_count:
            macro_regime = "TIGHTENING_SHOCK" if hawkish_count >= 3 else "CONSOLIDATION"
            alignment_type = "BALANCED_CONFLICT"
            headline_trap_risk = "MEDIUM"
            trap_warning = (
                "Partial indicators favored USD strength, though broad consensus alignment remains incomplete."
                if is_en
                else "Sebagian indikator menguatkan Dolar AS, namun belum membentuk keselarasan penuh."
            )
            xau_verdict = "🎯 Rekomendasi : HOLD WATCH"
            expected_pips = self._format_spot_calibrated_move(0.3, 0.7, "-", spot_px)
            invalidation_condition = (
                "A decisive breakout outside the London-New York session range signals fresh directional conviction."
                if is_en
                else "Tembus kuat melewati rentang harian London-New York menandai pergeseran tren baru."
            )
            tactical_action = (
                "Split prints create two-way chop. Keep sizing light or wait for confirmed key-level breakouts."
                if is_en
                else "Pecahan data memicu fluktuasi dua arah. Kurangi ukuran posisi atau tunggu penembusan level kunci terkonfirmasi."
            )
            institutional_summary = (
                "Resilience in partial US prints caps Gold upside within a consolidation band."
                if is_en
                else "Ketahanan sebagian data AS menahan laju emas dalam rentang konsolidasi."
            )
        elif dovish_count > hawkish_count:
            macro_regime = "DISINFLATION_EASING" if dovish_count >= 3 else "CONSOLIDATION"
            alignment_type = "BALANCED_CONFLICT"
            headline_trap_risk = "MEDIUM"
            trap_warning = (
                "Selected components cooled, providing modest support for Gold despite mixed DXY flows."
                if is_en
                else "Beberapa komponen melambat, memberi dorongan moderat bagi Emas di tengah tarik-menarik DXY."
            )
            xau_verdict = "🎯 Rekomendasi : BUY"
            expected_pips = self._format_spot_calibrated_move(0.4, 0.8, "+", spot_px)
            invalidation_condition = (
                "Failure to hold above the daily pivot returns price into a neutral consolidation range."
                if is_en
                else "Kegagalan bertahan di atas pivot harian mengembalikan harga ke rentang netral."
            )
            tactical_action = (
                "Look for measured scaling near intraday demand zones with disciplined stop placement."
                if is_en
                else "Pertimbangkan akumulasi bertahap pada area support intraday dengan batas risiko ketat."
            )
            institutional_summary = (
                "Moderate softening across sub-metrics encourages selective institutional accumulation in Spot Gold."
                if is_en
                else "Pelemahan moderat pada beberapa sub-komponen mendukung minat beli terukur pada Spot Gold."
            )
        else:
            macro_regime = "CONSOLIDATION"
            alignment_type = "BALANCED_CONFLICT"
            headline_trap_risk = "MEDIUM"
            trap_warning = (
                "Balanced 2 vs 2 sub-metric composition without directional dominance."
                if is_en
                else "Komposisi data seimbang 2 vs 2 tanpa keunggulan arah."
            )
            xau_verdict = "🎯 Rekomendasi : HOLD WATCH"
            expected_pips = self._format_spot_calibrated_move(0.2, 0.5, "±", spot_px)
            invalidation_condition = (
                "A confirmed breakout beyond the New York session range reactivates directional bias."
                if is_en
                else "Breakout valid di atas/bawah rentang sesi New York mengaktifkan kembali bias searah."
            )
            tactical_action = (
                "Balanced prints drive sideways price action; preserve cash until a cleaner catalyst emerges."
                if is_en
                else "Data imbang menghasilkan pergerakan sideways; pertahankan posisi kas hingga muncul katalis lanjutan."
            )
            institutional_summary = (
                "Balanced macro signals cap directional conviction until the next high-impact print."
                if is_en
                else "Keseimbangan sinyal membatasi tren terarah hingga rilis berikutnya."
            )

        q1_notes = [m.trend_1q_summary for m in evaluated if m.trend_1q_summary]
        y1_notes = [m.trend_1y_summary for m in evaluated if m.trend_1y_summary]
        horizon_bits = []
        if q1_notes:
            horizon_bits.append(q1_notes[0])
        if y1_notes:
            horizon_bits.append(y1_notes[0])
        horizon_summary = (
            (f"Historical baseline: {', '.join(horizon_bits)}." if is_en else f"Acuan historis: {', '.join(horizon_bits)}.")
            if horizon_bits
            else ""
        )

        council_specialists = self._synthesize_council_desks_for_arbitrage(
            catalyst_name=template.catalyst_name,
            macro_regime=macro_regime,
            alignment_type=alignment_type,
            headline_bias=headline_bias,
            core_bias=core_bias,
            hawkish_count=hawkish_count,
            dovish_count=dovish_count,
            expected_pips=expected_pips,
            invalidation_condition=invalidation_condition,
            horizon_summary=horizon_summary,
            is_en=is_en,
        )

        impacted_instruments = self._build_cross_asset_impact_matrix(
            catalyst_name=template.catalyst_name,
            macro_regime=macro_regime,
            alignment_type=alignment_type,
            headline_bias=headline_bias,
            core_bias=core_bias,
            hawkish_count=hawkish_count,
            dovish_count=dovish_count,
            expected_pips=expected_pips,
            is_en=is_en,
        )

        from app.services.hermes import resolve_ai_router
        active_router, _ = resolve_ai_router(domain="xau")

        return ArbitrageEvaluateResponse(
            success=True,
            catalyst_id=template.catalyst_id,
            catalyst_name=template.catalyst_name,
            composite_ratio=composite_ratio,
            hawkish_count=hawkish_count,
            dovish_count=dovish_count,
            neutral_count=neutral_count,
            alignment_type=alignment_type,
            headline_trap_risk=headline_trap_risk,
            trap_warning_detail=trap_warning,
            xau_verdict=xau_verdict,
            expected_pips=expected_pips,
            tactical_action=tactical_action,
            institutional_summary=institutional_summary,
            macro_regime=macro_regime,
            invalidation_condition=invalidation_condition,
            historical_context={
                "spot_xau_usd": spot_px,
                "horizon_summary": horizon_summary or ("Awaiting synced calendar history." if is_en else "Menunggu histori kalender sinkron."),
            },
            evaluated_metrics=evaluated,
            council_specialists=council_specialists,
            impacted_instruments=impacted_instruments,
            router_used=active_router,
            timestamp=datetime.now(timezone.utc),
        )

    async def _gold_team_request(self) -> Tuple[str, str, Dict[str, str], List[ArbitrageEvaluateRequest]]:
        """Collect the data for one team run: (instructions, input, release signatures, evaluation requests)."""
        from app.services.market_data_service import MarketDataService

        intel, bars, templates, news = await asyncio.gather(
            self.get_gold_intelligence(),
            MarketDataService.get_daily_candles_for_indicators("XAU"),
            asyncio.gather(*[self.sync_catalyst_metrics_from_calendar(name) for name in GOLD_TEAM_CATALYSTS]),
            asyncio.gather(*[self.get_arbitrage_news(name, limit=3) for name in GOLD_TEAM_CATALYSTS]),
        )
        requests = [
            ArbitrageEvaluateRequest(catalyst_id=t.catalyst_id, lang="en", metrics=t.metrics) for t in templates if t
        ]
        releases, signatures = [], {}
        for request in requests:
            res = self.evaluate_arbitrage_4_news(request)
            # Metrics without a live print still hold the template's sample figures.
            all_live = all(m.is_live for m in request.metrics)
            signatures[res.catalyst_id] = _release_signature(res)
            releases.append({
                "release": res.catalyst_id,
                "regime": res.macro_regime if all_live else None,
                "hot_vs_soft": res.composite_ratio if all_live else None,
                "headline_trap_risk": res.headline_trap_risk if all_live else None,
                "figures": [
                    {"name": m.name, "actual": m.actual, "forecast": m.forecast, "previous": m.previous}
                    for m in request.metrics if m.is_live
                ],
            })
        headlines = [str(item.get("title") or "")[:120] for items in news for item in items]
        data = {
            "spot_usd": intel.get("price_usd"),
            "change_24h_pct": intel.get("change_24h_pct"),
            "drivers": intel.get("macro_drivers"),
            "trends": intel.get("historical_trends"),
            "technicals": TechnicalIndicatorService.analyze_candles(bars),
            "releases": releases,
            "headlines": list(dict.fromkeys(headlines)),
        }
        return _GOLD_TEAM_INSTRUCTIONS, json.dumps(data, ensure_ascii=False, default=str), signatures, requests

    async def refresh_gold_team(self) -> bool:
        """Scheduled only: run the four gold specialists once and share the result with the website."""
        if not settings.HERMES_TEAM_ENABLED:
            return False
        instructions, input_text, signatures, requests = await self._gold_team_request()
        result = await run_team(
            "gold", instructions, input_text, GOLD_SPECIALISTS, team_slot_key("gold"), is_complete_gold_verdict
        )
        if not result.ok:
            await clear_team_result("gold")
            return False
        result.data["signatures"] = signatures
        await save_team_result("gold", result)
        for request in requests:
            await self.evaluate_arbitrage_4_news_async(request, team_is_new=True)
        return True

    async def evaluate_arbitrage_4_news_async(
        self, request: ArbitrageEvaluateRequest, team_is_new: bool = False
    ) -> ArbitrageEvaluateResponse:
        """Async Gold evaluation integrating RLCalibrationService (GOLD_ANALYSIS), Qdrant 1W/1M RAG, and Hermes."""
        from app.services.rag_knowledge_service import RAGKnowledgeService
        from app.services.rl_calibration_service import RLCalibrationService

        res = self.evaluate_arbitrage_4_news(request)
        quant_score = float(max(15, min(92, 50 + (res.dovish_count - res.hawkish_count) * 11)))

        rl_ctx, qdrant_recaps = await asyncio.gather(
            RLCalibrationService.get_calibration_context(
                scope="GOLD_ANALYSIS",
                asset_or_ticker=f"XAU_{res.catalyst_id}",
                macro_regime=res.macro_regime,
            ),
            RAGKnowledgeService.query_sector_recap_context(
                f"gold commodity {res.catalyst_id} invest hold cash",
                sector="commodity",
                top_k=3,
            ),
            return_exceptions=True,
        )
        cal = (rl_ctx.get("calibration") if isinstance(rl_ctx, dict) else None) or {}
        lessons = (rl_ctx.get("lessons") if isinstance(rl_ctx, dict) else None) or []
        weight = float(cal.get("weight", 0.45))

        team = None if request.is_simulation else await load_team_result("gold")
        if team and team.data["signatures"].get(res.catalyst_id) != _release_signature(res):
            team = None

        hermes_score: Optional[float] = None
        if team:
            lang = "en" if request.lang == "en" else "id"
            view = team.data["catalysts"][res.catalyst_id]
            hermes_score = max(0.0, min(100.0, float(view["hermes_score"])))
            res.agent_team = {
                **team.public_summary(),
                "summary": clean_institutional_markdown(str(team.data[f"summary_{lang}"])),
                "invalidation": clean_institutional_markdown(str(team.data[f"invalidation_{lang}"])),
                "note": clean_institutional_markdown(str(view[f"note_{lang}"])),
            }
        elif not request.is_simulation:
            try:
                from app.services.hermes_service import HermesService
                lessons_txt = "; ".join(str(getattr(l, "distilled_rule", "") or "") for l in lessons[:3])
                recaps_txt = " | ".join(qdrant_recaps[:2]) if isinstance(qdrant_recaps, list) else ""
                prompt = (
                    f"Catalyst:{res.catalyst_name} Regime:{res.macro_regime} Ratio:{res.composite_ratio} "
                    f"QuantScore:{quant_score} Trap:{res.headline_trap_risk}\n"
                    f"Recaps:{recaps_txt}\nLessons:{lessons_txt}\n"
                    'Return JSON ONLY: {"hermes_score":0-100,"note":"1 concise tactical note"}'
                )
                raw = await asyncio.wait_for(
                    HermesService().invoke_agent(
                        [{"role": "system", "content": "Gold (XAU) Quant+Macro advisor. Strict JSON only."}, {"role": "user", "content": prompt}],
                        temperature=0.0,
                        max_tokens=220,
                        timeout_seconds=12.0,
                        router_domain="xau",
                        router_mode="hermes",
                    ),
                    timeout=14.0,
                )
                m_start, m_end = raw.find("{"), raw.rfind("}")
                if m_start != -1 and m_end > m_start:
                    parsed = json.loads(raw[m_start : m_end + 1])
                    if parsed.get("hermes_score") is not None:
                        hermes_score = float(max(0.0, min(100.0, float(parsed["hermes_score"]))))
            except Exception as h_err:
                logger.debug(f"[XAUService] Hermes RL enrichment fallback to quant: {h_err}")

        if hermes_score is not None:
            clamped_h = max(max(0.0, quant_score - 15.0), min(min(100.0, quant_score + 15.0), hermes_score))
            blended_score = round((1.0 - weight) * quant_score + weight * clamped_h, 2)
        else:
            clamped_h = None
            blended_score = round(quant_score, 2)

        spot_px = (res.historical_context or {}).get("spot_xau_usd")
        recorded_tickets = 0
        # Page visits re-read a saved team result; only the job that produced it records tickets.
        records_tickets = not request.is_simulation and (not team or team_is_new)
        if records_tickets and spot_px and float(spot_px) > 0:
            lesson_ids = [int(getattr(l, "id", 0) or 0) for l in lessons[:5] if getattr(l, "id", None)]
            action_tok = res.xau_verdict.split(":")[-1].strip() if ":" in res.xau_verdict else res.xau_verdict
            recorded_tickets = await RLCalibrationService.record_prediction_tickets(
                scope="GOLD_ANALYSIS",
                asset_or_ticker=f"XAU_{res.catalyst_id}",
                benchmark_symbol="XAU",
                macro_regime=res.macro_regime,
                action=action_tok,
                quant_score=quant_score,
                hermes_score=clamped_h,
                blended_score=blended_score,
                applied_weight=weight,
                entry_price=float(spot_px),
                active_lesson_ids=lesson_ids,
                catalyst_summary=res.institutional_summary,
                horizons=("1D", "5D"),
            )

        res.rl_calibration = {
            "scope": "GOLD_ANALYSIS",
            "applied_weight": weight,
            "quant_score": quant_score,
            "hermes_score": clamped_h,
            "blended_score": blended_score,
            "n_eff": int(cal.get("n_eff", 0) or 0),
            "status": cal.get("status", "COLD_START_PRIOR"),
            "recorded_tickets": recorded_tickets,
            "active_lessons_count": len(lessons),
        }
        return res

    def _build_cross_asset_impact_matrix(
        self,
        catalyst_name: str,
        macro_regime: str,
        alignment_type: str,
        headline_bias: str,
        core_bias: str,
        hawkish_count: int,
        dovish_count: int,
        expected_pips: str,
        is_en: bool = False,
    ) -> CrossAssetImpactMatrix:
        """
        Builds scenario-based cross-asset transmission outlook aligned to the evaluated macro regime.
        Moves are explicitly framed as model-calibrated scenario sensitivity bands.
        """
        is_bear_trap_buy = alignment_type == "DIVERGENCE_SPLIT" and headline_bias == "HAWKISH_USD"
        is_bull_trap_sell = alignment_type == "DIVERGENCE_SPLIT" and headline_bias == "DOVISH_USD"
        is_stagflation = macro_regime == "STAGFLATION_TRAP"
        is_tightening = macro_regime == "TIGHTENING_SHOCK" or is_bull_trap_sell or hawkish_count > dovish_count
        is_easing = macro_regime == "DISINFLATION_EASING" or (dovish_count > hawkish_count and not is_bull_trap_sell)

        bullish_items: List[InstrumentImpactItem] = []
        bearish_items: List[InstrumentImpactItem] = []
        neutral_items: List[InstrumentImpactItem] = []

        if is_stagflation or is_bear_trap_buy:
            bullish_items.append(InstrumentImpactItem(
                ticker="XAU/USD",
                name="Spot Gold" if is_en else "Emas Spot Dunia",
                asset_class="Precious Metals",
                bias="BULLISH",
                expected_move="Scenario +0.6% to +1.3%" if is_en else "Skenario +0.6% s/d +1.3%",
                target_pips=expected_pips,
                transmission_reason=(
                    "Inflation pressure paired with cooling labor/core activity lowers expected real yields and strengthens safe-haven bullion demand."
                    if is_en
                    else "Kombinasi tekanan inflasi dengan perlambatan tenaga kerja/inti menurunkan imbal hasil riil ekspektasian dan menguatkan permintaan lindung nilai."
                ),
            ))
            bullish_items.append(InstrumentImpactItem(
                ticker="XAG/USD",
                name="Spot Silver" if is_en else "Perak Spot",
                asset_class="Precious Metals",
                bias="BULLISH",
                expected_move="Scenario +0.9% to +1.8%" if is_en else "Skenario +0.9% s/d +1.8%",
                transmission_reason=(
                    "Silver tracks precious-metals recovery as real-rate tightening pressure subsides."
                    if is_en
                    else "Perak mengikuti pemulihan sentimen logam mulia saat tekanan kenaikan suku bunga riil mereda."
                ),
            ))
            bearish_items.append(InstrumentImpactItem(
                ticker="DXY",
                name="US Dollar Index" if is_en else "Indeks Dolar AS",
                asset_class="Currencies",
                bias="BEARISH",
                expected_move="Scenario -0.3% to -0.7%" if is_en else "Skenario -0.3% s/d -0.7%",
                transmission_reason=(
                    "FX desks fade the initial Dollar spike once weaker Core or labor components are priced."
                    if is_en
                    else "Pasar memudarkan lonjakan awal Dolar setelah menilai komponen inti/tenaga kerja yang melemah."
                ),
            ))
            bearish_items.append(InstrumentImpactItem(
                ticker="US10Y",
                name="US 10Y Treasury Yield" if is_en else "Yield Obligasi AS 10-Tahun",
                asset_class="Bonds",
                bias="BEARISH",
                expected_move="Scenario -4 to -8 bps" if is_en else "Skenario -4 s/d -8 bps",
                transmission_reason=(
                    "Safe-haven Treasury inflows compress 10-year benchmark yields."
                    if is_en
                    else "Permintaan obligasi safe-haven menekan imbal hasil tenor 10 tahun."
                ),
            ))

        elif is_tightening:
            is_strong_shock = macro_regime == "TIGHTENING_SHOCK" and hawkish_count >= 3
            bullish_items.append(InstrumentImpactItem(
                ticker="DXY",
                name="US Dollar Index" if is_en else "Indeks Dolar AS",
                asset_class="Currencies",
                bias="BULLISH",
                expected_move=("Scenario +0.5% to +1.1%" if is_strong_shock else "Scenario +0.2% to +0.6%") if is_en else ("Skenario +0.5% s/d +1.1%" if is_strong_shock else "Skenario +0.2% s/d +0.6%"),
                transmission_reason=(
                    "Hotter Core/composite data reinforces higher-for-longer Federal Reserve rate pricing."
                    if is_en
                    else "Data inti/komposit lebih ketat dari konsensus sehingga memperkuat ekspektasi suku bunga tinggi bertahan lebih lama."
                ),
            ))
            bullish_items.append(InstrumentImpactItem(
                ticker="US10Y",
                name="US 10Y Treasury Yield" if is_en else "Yield Obligasi AS 10-Tahun",
                asset_class="Bonds",
                bias="BULLISH",
                expected_move=("Scenario +6 to +14 bps" if is_strong_shock else "Scenario +3 to +7 bps") if is_en else ("Skenario +6 s/d +14 bps" if is_strong_shock else "Skenario +3 s/d +7 bps"),
                transmission_reason=(
                    "Higher terminal-rate repricing pushes nominal and real yields upward."
                    if is_en
                    else "Kenaikan ekspektasi terminal rate mendorong imbal hasil obligasi nominal dan riil naik."
                ),
            ))
            bearish_items.append(InstrumentImpactItem(
                ticker="XAU/USD",
                name="Spot Gold" if is_en else "Emas Spot Dunia",
                asset_class="Precious Metals",
                bias="BEARISH",
                expected_move=("Scenario -0.9% to -1.6%" if is_strong_shock else "Scenario -0.4% to -0.9%") if is_en else ("Skenario -0.9% s/d -1.6%" if is_strong_shock else "Skenario -0.4% s/d -0.9%"),
                target_pips=expected_pips,
                transmission_reason=(
                    ("Bull Trap divergence with sticky Core inflation increases non-yielding Gold opportunity cost." if is_bull_trap_sell else "Rising real yields increase the opportunity cost of holding non-yielding Gold.")
                    if is_en
                    else ("Jebakan Bull Trap headline dovish dengan komponen inti panas menaikkan biaya peluang memegang emas tanpa kupon." if is_bull_trap_sell else "Kenaikan yield riil memperbesar biaya peluang memegang emas tanpa kupon.")
                ),
            ))
            bearish_items.append(InstrumentImpactItem(
                ticker="XAG/USD",
                name="Spot Silver" if is_en else "Perak Spot",
                asset_class="Precious Metals",
                bias="BEARISH",
                expected_move=("Scenario -1.2% to -2.2%" if is_strong_shock else "Scenario -0.6% to -1.2%") if is_en else ("Skenario -1.2% s/d -2.2%" if is_strong_shock else "Skenario -0.6% s/d -1.2%"),
                transmission_reason=(
                    "Dollar strength weighs on higher-beta precious metals."
                    if is_en
                    else "Penguatan Dolar AS menekan logam mulia ber-beta lebih tinggi."
                ),
            ))
            bearish_items.append(InstrumentImpactItem(
                ticker="SPX",
                name="S&P 500 Index" if is_en else "S&P 500 Wall Street",
                asset_class="Equities",
                bias="BEARISH",
                expected_move=("Scenario -0.6% to -1.4%" if is_strong_shock else "Scenario -0.3% to -0.8%") if is_en else ("Skenario -0.6% s/d -1.4%" if is_strong_shock else "Skenario -0.3% s/d -0.8%"),
                transmission_reason=(
                    "Higher discount rates compress growth equity valuations."
                    if is_en
                    else "Tingkat diskonto lebih tinggi menekan valuasi saham pertumbuhan."
                ),
            ))

        elif is_easing:
            is_strong_easing = macro_regime == "DISINFLATION_EASING" and dovish_count >= 3
            bullish_items.append(InstrumentImpactItem(
                ticker="XAU/USD",
                name="Spot Gold" if is_en else "Emas Spot Dunia",
                asset_class="Precious Metals",
                bias="BULLISH",
                expected_move=("Scenario +1.0% to +1.8%" if is_strong_easing else "Scenario +0.5% to +1.0%") if is_en else ("Skenario +1.0% s/d +1.8%" if is_strong_easing else "Skenario +0.5% s/d +1.0%"),
                target_pips=expected_pips,
                transmission_reason=(
                    "Cooling data lowers US 10Y real yields and encourages institutional Gold accumulation."
                    if is_en
                    else "Pendinginan data menekan yield riil US 10Y dan mengundang akumulasi Emas."
                ),
            ))
            bullish_items.append(InstrumentImpactItem(
                ticker="XAG/USD",
                name="Spot Silver" if is_en else "Perak Spot",
                asset_class="Precious Metals",
                bias="BULLISH",
                expected_move=("Scenario +1.4% to +2.5%" if is_strong_easing else "Scenario +0.7% to +1.4%") if is_en else ("Skenario +1.4% s/d +2.5%" if is_strong_easing else "Skenario +0.7% s/d +1.4%"),
                transmission_reason=(
                    "Broad precious-metals bid lifts Silver as financial conditions ease."
                    if is_en
                    else "Reli logam mulia ikut mengangkat perak seiring pelonggaran kondisi keuangan."
                ),
            ))
            bullish_items.append(InstrumentImpactItem(
                ticker="SPX",
                name="S&P 500 Index" if is_en else "S&P 500 Wall Street",
                asset_class="Equities",
                bias="BULLISH",
                expected_move=("Scenario +0.7% to +1.4%" if is_strong_easing else "Scenario +0.3% to +0.8%") if is_en else ("Skenario +0.7% s/d +1.4%" if is_strong_easing else "Skenario +0.3% s/d +0.8%"),
                transmission_reason=(
                    "Monetary easing expectations lower US equity cost of capital."
                    if is_en
                    else "Ekspektasi pelonggaran moneter menurunkan biaya modal ekuitas AS."
                ),
            ))
            bearish_items.append(InstrumentImpactItem(
                ticker="DXY",
                name="US Dollar Index" if is_en else "Indeks Dolar AS",
                asset_class="Currencies",
                bias="BEARISH",
                expected_move=("Scenario -0.5% to -1.1%" if is_strong_easing else "Scenario -0.2% to -0.6%") if is_en else ("Skenario -0.5% s/d -1.1%" if is_strong_easing else "Skenario -0.2% s/d -0.6%"),
                transmission_reason=(
                    "FX desks reprice the Federal Reserve path toward easier policy."
                    if is_en
                    else "Pasar menyesuaikan proyeksi suku bunga The Fed ke arah lebih longgar."
                ),
            ))
            bearish_items.append(InstrumentImpactItem(
                ticker="US10Y",
                name="US 10Y Treasury Yield" if is_en else "Yield Obligasi AS 10-Tahun",
                asset_class="Bonds",
                bias="BEARISH",
                expected_move=("Scenario -7 to -14 bps" if is_strong_easing else "Scenario -3 to -7 bps") if is_en else ("Skenario -7 s/d -14 bps" if is_strong_easing else "Skenario -3 s/d -7 bps"),
                transmission_reason=(
                    "Demand for US Treasuries rises as inflation concerns subside."
                    if is_en
                    else "Permintaan obligasi pemerintah meningkat seiring meredanya kekhawatiran inflasi."
                ),
            ))

        else:
            neutral_items.append(InstrumentImpactItem(
                ticker="XAU/USD",
                name="Spot Gold" if is_en else "Emas Spot Dunia",
                asset_class="Precious Metals",
                bias="NEUTRAL",
                expected_move="Consolidation ±0.5%" if is_en else "Rentang Konsolidasi ±0.5%",
                target_pips=expected_pips,
                transmission_reason=(
                    "Sub-metrics are evenly balanced; dominant direction awaits New York session liquidity confirmation."
                    if is_en
                    else "Sinyal sub-metrik seimbang sehingga arah dominan menunggu konfirmasi likuiditas sesi New York."
                ),
            ))
            neutral_items.append(InstrumentImpactItem(
                ticker="DXY",
                name="US Dollar Index" if is_en else "Indeks Dolar AS",
                asset_class="Currencies",
                bias="NEUTRAL",
                expected_move="Consolidation ±0.2%" if is_en else "Rentang Konsolidasi ±0.2%",
                transmission_reason=(
                    "FX markets lack a decisive surprise vs consensus expectations."
                    if is_en
                    else "Pasar valas belum mendapat kejutan selisih terhadap konsensus yang cukup kuat."
                ),
            ))

        return CrossAssetImpactMatrix(
            bullish_instruments=bullish_items,
            bearish_instruments=bearish_items,
            neutral_instruments=neutral_items,
            macro_catalyst_context=f"{catalyst_name} ({macro_regime})",
        )


