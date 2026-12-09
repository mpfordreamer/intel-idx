"""Orchestrates automated macro decision synthesis outside HTTP routers."""

from typing import Any, Dict, List, Optional
from app.services.trading_council_service import TradingCouncilService


class NewsIntelligenceService:
    """Synthesizes consensus votes and scenario guidance from scraped macro catalysts."""

    async def build_automated_decision(
        self,
        council_service: TradingCouncilService,
        macro_news: List[Dict[str, Any]],
        router_mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        cal_res = await council_service.get_economic_calendar(limit=10)
        events = cal_res.events if hasattr(cal_res, "events") else []

        top_news = macro_news[0] if macro_news else None
        catalyst = "US Non-Farm Payrolls (NFP)"
        event_date = None
        news_source = "Global Macro News"
        scraped_ago = "Baru saja"

        if top_news:
            catalyst = top_news.get("title", catalyst)
            news_source = top_news.get("source", "Global Macro News")
            scraped_ago = top_news.get("time", "Baru saja")
        elif events:
            top_event = events[0]
            catalyst = getattr(top_event, "title", catalyst)
            event_date = getattr(top_event, "date", None)
            country = getattr(top_event, "country", "USD")
            news_source = f"{country} Economic Release"

        clean_catalyst = str(catalyst).replace("(", "").replace(")", "").strip()
        council_args = await council_service.get_council_arguments(
            catalyst=clean_catalyst,
            event_date=event_date,
            router_mode=router_mode,
        )

        consensus = getattr(council_args, "consensus", None)
        bullish_cnt = getattr(consensus, "bullish_count", 0) if consensus else 0
        bearish_cnt = getattr(consensus, "bearish_count", 0) if consensus else 0
        neutral_cnt = getattr(consensus, "neutral_count", 0) if consensus else 0
        total_votes = max(1, bullish_cnt + bearish_cnt + neutral_cnt)
        vote_margin = bullish_cnt - bearish_cnt

        # Enforce clear vote margin so 1-2 desk flips never whip-saw the news recommendation.
        if bullish_cnt >= 10 and vote_margin >= 5:
            rekomendasi = "STRONG BUY AKUMULASI"
            trading_action = "BUY ON CONFIRMATION"
            move = "Skenario +0.9% s/d +1.6% ATR"
            guidance = "Akumulasi bertahap hanya setelah penutupan M15 menembus dan bertahan di atas area permintaan."
            trading_action_desc_id = "Pertimbangkan akumulasi bertahap saat harga menguji kembali support terdekat setelah volatilitas awal mereda; batalkan bila menembus swing low sesi sebelumnya."
            trading_action_desc_en = "Consider scaling in on verified support retests once opening release volatility settles; invalidate below the prior session swing low."
        elif vote_margin >= 3 and bullish_cnt > neutral_cnt:
            rekomendasi = "BUY"
            trading_action = "SELECTIVE BUY ON PULLBACK"
            move = "Skenario +0.5% s/d +1.0% ATR"
            guidance = "Antri beli terbatas dekat support intraday dengan batas risiko ketat."
            trading_action_desc_id = "Ambil eksposur terukur pada koreksi menuju area permintaan, sambil memantau arah imbal hasil obligasi US 10Y."
            trading_action_desc_en = "Look for measured entries near intraday demand while monitoring US 10Y Treasury yields for confirmation."
        elif bearish_cnt >= 10 and (bearish_cnt - bullish_cnt) >= 4:
            rekomendasi = "AVOID"
            trading_action = "DEFENSIVE CAPITAL PRESERVATION"
            move = "Skenario -0.9% s/d -1.6% ATR"
            guidance = "Utamakan perlindungan modal tunai dan hindari pembukaan posisi beli baru melawan kenaikan yield."
            trading_action_desc_id = "Tahan pembukaan posisi beli hingga imbal hasil riil obligasi AS melandai dan tekanan penguatan DXY mereda."
            trading_action_desc_en = "Hold off on new long exposure until US real yields stabilize and Dollar upside momentum cools."
        elif (-vote_margin) >= 3:
            rekomendasi = "HOLD WATCH"
            trading_action = "CAUTIOUS DEFENSIVE WATCH"
            move = "Skenario -0.4% s/d -0.8% ATR"
            guidance = "Mayoritas meja analis bersikap defensif; tunggu stabilisasi sebelum menambah posisi."
            trading_action_desc_id = "Sebagian analis melihat tekanan jangka pendek dari penguatan Dolar; pantau batas support harian sebelum masuk."
            trading_action_desc_en = "A majority of desks flag short-term Dollar headwinds; watch daily support before committing capital."
        else:
            rekomendasi = "HOLD WATCH"
            trading_action = "WAIT FOR CLEAR CATALYST"
            move = "Rentang Konsolidasi ±0.4%"
            guidance = "Suara dewan terpecah imbang; hindari entry breakout sebelum struktur harga jelas."
            trading_action_desc_id = "Tetap netral di luar posisi berisiko tinggi sampai arah US 10Y dan penutupan H1 memberi konfirmasi searah."
            trading_action_desc_en = "Stay neutral until US 10Y yields and H1 structure establish clear directional follow-through."

        lead_id = (
            f"Dari {total_votes} meja analis aktif pada katalis {clean_catalyst}, tercatat {bullish_cnt} suara Bullish, "
            f"{bearish_cnt} Bearish, dan {neutral_cnt} Netral dengan sikap taktis {rekomendasi}."
        )
        lead_en = (
            f"Across {total_votes} active desks evaluating {clean_catalyst}, votes stand at {bullish_cnt} Bullish, "
            f"{bearish_cnt} Bearish, and {neutral_cnt} Neutral under a {rekomendasi} stance."
        )

        expert_synthesis_summary = {
            "id": {
                "title": "Ringkasan Konsensus Dewan Analis",
                "lead_thesis": lead_id,
                "core_pillars": [
                    f"Katalis Aktif ({clean_catalyst}): {guidance}",
                    f"Estimasi Rentang Volatilitas: {move} dengan pemantauan langsung pada DXY dan yield US 10Y.",
                ],
                "trading_action": trading_action,
                "trading_action_desc": trading_action_desc_id,
            },
            "en": {
                "title": "Specialist Council Consensus Summary",
                "lead_thesis": lead_en,
                "core_pillars": [
                    f"Active Catalyst ({clean_catalyst}): {trading_action_desc_en}",
                    f"Expected Volatility Band: {move} subject to US 10Y and DXY confirmation.",
                ],
                "trading_action": trading_action,
                "trading_action_desc": trading_action_desc_en,
            },
        }

        return {
            "status": "success",
            "catalyst": clean_catalyst,
            "event_date": event_date,
            "news_source": news_source,
            "scraped_ago": scraped_ago,
            "recommendation": f"🎯 Rekomendasi : {rekomendasi}",
            "raw_recommendation": rekomendasi,
            "trading_action": trading_action,
            "trading_action_desc": {
                "id": trading_action_desc_id,
                "en": trading_action_desc_en,
            },
            "estimated_move": move,
            "tactical_guidance": guidance,
            "executive_summary_points": {
                "id": [lead_id, f"Rentang pergerakan: {move}.", guidance],
                "en": [lead_en, f"Projected range: {move}.", trading_action_desc_en],
            },
            "expert_synthesis_summary": expert_synthesis_summary,
            "consensus": {
                "bullish_count": bullish_cnt,
                "bearish_count": bearish_cnt,
                "neutral_count": neutral_cnt,
                "bullish_pct": round((bullish_cnt / total_votes) * 100, 1),
                "bearish_pct": round((bearish_cnt / total_votes) * 100, 1),
                "neutral_pct": round((neutral_cnt / total_votes) * 100, 1),
            },
            "council_arguments": council_args,
        }
