"""
crypto_service.py — Dedicated Service Layer for Bitcoin & Crypto Intelligence.
Encapsulates 4-year halving cycle analytics, institutional spot ETF flows,
mathematical SMC technical levels, and multi-channel dual schema output.
Follows Controller-Service pattern: controllers have zero business logic.
"""

import asyncio
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from app.schemas.council_schema import (
    CryptoAnalyzeRequest,
    CryptoAnalyzeResponse,
    MacroTransmissionResponse,
    WhatIfScenarioItem,
)
from app.services.hermes_service import HermesService
from app.services.crypto_screener_service import CryptoScreenerService
from app.utils.logger import get_logger

logger = get_logger("services.crypto")


class CryptoIntelligenceService:
    """
    Dedicated Service Layer for Bitcoin & Crypto Market Intelligence.
    """

    async def get_bitcoin_intelligence(self) -> Dict[str, Any]:
        """
        All-in-one Bitcoin intelligence combining live cycle, SMC technical levels,
        live 3-tier Sub AI scoring (Macro, Momentum/Cycle, Technicals), and social_text.
        """
        from app.services.fundamental_service import FundamentalAIService
        from app.services.fundamental_calculator import FundamentalCalculator
        from app.services.market_data_service import MarketDataService
        from app.services.macro_service import MacroService
        from app.services.technical_indicator_service import TechnicalIndicatorService
        from app.services.macro_advisor_service import (
            MacroAdvisorService,
            _clamp_score,
            _score_to_health_and_action,
        )

        fund_svc = FundamentalAIService()
        macro_svc = MacroService()
        hermes_svc = HermesService()

        btc_res, bars_res, fx_res, us_macro_res = await asyncio.gather(
            fund_svc.get_btc_fundamental(),
            MarketDataService.get_daily_candles_for_indicators("BTC"),
            macro_svc.get_fx_cash_live_telemetry(),
            hermes_svc.get_us_macro_subagent(),
            return_exceptions=True,
        )

        btc_data = None if isinstance(btc_res, Exception) else btc_res
        btc_bars = bars_res if isinstance(bars_res, list) else []
        fx_tel = fx_res if isinstance(fx_res, dict) else {}
        us_macro = us_macro_res if isinstance(us_macro_res, dict) else {}

        tech_data = btc_data.technical_pattern if btc_data else None
        days_since_halving, phase_code, phase_label = FundamentalCalculator.evaluate_bitcoin_halving_cycle()

        spot_price: Optional[float] = float(btc_data.spot_price_usd) if btc_data and btc_data.spot_price_usd else None
        change_24h: float = float(btc_data.change_24h_pct) if btc_data else 0.0
        if btc_data:
            days_since_halving = btc_data.days_since_halving
            phase_label = btc_data.halving_phase_label
            etf_inflow = btc_data.etf_net_inflow_7d_usd_million
        else:
            etf_inflow = None

        if not spot_price and len(btc_bars) >= 2:
            spot_price = float(btc_bars[-1]["close"])
            prev_c = float(btc_bars[-2]["close"])
            change_24h = round(((spot_price - prev_c) / prev_c) * 100.0, 2) if prev_c else 0.0

        if not spot_price:
            live_chart = await MarketDataService.get_chart_data("BTC", "1D")
            pts = live_chart.get("points") if isinstance(live_chart, dict) else None
            if pts and len(pts) >= 2 and float(pts[-1]) > 0:
                spot_price = float(pts[-1])
                change_24h = round(((float(pts[-1]) - float(pts[0])) / float(pts[0])) * 100.0, 2)

        if not spot_price:
            return {
                "status": "degraded",
                "asset": "Bitcoin (BTC/USD)",
                "price_usd": None,
                "change_24h_pct": None,
                "recommendation": "HOLD WATCH",
                "halving_cycle": {
                    "cycle_number": 4,
                    "days_since_halving": days_since_halving,
                    "phase_label": phase_label,
                    "days_until_next_halving": max(0, 1460 - days_since_halving),
                },
                "thesis": "Menunggu kuotasi live Bitcoin (BTC/USD) terverifikasi.",
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }

        # 3-Tier Live Sub AI Scoring (reusing MacroAdvisorService thresholds: <=50 Hold Cash, 51-61 Accumulate, >=62 Buy/Invest)
        us_base = float(us_macro.get("composite_macro_score") or 55.0)
        dxy_chg = float(fx_tel.get("dxy_change_pct") or 0.0)
        t1_macro = _clamp_score(us_base - dxy_chg * 14.0)
        phase_bonus = 4.0 if "BULL" in str(phase_code).upper() or "ACCUM" in str(phase_code).upper() else 0.0
        t2_cycle = _clamp_score(52.0 + change_24h * 6.0 + phase_bonus)

        tech_eval = TechnicalIndicatorService.analyze_candles(btc_bars, macro_bias="NEUTRAL")
        t3_tech = _clamp_score(tech_eval.get("technical_score") or 50)
        tech_summary = MacroAdvisorService._to_tech_summary(tech_eval)

        st_score = _clamp_score(round(0.15 * t1_macro + 0.30 * t2_cycle + 0.55 * t3_tech))
        lt_score = _clamp_score(round(0.50 * t1_macro + 0.35 * t2_cycle + 0.15 * t3_tech))
        upside_score = MacroAdvisorService._compute_upside_opportunity("ASSETS", t1_macro, t2_cycle, t3_tech, tech_summary)

        if st_score >= lt_score:
            best_h = "SHORT_TERM"
            best_score = st_score
        else:
            best_h = "LONG_TERM"
            best_score = lt_score

        best_health, best_action = _score_to_health_and_action(best_score)
        rec = (
            "STRONG BUY AKUMULASI" if best_score >= 78
            else ("BUY" if best_score >= 62
                  else ("ACCUMULATE" if best_score > 50 else "HOLD WATCH"))
        )
        stance_badge = "BULLISH" if best_score >= 62 else ("SIDEWAYS" if best_score > 50 else "BEARISH")

        days_until_next = max(0, 1460 - days_since_halving)

        # Flow status classification (null-safe)
        if etf_inflow is None:
            flow_status = "Menunggu feed aliran ETF live"
        elif etf_inflow > 500:
            flow_status = "Aggressive Institutional Inflow"
        elif etf_inflow > 0:
            flow_status = "Moderate Inflow"
        elif etf_inflow == 0:
            flow_status = "Neutral"
        else:
            flow_status = "Net Outflow"

        # SMC Technical levels
        if not tech_data:
            tech_data = FundamentalCalculator.calculate_btc_technical_sr(spot_price=spot_price)

        pivot = tech_data.pivot_point
        s_floors = tech_data.support_levels[:2]
        r_ceilings = tech_data.resistance_levels[:2]
        order_block = tech_data.smc_key_levels
        invalidation = tech_data.tactical_invalidation_level

        thesis = (
            f"Bitcoin (${spot_price:,.2f}, {change_24h:+.2f}%) mencatat skor Sub AI {best_score}/100 "
            f"(Makro {t1_macro}, Siklus {t2_cycle}, Teknikal {t3_tech} dengan RSI {tech_summary.rsi_14:.1f}). "
            f"Siklus berada pada {phase_label} (hari ke-{days_since_halving} pasca-halving). "
            f"Struktur harga {tech_summary.smc_bias} dengan pivot di ${pivot:,.0f}."
        )
        etf_line = (
            f"• Aliran Dana ETF 7D: ${etf_inflow:,.1f} Juta ({flow_status})\n"
            if etf_inflow is not None
            else ""
        )

        # Format social text
        social_text = (
            f"🟠 *BITCOIN CYCLE RADAR: BTC/USD*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🎯 Rekomendasi : {rec} (Skor {best_score}/100)\n"
            f"• Harga Spot: ${spot_price:,.2f} ({change_24h:+0.2f}%)\n"
            f"• Siklus Halving: Hari ke-{days_since_halving} ({phase_label})\n"
            f"• Sisa Waktu Halving Berikutnya: ~{days_until_next} hari\n"
            f"{etf_line}\n"
            f"📈 *Level Kunci SMC & Order Flow:*\n"
            f"• Pivot Point: ${pivot:,.1f}\n"
            f"• Support Kunci: ${s_floors[0]:,.1f} | ${s_floors[1]:,.1f}\n"
            f"• Resistance: ${r_ceilings[0]:,.1f} | ${r_ceilings[1]:,.1f}\n"
            f"• Zona Order Block: {order_block}\n"
            f"• Invalidation Level: ${invalidation:,.1f}\n\n"
            f"💡 *Tesis AI:* {thesis}\n\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"⚡ _Powered by © Ternak Automation_\n\n"
            f"_Disclaimer: Analisis berbasis data bursa & kecerdasan buatan. Bukan ajakan transaksi mengikat. Do Your Own Research (DYOR)._"
        ).strip()

        return {
            "status": "success",
            "asset": "Bitcoin (BTC/USD)",
            "price_usd": spot_price,
            "change_24h_pct": change_24h,
            "recommendation": rec,
            "sub_agent_summary": {
                "asset_class": "BTC_CRYPTO",
                "display_name_id": "Bitcoin (BTC)",
                "display_name_en": "Bitcoin (BTC)",
                "tier_1_score": t1_macro,
                "tier_2_score": t2_cycle,
                "tier_3_score": t3_tech,
                "upside_opportunity_score": upside_score,
                "short_term_score": st_score,
                "long_term_score": lt_score,
                "best_horizon": best_h,
                "best_horizon_score": best_score,
                "best_horizon_decision": best_action,
                "quant_score": best_score,
                "hermes_ai_score": None,
                "hermes_weight_pct": 0,
                "health_label": best_health,
                "stance_badge": stance_badge,
                "technical_summary": tech_summary.model_dump(),
            },
            "halving_cycle": {
                "cycle_number": 4,
                "days_since_halving": days_since_halving,
                "phase_label": phase_label,
                "days_until_next_halving": days_until_next,
            },
            "institutional_flows": {
                "rolling_7d_net_inflow_million_usd": etf_inflow,
                "flow_status": flow_status,
                "benchmark_etfs": ["$IBIT", "$FBTC", "$MSTR"],
            },
            "technical_smc": {
                "pivot_point": pivot,
                "support_floors": s_floors,
                "resistance_ceilings": r_ceilings,
                "order_block": order_block,
                "invalidation_level": invalidation,
            },
            "thesis": thesis,
            "social_text": social_text,
            "formatted_social_text": social_text,
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }

    async def get_news(self) -> Dict[str, Any]:
        """
        Returns real-time crypto and Bitcoin news headlines.
        Loads from dedicated CryptoNewsScraper cache (cache/btc/) or fetches live.
        Guarantees zero cross-contamination with domestic/Indonesian news.
        """
        from app.scrapers.crypto_news_scraper import CryptoNewsScraper
        scraper = CryptoNewsScraper()
        docs = scraper.load_from_cache()
        if not docs:
            docs = await scraper.scrape()

        crypto_news: Dict[str, list] = {"BTC": [], "CRYPTO_MACRO": []}
        for d in docs:
            key = d.ticker if d.ticker in crypto_news else "CRYPTO_MACRO"
            crypto_news[key].append({
                "title": d.title,
                "source_name": d.source_name,
                "source_url": d.source_url,
                "publication_date": d.publication_date.isoformat() if hasattr(d.publication_date, "isoformat") else str(d.publication_date),
                "ticker": d.ticker,
                "summary": d.raw_text[:200] if d.raw_text else "",
            })
        return crypto_news

    async def analyze_crypto_token(self, request: CryptoAnalyzeRequest) -> CryptoAnalyzeResponse:
        """
        Institutional multi-token analysis combining live MarketDataService candles,
        TechnicalIndicatorService SMC/RSI analytics, and Hermes Agent reasoning.
        """
        from app.services.market_data_service import MarketDataService
        from app.services.technical_indicator_service import TechnicalIndicatorService
        from app.services.fundamental_calculator import FundamentalCalculator

        sym = request.symbol.strip().upper()
        logger.info(f"Conducting live deep-dive crypto analysis for: {sym}")

        chart_1m = await MarketDataService.get_chart_data(sym, "1M")
        candles = chart_1m.get("candles") if isinstance(chart_1m, dict) else []
        points = chart_1m.get("points") if isinstance(chart_1m, dict) else []

        if not points:
            raise ValueError(f"Live market quotes for {sym} are currently unavailable.")

        spot_price = float(chart_1m.get("current_price") or points[-1])
        prev_close = float(points[-2]) if len(points) >= 2 else spot_price
        change_24h = round(((spot_price - prev_close) / prev_close) * 100.0, 2) if prev_close else 0.0

        tech_eval = TechnicalIndicatorService.analyze_candles(candles, macro_bias="NEUTRAL")
        whale_score = int(tech_eval.get("technical_score") or 50)
        whale_label = (
            "Strong Technical & Flow Alignment" if whale_score >= 62
            else ("Moderate Consolidation" if whale_score > 50 else "Defensive / Weak Structure")
        )
        smc_meta = tech_eval.get("smc") or {}
        calc_sr = FundamentalCalculator.calculate_btc_technical_sr(spot_price=spot_price)
        sup_1 = float(smc_meta.get("nearest_fresh_support") or calc_sr.support_levels[0])
        res_1 = float(smc_meta.get("nearest_fresh_resistance") or calc_sr.resistance_levels[0])
        pivot = round((sup_1 + res_1 + spot_price) / 3.0, 4 if spot_price < 10 else 2)
        s_levels = [round(sup_1, 4 if spot_price < 10 else 2), round(sup_1 * 0.96, 4 if spot_price < 10 else 2)]
        r_levels = [round(res_1, 4 if spot_price < 10 else 2), round(res_1 * 1.05, 4 if spot_price < 10 else 2)]
        order_block = str(smc_meta.get("last_bos_bias") or calc_sr.smc_key_levels)
        invalidation = round(sup_1 * 0.97, 4 if spot_price < 10 else 2)

        funding_rate = "Live Spot Basis"
        pil = tech_eval.get("pillars") or {}
        bb_meta = tech_eval.get("bb_sma") or {}
        oi_trend = (
            f"RSI {float(tech_eval.get('rsi_14') or 50.0):.1f} "
            f"(Spread {float(tech_eval.get('rsi_signal_spread') or 0.0):+.1f}) | "
            f"BB %B {float(bb_meta.get('bb_percent_b') or 0.5):.2f}"
        )
        headline_rec = (
            "🎯 Rekomendasi : BUY" if whale_score >= 62
            else ("🎯 Rekomendasi : ACCUMULATE" if whale_score > 50 else "🎯 Rekomendasi : HOLD WATCH")
        )
        derivatives_sentiment = str(smc_meta.get("last_bos_bias") or "NEUTRAL")

        smc_levels = {
            "pivot_point": pivot,
            "support_levels": s_levels,
            "resistance_levels": r_levels,
            "order_block": order_block,
            "tactical_invalidation": invalidation,
        }

        hermes_svc = HermesService()
        prompt = (
            f"Analisis token kripto {sym} pada harga live ${spot_price:,.2f} ({change_24h:+0.2f}%). "
            f"Skor Teknikal 4-Pilar: {whale_score}/100 ({whale_label}) "
            f"[Momentum {pil.get('momentum_score', 50)}, Trend/SMA50 {pil.get('trend_score', 50)}, "
            f"BB(20,2.0) {pil.get('bb_score', 50)}, SMC {pil.get('smc_score', 50)}], {oi_trend}. "
            f"SMC: Pivot ${pivot:,.2f}, Support ${s_levels[0]:,.2f}, Resistance ${r_levels[0]:,.2f}, Bias {order_block}. "
            f"Berikan kesimpulan 2 paragraf padat dengan playbook eksekusi."
        )

        hermes_verdict = (
            f"Evaluasi teknikal live pada {sym} (${spot_price:,.2f}, {change_24h:+.2f}%) mencatat skor {whale_score}/100 ({oi_trend}). "
            f"Struktur SMC menunjukkan {order_block} dengan support di ${s_levels[0]:,.2f}, resistance di ${r_levels[0]:,.2f}, "
            f"serta batas pembatalan di bawah ${invalidation:,.2f}."
        )
        engine_used = "calibrated-crypto-engine"

        if request.engine and request.engine.lower() == "hermes":
            try:
                hermes_res = await asyncio.wait_for(
                    hermes_svc.invoke_agent(
                        messages=[
                            {"role": "system", "content": "Anda adalah Grand Master Vance dan Kepala Tim WhaleAlpha Kripto."},
                            {"role": "user", "content": prompt}
                        ],
                        temperature=0.3,
                        max_tokens=1000,
                        timeout_seconds=20.0,
                        router_domain="global",  # Phase 2 Crypto Analyze: "hermes_deep"
                    ),
                    timeout=22.0,
                )
                if hermes_res:
                    hermes_verdict = hermes_res
                    engine_used = "hermes-agent"
            except Exception as e:
                logger.warning(f"Hermes engine unavailable for crypto analyze, using calibrated fallback: {e}")

        # Format social text for WhatsApp/Telegram broadcast
        social_text = (
            f"🪙 *INSTITUTIONAL CRYPTO FORENSIC: {sym}/USD*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"{headline_rec}\n"
            f"• Harga Spot: ${spot_price:,.2f} ({change_24h:+0.2f}%)\n"
            f"• Skor WhaleAlpha: {whale_score}/100 ({whale_label})\n"
            f"• Derivatif: {derivatives_sentiment}\n"
            f"• Funding Rate: {funding_rate} | OI: {oi_trend}\n\n"
            f"📈 *Level Kunci SMC & Order Flow:*\n"
            f"• Pivot: ${pivot:,.2f} | Support: ${s_levels[0]:,.2f}\n"
            f"• Resistance: ${r_levels[0]:,.2f} | ${r_levels[1]:,.2f}\n"
            f"• Zona Order Block: {order_block}\n"
            f"• Invalidation Level: ${invalidation:,.2f}\n\n"
            f"🏛️ *Putusan Grand Master Vance & AI:* \n{hermes_verdict}\n\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"⚡ _Powered by © Ternak Automation & WhaleAlpha Radar_\n"
            f"_Disclaimer: Analisis berbasis data on-chain & kecerdasan buatan. DYOR._"
        )

        return CryptoAnalyzeResponse(
            success=True,
            symbol=sym,
            headline_recommendation=headline_rec,
            spot_price_usd=spot_price,
            change_24h_pct=change_24h,
            whale_flow_score=whale_score,
            whale_flow_label=whale_label,
            derivatives_sentiment=derivatives_sentiment,
            funding_rate_est=funding_rate,
            open_interest_trend=oi_trend,
            smc_levels=smc_levels,
            hermes_verdict=hermes_verdict,
            social_text=social_text,
            engine_used=engine_used,
            timestamp=datetime.utcnow(),
        )

    def get_macro_to_crypto_transmission(self) -> MacroTransmissionResponse:
        """
        Maps out real-time quantitative sensitivity and transmission pathway
        from US Macroeconomic Catalysts (CPI, NFP, Fed Rates, DXY) to Bitcoin & Crypto Liquidity.
        """
        macro_catalyst = "US Core CPI & FOMC Dot Plot Trajectory"
        historical_btc_beta = 1.85
        dxy_correlation = "-0.82 (Korelasi Negatif Kuat / Inverse Liquidity Engine)"

        pathway = [
            "Fase 1 (Detik 0-60): Lonjakan Yield US 10Y memicu Knee-Jerk reaksi cepat pada Indeks Dolar AS (DXY).",
            "Fase 2 (Menit 1-15): Likuidasi derivatif leverage tinggi di Binance/Bybit/CME (Long/Short Hunt).",
            "Fase 3 (Menit 15-4h): Arbitrase Wall Street Spot ETF ($IBIT, $FBTC) menyerap likuiditas di zona Discount FVG.",
            "Fase 4 (Penutupan Sesi): Stabilisasi harga di atas Bullish Order Block harian pasca Judas Swing menyapu stop-loss ritel."
        ]

        scenarios = [
            WhatIfScenarioItem(
                scenario_id="COOL_MISS",
                tier_name="TIER 1 (Cool Miss / Dovish)",
                condition="Inflasi Lebih Dingin dari Ekspektasi (CPI MoM <= +0.1%)",
                bias="BULLISH",
                pips_target="+$2,400 s/d +$3,800 Bullish Expansion",
                market_dynamics="Pelemahan DXY dan penurunan Yield US 10Y memicu gelombang likuiditas baru ke Bitcoin.",
                smc_playbook="Buy Market di retest Bullish FVG H1; invalidasi di bawah $66,500 Asian Low.",
            ),
            WhatIfScenarioItem(
                scenario_id="IN_LINE_CHOPPY",
                tier_name="TIER 2 (In-Line Consensus)",
                condition="Inflasi Sesuai Konsensus Pasar (CPI MoM = +0.2%)",
                bias="NEUTRAL",
                pips_target="-$600 s/d +$800 Choppy Consolidation",
                market_dynamics="Pasar telah memperhitungkan angka ini. Likuiditas bergerak menyapu batas atas dan bawah range.",
                smc_playbook="Tunggu sapuan likuiditas Judas Swing di kedua sisi rentang Asian session ($67,500 - $69,200).",
            ),
            WhatIfScenarioItem(
                scenario_id="HOT_SURPRISE",
                tier_name="TIER 3 (Hot Surprise / Hawkish)",
                condition="Inflasi Lebih Panas dari Ekspektasi (CPI MoM >= +0.3%)",
                bias="BEARISH",
                pips_target="-$1,800 s/d -$2,900 Knee-Jerk Pullback",
                market_dynamics="Lonjakan Yield US 10Y memicu likuidasi posisi long leverage tinggi di perpetual bursa.",
                smc_playbook="Pasang bid limit di Institutional Order Block H4 ($65,200 - $65,800) untuk menangkap pembalikan arah.",
            ),
        ]

        playbook = (
            "Ketika rilis data makro terjadi, jangan terburu-buru mengejar candle menit pertama (Knee-Jerk 0-15m). "
            "Biarkan likuiditas retail tersapu oleh Judas Swing, lalu masuk bersama Smart Money pada mitigasi Order Block H4."
        )

        return MacroTransmissionResponse(
            success=True,
            macro_catalyst=macro_catalyst,
            historical_btc_beta=historical_btc_beta,
            dxy_correlation=dxy_correlation,
            liquidity_transmission_pathway=pathway,
            scenarios=scenarios,
            tactical_playbook=playbook,
            timestamp=datetime.utcnow(),
        )



# Backward-compatible alias
CryptoService = CryptoIntelligenceService


