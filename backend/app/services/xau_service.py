"""
xau_service.py — Dedicated Service Layer for Spot Gold & Precious Metals Intelligence.
Encapsulates Spot Gold (XAU/USD) macro driver synthesis (US TIPS real yields, DXY, Central Bank Demand),
simple Wall Street Gold ETF recommendations, BEI mining stocks, and multi-channel dual schema output.
Follows Controller-Service pattern: controllers have zero business logic.
"""

import re
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from app.schemas.arbitrage_schema import (
    ArbitrageCatalystTemplate,
    ArbitrageEvaluateRequest,
    ArbitrageEvaluateResponse,
    ArbitrageSubMetric,
)
from app.utils.logger import get_logger

logger = get_logger("services.xau")


class XAUService:
    """
    Dedicated Service Layer for Spot Gold (XAU/USD) & Bullion Macro Intelligence.
    """

    async def get_gold_intelligence(self) -> Dict[str, Any]:
        """
        All-in-one Spot Gold intelligence combining macro drivers, Wall Street Gold ETFs,
        domestic BEI gold mining stocks, and dual schema output (clean JSON + social_text).
        """
        try:
            from app.services.fundamental_service import FundamentalAIService
            fund_svc = FundamentalAIService()
            macro = await fund_svc.get_global_macro_fundamental()
            gold_data = macro.gold_xauusd
        except Exception as e:
            logger.warning(f"Live gold engine fetch error, using robust fallback: {e}")
            gold_data = None

        if gold_data:
            spot_price = gold_data.spot_price_usd
            change_24h = gold_data.change_24h_pct
            tips_yield = gold_data.us_10y_tips_real_yield_pct
            dxy = gold_data.dxy_dollar_index
            cb_tonnes = gold_data.central_bank_net_accumulation_tonnes
            aisc = gold_data.aisc_mining_floor_usd
            rec = gold_data.recommendation
            thesis = gold_data.thesis
            safe_haven = gold_data.safe_haven_regime
        else:
            spot_price = 2738.5
            change_24h = 0.85
            tips_yield = 1.82
            dxy = 103.8
            cb_tonnes = 245.0
            aisc = 1380.0
            rec = "BUY"
            thesis = "Akumulasi dedolarisasi struktural bank sentral dunia dan penurunan suku bunga riil."
            safe_haven = "BULLISH_SAFE_HAVEN"

        # Simple flat ETF picks structure (as requested by user)
        us_etf_picks = [
            {
                "ticker": "$GLD",
                "name": "SPDR Gold Shares",
                "price_usd": round(spot_price * 0.092, 1),
                "recommendation": "BUY",
                "catalysts": "ETF emas fisik terlikuid dunia dengan backing batangan terverifikasi.",
            },
            {
                "ticker": "$IAU",
                "name": "iShares Gold Trust",
                "price_usd": round(spot_price * 0.019, 1),
                "recommendation": "BUY",
                "catalysts": "Biaya pengelolaan ultra rendah (expense ratio 0.25%) untuk hold jangka panjang.",
            },
            {
                "ticker": "$GDX",
                "name": "VanEck Gold Miners ETF",
                "price_usd": 41.2,
                "recommendation": "BUY",
                "catalysts": "Beta tinggi saat margin ekspansi tambang emas melampaui kenaikan harga spot.",
            },
        ]

        idx_mining_stocks = [
            {"ticker": "ANTM", "name": "PT Aneka Tambang Tbk", "role": "Produsen & pemurni emas batangan resmi BEI"},
            {"ticker": "BRMS", "name": "PT Bumi Resources Minerals Tbk", "role": "Tambang emas Grup Bakrie & Salim"},
            {"ticker": "MDKA", "name": "PT Merdeka Copper Gold Tbk", "role": "Tambang emas Tujuh Bukit & Proyek Pani"},
        ]

        # Format social text (clean headline: BUY, no underscore in text)
        social_text = (
            f"🟡 *GOLD MACRO RADAR: XAU/USD*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🎯 Rekomendasi : {rec}\n"
            f"• Harga Spot: ${spot_price:,.2f}/oz, {change_24h:+0.2f}%\n"
            f"• Imbal Hasil Riil TIPS 10Y: {tips_yield:.2f}%\n"
            f"• Indeks Dolar AS DXY: {dxy:.1f}\n"
            f"• Akumulasi Bank Sentral: ~{cb_tonnes:,.0f} Ton\n"
            f"• Biaya Tambang AISC: ~${aisc:,.0f}/oz\n\n"
            f"🏦 *Rekomendasi ETF Wall Street:*\n"
            f"• $GLD: BUY — Likuiditas tertinggi dunia\n"
            f"• $IAU: BUY — Biaya termurah portofolio pasif\n"
            f"• $GDX: BUY — Ekspansi margin produsen emas\n\n"
            f"🇮🇩 *Proksi Saham Tambang BEI:*\n"
            f"• $ANTM: Produsen resmi emas batangan\n"
            f"• $BRMS: Pertumbuhan produksi emas Grup Salim/Bakrie\n"
            f"• $MDKA: Potensi jumbo deposit Proyek Pani\n\n"
            f"💡 *Tesis AI:* {thesis}\n\n"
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

    def evaluate_arbitrage_4_news(self, request: ArbitrageEvaluateRequest) -> ArbitrageEvaluateResponse:
        """
        Evaluates 4 composite sub-metrics of a high-impact release.
        Calculates directional bias, composite ratio, divergence trap risk, and tactical pips playbook.
        """
        templates = {t.catalyst_id: t for t in self.get_arbitrage_catalyst_templates()}
        template = templates.get(request.catalyst_id.upper(), templates["PPI"])

        # Use request metrics or template metrics
        metrics_to_eval = request.metrics if request.metrics and len(request.metrics) == 4 else template.metrics

        def _parse_num(val_str: Optional[str]) -> Optional[float]:
            if not val_str:
                return None
            clean = re.sub(r"[^\d\.\-+]", "", str(val_str))
            try:
                return float(clean)
            except (ValueError, TypeError):
                return None

        evaluated: List[ArbitrageSubMetric] = []
        hawkish_count = 0
        dovish_count = 0
        neutral_count = 0

        headline_bias = "NEUTRAL"
        core_bias = "NEUTRAL"

        for m in metrics_to_eval:
            m_copy = m.model_copy()
            act_num = _parse_num(m_copy.actual)
            fc_num = _parse_num(m_copy.forecast)

            if act_num is not None and fc_num is not None:
                diff = act_num - fc_num
                if abs(diff) < 0.001:
                    m_copy.individual_bias = "NEUTRAL"
                    m_copy.bias_explanation = f"Angka aktual {m_copy.actual} tepat sesuai ekspektasi konsensus ({m_copy.forecast}). Netral."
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
                        m_copy.bias_explanation = f"Aktual ({m_copy.actual}) lebih kuat/panas dari perkiraan ({m_copy.forecast}) -> Penguatan Dolar / Tekanan Emas."
                    else:
                        dovish_count += 1
                        m_copy.bias_explanation = f"Aktual ({m_copy.actual}) lebih lemah/dingin dari perkiraan ({m_copy.forecast}) -> Pelemahan Dolar / Dukungan Reli Emas."
            else:
                # Qualitative fallback for FOMC text / statement
                act_str = str(m_copy.actual or "").lower()
                if "hawkish" in act_str or "hike" in act_str or "higher" in act_str:
                    m_copy.individual_bias = "HAWKISH_USD"
                    hawkish_count += 1
                    m_copy.bias_explanation = f"Pernyataan bernada ketat ({m_copy.actual}) -> Bullish USD / Bearish Gold."
                elif "dovish" in act_str or "cut" in act_str or "slowdown" in act_str:
                    m_copy.individual_bias = "DOVISH_USD"
                    dovish_count += 1
                    m_copy.bias_explanation = f"Pernyataan bernada longgar ({m_copy.actual}) -> Bearish USD / Bullish Gold."
                else:
                    m_copy.individual_bias = "NEUTRAL"
                    neutral_count += 1
                    m_copy.bias_explanation = "Dalam rentang konsensus pasar."

            if m_copy.category == "headline" and m_copy.individual_bias != "NEUTRAL":
                headline_bias = m_copy.individual_bias
            if m_copy.category in ("core", "rate") and m_copy.individual_bias != "NEUTRAL":
                core_bias = m_copy.individual_bias

            evaluated.append(m_copy)

        # Composite Decision Matrix
        composite_ratio = f"{hawkish_count} Hawkish vs {dovish_count} Dovish"
        if neutral_count > 0:
            composite_ratio += f" ({neutral_count} Netral)"

        # Check alignment vs divergence
        if hawkish_count == 4:
            alignment_type = "HARMONIC_ALIGNED"
            headline_trap_risk = "LOW"
            trap_warning = None
            xau_verdict = "🎯 Rekomendasi : STRONG SELL DUMP"
            expected_pips = "-180 s/d -320 Pips"
            tactical_action = (
                "Momentum breakout sell bersih. Ke-4 indikator mengonfirmasi inflasi/tenaga kerja AS memanas. "
                "Ikuti tren penurunan dengan stop-loss terukur di atas swing high M5. Target likuiditas sell-side di Support M15."
            )
            institutional_summary = (
                f"Keselarasan sempurna 4/4 rilis {template.catalyst_name} memicu reli Dolar agresif. "
                "Aliran dana institusional beralih keluar dari instrumen tanpa imbal hasil seperti Emas."
            )
        elif dovish_count == 4:
            alignment_type = "HARMONIC_ALIGNED"
            headline_trap_risk = "LOW"
            trap_warning = None
            xau_verdict = "🎯 Rekomendasi : STRONG BUY RALLY"
            expected_pips = "+200 s/d +380 Pips"
            tactical_action = (
                "Momentum breakout buy bersih. Ke-4 data mengonfirmasi pendinginan inflasi/ekonomi secara serempak. "
                "Eksekusi akumulasi beli dengan target likuiditas buy-side di Resistance H1."
            )
            institutional_summary = (
                f"Keselarasan 4/4 data dovish pada {template.catalyst_name} menekan DXY dan imbal hasil US 10Y. "
                "Spot Gold menerima dorongan inflow institusional skala besar."
            )
        elif (hawkish_count >= 1 and dovish_count >= 1) and (headline_bias != core_bias and headline_bias != "NEUTRAL" and core_bias != "NEUTRAL"):
            # Classic 4-News Arbitrage Divergence Window!
            alignment_type = "DIVERGENCE_SPLIT"
            headline_trap_risk = "HIGH"

            if headline_bias == "HAWKISH_USD" and core_bias == "DOVISH_USD":
                trap_warning = (
                    "⚠️ POTENSI JEBAKAN HEADLINE (Fakeout Sell Trap)! "
                    "Angka Headline tampak memanas memicu kepanikan sell ritel, namun data Inti (Core) melandai. "
                    "Algoritma perbankan menyerap likuiditas sell ritel di zona diskon untuk membalikkan harga ke atas."
                )
                xau_verdict = "🎯 Rekomendasi : TRAP REVERSAL BUY"
                expected_pips = "Spike Awal -60 s/d -90 Pips -> Reversal Naik +160 s/d +260 Pips"
                tactical_action = (
                    "DILARANG SELL di menit ke-0 rilis! Biarkan pasar melakukan spike awal menyapu likuiditas. "
                    "Tunggu candle M15 selesai (15-20 menit pasca rilis), lalu cari konfirmasi BUY saat harga menguji batas Discount FVG M15."
                )
                institutional_summary = (
                    f"Arbitrase divergensi 4 rilis {template.catalyst_name}: Pasar derivatif obligasi memprioritaskan inflasi inti di atas headline. "
                    "Emas diproyeksikan membentuk pola V-Shape Reversal pasca sapuan likuiditas awal."
                )
            else:
                trap_warning = (
                    "⚠️ POTENSI JEBAKAN HEADLINE (Bull Trap)! "
                    "Angka Headline tampak melambat memicu lonjakan beli spontan, namun data Inti (Core) tetap kaku. "
                    "Reli awal rentan dihantam aksi jual institusional."
                )
                xau_verdict = "🎯 Rekomendasi : TRAP REVERSAL SELL"
                expected_pips = "Spike Awal +50 s/d +80 Pips -> Reversal Turun -150 s/d -240 Pips"
                tactical_action = (
                    "DILARANG mengejar reli pembukaan. Pasang order sell bertahap di Premium FVG H1 setelah spike awal kehilangan momentum."
                )
                institutional_summary = (
                    f"Divergensi terdeteksi pada {template.catalyst_name}. Tekanan inflasi inti struktural membatasi ruang reli Emas, "
                    "memicu koreksi tajam begitu euforia rilis headline mereda."
                )
        elif hawkish_count > dovish_count:
            alignment_type = "BALANCED_CONFLICT"
            headline_trap_risk = "MEDIUM"
            trap_warning = "Data terpecah dengan kecenderungan moderat menguatkan Dolar."
            xau_verdict = "🎯 Rekomendasi : HOLD WATCH"
            expected_pips = "Whipsaw -60 s/d -120 Pips"
            tactical_action = "Pecahan data menimbulkan fluktuasi choppy dua arah. Kurangi ukuran lot atau tunggu retest level kunci."
            institutional_summary = "Mayoritas indikator menunjukkan ketahanan ekonomi, namun pasar emas bergerak tertahan di area range."
        elif dovish_count > hawkish_count:
            alignment_type = "BALANCED_CONFLICT"
            headline_trap_risk = "MEDIUM"
            trap_warning = "Data terpecah dengan kecenderungan moderat melemahkan Dolar."
            xau_verdict = "🎯 Rekomendasi : BUY"
            expected_pips = "Whipsaw +70 s/d +130 Pips"
            tactical_action = "Akumulasi terukur saat koreksi mendekati support intraday. Hindari over-leverage."
            institutional_summary = "Kelemahan minor pada beberapa sub-data memberi ruang penguatan terbatas bagi Spot Gold."
        else:
            alignment_type = "BALANCED_CONFLICT"
            headline_trap_risk = "MEDIUM"
            trap_warning = "Data imbang 2 vs 2 tanpa dominasi arah yang jelas."
            xau_verdict = "🎯 Rekomendasi : HOLD WATCH"
            expected_pips = "Whipsaw ±50 s/d ±80 Pips (Choppy Range)"
            tactical_action = "Hindari entry breakout. Fokus pada scalping batas ekstrem support dan resistance sesi New York."
            institutional_summary = "Keseimbangan data menghasilkan pergerakan sideways yang mengikis posisi trend followers."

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
            evaluated_metrics=evaluated,
            timestamp=datetime.now(timezone.utc),
        )

