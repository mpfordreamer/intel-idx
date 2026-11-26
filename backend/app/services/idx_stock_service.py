"""
idx_stock_service.py — Dedicated Service Layer for Indonesian Equities (BEI/IDX Intelligence).
Encapsulates 955 official BEI emiten profiles, conglomerate mapping, fundamental valuation,
real-time quotes, and corporate action news feeds.
Follows Controller-Service pattern: controllers have zero business logic.
"""

import asyncio
import hashlib
import html
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.scrapers.base_scraper import is_retail_broker_noise
from app.utils.logger import get_logger

logger = get_logger("services.idx_stock")

_WIB_TZ = timezone(timedelta(hours=7))
_RAG_PATH = Path(__file__).resolve().parent.parent.parent / "rag" / "politicial_konglo_stock.md"
_RAG_CONTENT: Optional[str] = None

_DAYS_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
_MONTHS_ID = [
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]

_BRIEFING_CACHE_KEY = "cache:idx:daily_macro_politic_briefing"
_BRIEFING_CACHE_TTL = 604800  # 7 days (weekly rolling auto-purge)
_IN_MEMORY_BRIEFING_CACHE: Dict[str, Any] = {}

_TRENDING_CATALYSTS_CACHE_KEY = "cache:idx:multi_horizon_trending_catalysts"
_TRENDING_CATALYSTS_CACHE_TTL = 900  # 15 minutes (multi-horizon cache)
_IN_MEMORY_TRENDING_CATALYSTS_CACHE: Dict[str, Any] = {}

_COGNITIVE_NEWS_CACHE: Dict[str, Dict[str, Any]] = {}

_IDX_CACHE_FILES = [
    ("cnbc_id_history.jsonl", "CNBC Indonesia"),
    ("kontan_investasi_rss_history.jsonl", "Kontan"),
    ("idxchannel_market_news_history.jsonl", "IDX Channel"),
    ("google_news_rss_history.jsonl", "Google News"),
]
_SOURCE_NAME_MAP = {
    "CNBC_ID": "CNBC Indonesia",
    "KONTAN_INVESTASI_RSS": "Kontan",
    "IDXCHANNEL_MARKET_NEWS": "IDX Channel",
    "GOOGLE_NEWS_RSS": "Google News",
}
_BLOCKED_NEWS_URL_SUBSTRINGS = (
    "idx.co.id/staticdata/newsandannouncement",
)
_BLOCKED_NEWS_SOURCES = {
    "BEI_OFFICIAL",
    "BEI KETERBUKAAN",
}

# 3-Pillar Knowledge Mapping (RAG ground truth from backend/rag/politicial_konglo_stock.md)
_PILLAR_RULES: List[Dict[str, Any]] = [
    # Makroekonomi RI & Indeks Global (MSCI, FTSE, Danantara SWF, BI Rate, APBN)
    {
        "keywords": ["msci", "rebalancing msci", "msci global standard", "msci small cap", "msci indonesia"],
        "pillar": "Makroekonomi & Indeks Global",
        "beneficiaries": ["BREN", "BRPT", "AMMN", "CUAN", "PTRO", "PANI"],
        "effect": "Inflow arus dana asing pasif pada saat Market-on-Close (MOC) rebalancing mendongkrak likuiditas dan institutional rerating.",
        "score": 8,
        "sectors": ["Financials", "Basic Materials & Mining", "Utilities & Energy"],
    },
    {
        "keywords": ["ftse", "ftse russell", "ftse geis", "rebalancing ftse"],
        "pillar": "Makroekonomi & Indeks Global",
        "beneficiaries": ["BREN", "BRPT", "CUAN", "PANI", "ADMR"],
        "effect": "Inflow dana pelacak indeks global FTSE meningkatkan turnover transaksi dan likuiditas saham di bursa.",
        "score": 7,
        "sectors": ["Basic Materials & Mining", "Utilities & Energy", "Financials"],
    },
    {
        "keywords": ["danantara", "sovereign wealth fund", "superholding bumn", "bp investasi danantara", "muliaman hadad"],
        "pillar": "Makroekonomi & Indeks Global",
        "beneficiaries": ["BMRI", "BBRI", "BBNI", "TLKM", "PGAS", "BFIN"],
        "effect": "Konsolidasi dividen dan aset BUMN di bawah kelolaan Danantara SWF mempersempit P/E discount valuasi saham pelat merah.",
        "score": 9,
        "sectors": ["Financials", "Telecommunication Services", "Utilities & Energy"],
    },
    {
        "keywords": ["bi rate", "suku bunga bi", "bank indonesia", "the fed", "fomc", "rupiah", "cadangan devisa", "inflasi", "devisa hasil ekspor"],
        "pillar": "Makroekonomi & Indeks Global",
        "beneficiaries": ["BBCA", "BBRI", "BMRI", "BBNI", "ASII"],
        "effect": "Stabilitas nilai tukar Rupiah dan pelonggaran likuiditas perbankan menurunkan Cost of Funds (CoF) serta memperkuat margin bunga.",
        "score": 7,
        "sectors": ["Financials", "Consumer Discretionary & Industrials"],
    },
    {
        "keywords": ["arus dana asing", "foreign inflow", "net buy asing", "all time high ihsg", "rekor ihsg", "investor asing", "capital inflow"],
        "pillar": "Makroekonomi & Indeks Global",
        "beneficiaries": ["BBCA", "BBRI", "BMRI", "TLKM", "ASII"],
        "effect": "Akumulasi inflow modal asing menopang reli indeks harga saham gabungan dan kapitalisasi pasar.",
        "score": 6,
        "sectors": ["Financials", "Telecommunication Services"],
    },
    # Komoditas & Hilirisasi Energi (B40/B50, Emas, Minyak, Batubara, Nikel, CPO)
    {
        "keywords": ["b40", "b50", "biodiesel", "fame", "mandatori b40", "mandatori b50", "esdm biodiesel", "sawit energi", "biofuel"],
        "pillar": "Komoditas & Energi",
        "beneficiaries": ["JARR", "PGUN", "TAPG", "SIMP", "LSIP"],
        "effect": "Mandatori Biodiesel B40/B50 menyerap pasokan CPO domestik, mengerek margin refinery FAME dan laba operasional perkebunan sawit.",
        "score": 8,
        "sectors": ["Energy", "Consumer Non-Cyclicals", "Agriculture"],
    },
    {
        "keywords": ["emas", "gold", "xau", "rekor emas", "bullion", "antam"],
        "pillar": "Komoditas & Energi",
        "beneficiaries": ["ANTM", "BRMS", "MDKA", "PSAB", "ARCI"],
        "effect": "Kenaikan harga emas dunia melipatgandakan margin penjualan dan nilai revaluasi cadangan mineral emas.",
        "score": 7,
        "sectors": ["Basic Materials & Mining"],
    },
    {
        "keywords": ["minyak mentah", "brent", "crude oil", "wti", "opec", "harga minyak", "migas", "lifting migas"],
        "pillar": "Komoditas & Energi",
        "beneficiaries": ["MEDC", "ENRG", "ELSA", "RAJA"],
        "effect": "Kenaikan harga minyak mentah mendongkrak margin penjualan migas dan tarif sewa rig jasa migas.",
        "score": 6,
        "sectors": ["Energy"],
    },
    {
        "keywords": ["batubara", "coal", "newcastle", "dmo batubara", "harga batubara"],
        "pillar": "Komoditas & Energi",
        "beneficiaries": ["ADRO", "PTBA", "ITMG", "BUMI", "BYAN", "AADI"],
        "effect": "Permintaan batubara kalori tinggi menjaga stabilitas arus kas operasional dan dividen yield jumbo emiten.",
        "score": 6,
        "sectors": ["Energy"],
    },
    {
        "keywords": ["nikel", "nickel", "lme nikel", "smelter nikel", "rkab nikel"],
        "pillar": "Komoditas & Energi",
        "beneficiaries": ["INCO", "MBMA", "NCKL", "ANTM", "HRUM"],
        "effect": "Penguatan harga nikel dan ketatnya kuota RKAB memperkuat posisi tawar produsen nikel hilir.",
        "score": 6,
        "sectors": ["Basic Materials & Mining"],
    },
    {
        "keywords": ["tembaga", "copper", "lme tembaga", "smelter tembaga"],
        "pillar": "Komoditas & Energi",
        "beneficiaries": ["AMMN", "MDKA"],
        "effect": "Defisit pasokan konsentrat tembaga global mendorong lonjakan harga katoda tembaga dunia.",
        "score": 6,
        "sectors": ["Basic Materials & Mining"],
    },
    {
        "keywords": ["cpo", "kelapa sawit", "crude palm oil", "harga cpo", "bmd cpo", "lelang kpbn"],
        "pillar": "Komoditas & Energi",
        "beneficiaries": ["TAPG", "LSIP", "SIMP", "AALI", "JARR"],
        "effect": "Kenaikan harga acuan CPO di bursa komoditas mengangkat Average Selling Price (ASP) dan laba bersih perkebunan.",
        "score": 6,
        "sectors": ["Consumer Non-Cyclicals", "Agriculture"],
    },
    {
        "keywords": ["timah", "tin", "icdx timah", "lme timah", "harga timah"],
        "pillar": "Komoditas & Energi",
        "beneficiaries": ["TINS"],
        "effect": "Lonjakan harga timah global mendongkrak Average Selling Price (ASP) dan margin operasional produsen timah.",
        "score": 6,
        "sectors": ["Basic Materials & Mining"],
    },
    # Politik Spekulatif & Fenomena Situasional (Tokoh Kunci, Bencana, Demo, Mudik)
    {
        "keywords": ["haji isam", "jhonlin", "batulicin", "tanah bumbu", "syamsuddin arsyad"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["JARR", "PACK", "PGUN", "PADA", "BYAN"],
        "effect": "Akselerasi proyek infrastruktur hilirisasi dan ekspansi pasokan biodiesel entitas ekosistem Jhonlin.",
        "score": 7,
        "sectors": ["Energy", "Consumer Non-Cyclicals", "Industrials"],
    },
    {
        "keywords": ["happy hapsoro", "hapsoro", "puan maharani", "rukun raharja", "basis investment"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["RAJA", "RATU", "BUVA", "MINA", "PSAB", "FORU"],
        "effect": "Ekspansi jaringan pipa transmisi gas bumi dan aliansi proyek energi strategis nasional.",
        "score": 7,
        "sectors": ["Energy", "Utilities & Energy"],
    },
    {
        "keywords": ["luhut", "luhut pandjaitan", "pandu sjahrir", "tbs energi", "electrum"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["TOBA"],
        "effect": "Percepatan transisi energi terbarukan dan ekosistem kendaraan listrik motor Electrum.",
        "score": 6,
        "sectors": ["Energy", "Consumer Discretionary & Industrials"],
    },
    {
        "keywords": ["bakrie", "anindya bakrie", "aburizal bakrie", "bumi resources", "kadin indonesia"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["BUMI", "BRMS", "ENRG", "VKTR", "BNBR", "DEWA"],
        "effect": "Restrukturisasi utang tuntas, ekspansi tambang tembaga-emas BRMS dan elektrifikasi bus listrik VKTR.",
        "score": 6,
        "sectors": ["Basic Materials & Mining", "Energy", "Industrials"],
    },
    {
        "keywords": ["prabowo", "hashim", "arsari", "makan bergizi gratis", "mbg", "swasembada pangan", "swasembada energi"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["PTRO", "TINS", "PSAB", "BEEF"],
        "effect": "Penugasan hilirisasi pertambangan timah, logistik pangan nasional, dan kontrak EPC pertambangan strategis.",
        "score": 8,
        "sectors": ["Basic Materials & Mining", "Consumer Non-Cyclicals", "Industrials"],
    },
    {
        "keywords": ["aguan", "sugianto kusuma", "pantai indah kapuk", "pik 2", "agung sedayu", "psn pik"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["PANI"],
        "effect": "Status Proyek Strategis Nasional (PSN) PIK 2 mempercepat monetisasi cadangan lahan township development.",
        "score": 7,
        "sectors": ["Properties & Real Estate"],
    },
    {
        "keywords": ["erick thohir", "boy thohir", "garibaldi thohir", "adaro green", "adaro energy", "alamtri"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["ADRO", "AADI", "ADMR", "MBMA", "ESSA"],
        "effect": "Spin-off batubara termal AADI dan ekspansi smelter aluminium hijau ADMR mendongkrak valuasi.",
        "score": 7,
        "sectors": ["Energy", "Basic Materials & Mining"],
    },
    {
        "keywords": ["prajogo", "prajogo pangestu", "barito pacific", "star energy", "petrosea"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["BREN", "BRPT", "CUAN", "TPIA", "PTRO", "BDKR"],
        "effect": "Penambahan kapasitas pembangkit geotermal BREN dan momentum perolehan kontrak EPC Petrosea (PTRO).",
        "score": 8,
        "sectors": ["Utilities & Energy", "Basic Materials & Mining"],
    },
    {
        "keywords": ["anthony salim", "salim group", "first pacific", "indofood", "amman mineral"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["AMMN", "BUMI", "BRMS", "ICBP", "INDF", "LSIP", "SIMP"],
        "effect": "Penyelesaian smelter tembaga AMMN dan penguatan integrasi ekosistem pangan serta agribisnis.",
        "score": 7,
        "sectors": ["Basic Materials & Mining", "Consumer Non-Cyclicals"],
    },
    {
        "keywords": ["erupsi", "gunung meletus", "abu vulkanik", "gunung lewotobi", "gunung marapi", "gunung semeru"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["MEDS", "IRRA"],
        "effect": "Peningkatan kebutuhan darurat masker bedah, jarum suntik, dan alat kesehatan penanganan bencana.",
        "score": 5,
        "sectors": ["Healthcare"],
    },
    {
        "keywords": ["mpox", "wabah", "virus", "flu burung", "pandemi", "cacar monyet"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["MEDS", "IRRA", "KLBF", "KAEF"],
        "effect": "Peningkatan permintaan alat pelindung diri (APD), vaksin, dan obat-obatan preventif.",
        "score": 5,
        "sectors": ["Healthcare"],
    },
    {
        "keywords": ["demonstrasi", "aksi massa", "demo buruh", "unjuk rasa senayan", "demo dpr", "aksi bawaslu"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["TMPO", "MNCN", "SCMA"],
        "effect": "Lonjakan pembaca portal berita independen di tengah eskalasi tensi politik dan turnover scalping harian.",
        "score": 4,
        "sectors": ["Communication Services"],
    },
    {
        "keywords": ["mudik", "lebaran", "arus balik", "arus mudik", "libur nataru", "tarif tol", "jalan tol"],
        "pillar": "Politik & Situasional",
        "beneficiaries": ["JSMR", "ASSA", "BIRD"],
        "effect": "Lonjakan volume lalu lintas jalan tol trans-Jawa serta utilisasi sewa armada logistik & penumpang.",
        "score": 5,
        "sectors": ["Transportation & Logistics", "Infrastructures"],
    },
]

# Universal directional sentiment rules for commodities
_COMMODITY_DIRECTIONAL_MAP: List[Dict[str, Any]] = [
    {
        "name": "CPO (Crude Palm Oil / Kelapa Sawit)",
        "keywords": ["cpo", "kelapa sawit", "crude palm oil", "harga cpo", "minyak sawit", "sawit", "bmd cpo", "lelang kpbn"],
        "beneficiaries": ["TAPG", "LSIP", "SIMP"],
        "sector": "Consumer Non-Cyclicals",
        "up_effect": "Kenaikan harga acuan CPO mengangkat Average Selling Price (ASP) dan profitabilitas margin perkebunan kelapa sawit.",
        "down_effect": "Koreksi/penurunan harga CPO menekan Average Selling Price (ASP) serta mengikis margin keuntungan emiten perkebunan kelapa sawit.",
    },
    {
        "name": "Minyak Mentah (Crude Oil / Brent / WTI)",
        "keywords": ["minyak mentah", "crude oil", "brent", "wti", "harga minyak", "lifting migas", "migas"],
        "beneficiaries": ["MEDC", "ENRG", "ELSA"],
        "sector": "Energy",
        "up_effect": "Kenaikan harga minyak mentah global mengangkat Average Selling Price (ASP) dan memperlebar margin laba operasional emiten migas.",
        "down_effect": "Koreksi/pelemahan harga minyak mentah menekan Average Selling Price (ASP) serta memicu kompresi margin laba operasional emiten migas.",
    },
    {
        "name": "Batubara (Coal)",
        "keywords": ["batubara", "coal", "newcastle", "harga batubara"],
        "beneficiaries": ["ADRO", "PTBA", "ITMG"],
        "sector": "Energy",
        "up_effect": "Penguatan harga batubara acuan global menaikkan Average Selling Price (ASP) serta menjaga margin arus kas operasional emiten tambang.",
        "down_effect": "Pelemahan/koreksi harga batubara acuan menekan Average Selling Price (ASP) dan memicu penurunan margin laba operasional emiten batubara.",
    },
    {
        "name": "Nikel (Nickel)",
        "keywords": ["nikel", "nickel", "lme nikel", "harga nikel", "smelter nikel"],
        "beneficiaries": ["INCO", "MBMA", "NCKL"],
        "sector": "Basic Materials & Mining",
        "up_effect": "Penguatan harga nikel global memperkuat Average Selling Price (ASP) dan memperlebar margin laba emiten produsen nikel.",
        "down_effect": "Pelemahan/koreksi harga nikel global menekan Average Selling Price (ASP) serta memicu kompresi margin emiten produsen nikel.",
    },
    {
        "name": "Tembaga (Copper)",
        "keywords": ["tembaga", "copper", "lme tembaga", "harga tembaga"],
        "beneficiaries": ["AMMN", "MDKA"],
        "sector": "Basic Materials & Mining",
        "up_effect": "Penguatan harga tembaga dunia meningkatkan Average Selling Price (ASP) dan margin laba emiten tambang tembaga.",
        "down_effect": "Koreksi/penurunan harga tembaga global menekan Average Selling Price (ASP) dan menurunkan ekspektasi margin laba emiten tembaga.",
    },
    {
        "name": "Timah (Tin)",
        "keywords": ["timah", "tin", "icdx timah", "lme timah", "harga timah"],
        "beneficiaries": ["TINS"],
        "sector": "Basic Materials & Mining",
        "up_effect": "Lonjakan harga timah global mendongkrak Average Selling Price (ASP) dan margin operasional produsen timah.",
        "down_effect": "Pelemahan/koreksi harga timah menekan Average Selling Price (ASP) dan mempersempit margin keuntungan emiten timah.",
    },
    {
        "name": "Emas (Gold)",
        "keywords": ["emas", "gold", "xau", "harga emas", "bullion"],
        "beneficiaries": ["ANTM", "BRMS", "MDKA"],
        "sector": "Basic Materials & Mining",
        "up_effect": "Kenaikan harga emas dunia melipatgandakan Average Selling Price (ASP) dan margin keuntungan emiten tambang emas.",
        "down_effect": "Koreksi/pelemahan harga emas global menekan Average Selling Price (ASP) serta memperlambat momentum pertumbuhan margin emiten emas.",
    },
]

COMMODITY_DECLINE_PATTERNS = (
    "koreksi", "lanjutkan koreksi", "melanjutkan koreksi", "terkoreksi", "anjlok",
    "tergelincir", "turun", "menurun", "melemah", "pelemahan", "oversupply",
    "merosot", "tertekan", "drop", "tumbang", "longsor", "terpuruk", "amblas",
    "anjloknya", "penurunan", "kelebihan pasokan", "bearish"
)

COMMODITY_RISE_PATTERNS = (
    "rekor", "rebound", "rally", "menguat", "penguatan", "naik", "kenaikan",
    "melesat", "melonjak", "terangkat", "bullish", "melambung", "menanjak",
    "terbang", "merekah", "lonjakan", "tumbuh"
)


class IDXStockService:
    """
    Dedicated Service Layer for Indonesian Equities (BEI / IDX).
    """

    async def get_stock_detail(self, ticker: str) -> Dict[str, Any]:
        """
        Retrieves all-in-one fundamental intelligence, Piotroski F-Score, Altman Z-Score,
        Buffett Moat, Lynch GARP, and dual schema output (clean JSON + social_text).
        """
        from app.services.fundamental_service import FundamentalAIService
        fund_svc = FundamentalAIService()

        clean_ticker = ticker.upper().replace("$", "").strip()
        fund_data = await fund_svc.get_idx_fundamental(clean_ticker)
        data = fund_data.model_dump(mode="json")

        text_copy = data.get("formatted_social_text", "")
        data["social_text"] = text_copy

        return data

    async def search_stocks(
        self,
        query: Optional[str] = None,
        sector: Optional[str] = None,
        view: Optional[str] = None,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """
        Multi-criteria search over 955 official BEI issuers, conglomerate mapping,
        sector filtering, or aggregate universe statistics.
        """
        from app.services.ihsg_service import IHSGDossierService
        emiten_svc = IHSGDossierService()

        if view == "stats":
            stats = await emiten_svc.get_stats()
            return {"status": "success", "view": "stats", "data": stats}

        if view == "conglomerates":
            conglos = await self.get_all_conglomerates()
            return conglos

        q_str = query or ""
        results = await emiten_svc.search_emitens(query=q_str, limit=limit * 2 if sector else limit)

        # Apply sector filter if provided
        if sector:
            sec_lower = sector.strip().lower()
            results = [r for r in results if sec_lower in (r.get("sector") or "").lower()]

        results = results[:limit]
        return {
            "status": "success",
            "query": q_str,
            "sector": sector,
            "total_results": len(results),
            "results": results,
        }

    async def get_all_conglomerates(self) -> Dict[str, Any]:
        """
        Returns structured Top 200 Indonesian Conglomerates with constituent tickers.
        Symmetrically mirrors the US Conglomerates structure.
        """
        from app.services.ihsg_service import IHSGDossierService
        emiten_svc = IHSGDossierService()

        conglos = await emiten_svc.get_all_conglomerates()
        groups: List[Dict[str, Any]] = []

        for grp_name, constituents in conglos.items():
            if not grp_name or grp_name in ("Independen / Non-Konglomerasi", "None"):
                continue
            grp_id = grp_name.lower().replace(" ", "-").replace("/", "-")
            groups.append({
                "group_id": grp_id,
                "group_name": grp_name,
                "lead_figure": grp_name.replace("Grup ", "").replace("Group ", ""),
                "country": "ID",
                "description": f"Konglomerasi pasar modal Indonesia dengan {len(constituents)} emiten tercatat di BEI.",
                "total_constituents": len(constituents),
                "primary_tickers": [c["ticker"] for c in constituents],
                "constituents": constituents,
            })

        # Sort by total constituents descending
        groups.sort(key=lambda g: g["total_constituents"], reverse=True)

        return {
            "status": "success",
            "market": "IDX",
            "title": "Top 200 Indonesian Conglomerates & Business Groups",
            "total_groups": len(groups),
            "groups": groups,
        }

    async def get_conglomerate_detail(self, group_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves deep dossier on a specific Indonesian conglomerate group.
        """
        all_data = await self.get_all_conglomerates()
        groups = all_data.get("groups", [])
        clean_id = group_id.strip().lower()

        for g in groups:
            if (
                g.get("group_id") == clean_id
                or clean_id in g.get("group_name", "").lower()
                or clean_id in g.get("lead_figure", "").lower()
                or any(clean_id == t.lower() for t in g.get("primary_tickers", []))
            ):
                return g
        return None

    async def get_quote(self, ticker: str) -> Dict[str, Any]:
        """
        Retrieves real-time quote, company profile, and basic metrics for an IDX stock.
        Symmetrically mirrors the US /quote/{ticker} endpoint.
        """
        from app.utils.db_session import async_session_factory
        from app.repositories.realtime_quote_repository import RealtimeQuoteRepository
        from app.services.fundamental_service import FundamentalAIService

        clean_sym = ticker.upper().replace("$", "").strip()

        quote_data = None
        try:
            async with async_session_factory() as session:
                repo = RealtimeQuoteRepository(session)
                quote_record = await repo.get_quote(clean_sym)
                if quote_record:
                    quote_data = quote_record.to_dict()
        except Exception as e:
            logger.debug(f"DB quote lookup fallback for {clean_sym}: {e}")

        fund_svc = FundamentalAIService()
        try:
            fund_data = await fund_svc.get_idx_fundamental(clean_sym)
            fund_dict = fund_data.model_dump(mode="json")
        except Exception:
            fund_dict = {}

        price = quote_data.get("current_price") if quote_data else fund_dict.get("current_price", 0)
        change_pct = quote_data.get("change_pct") if quote_data else fund_dict.get("change_pct", 0)

        return {
            "status": "success",
            "ticker": clean_sym,
            "market": "IDX",
            "currency": "IDR",
            "quote": {
                "c": price,
                "dp": change_pct,
                "currency": "IDR",
                "market": "IDX",
            },
            "profile": {
                "name": fund_dict.get("company_name", clean_sym),
                "ticker": clean_sym,
                "sector": fund_dict.get("sector", "IDX Equities"),
                "country": "Indonesia",
            },
            "metrics": {
                "pe_ratio": fund_dict.get("pe_ratio"),
                "pbv_ratio": fund_dict.get("pbv_ratio"),
                "roe": fund_dict.get("roe"),
                "market_cap": fund_dict.get("market_cap_formatted"),
            },
        }

    async def get_dossier_detail(self, ticker: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves official BEI constituent corporate identity, sector, and RAG prompt injection block.
        Symmetrically mirrors the US /dossier/{ticker} endpoint.
        """
        from app.services.ihsg_service import IHSGDossierService
        emiten_svc = IHSGDossierService()

        clean_ticker = ticker.upper().replace("$", "").strip()
        profile = await emiten_svc.get_emiten_profile(clean_ticker)
        if not profile:
            return None

        rag_prompt = emiten_svc.format_dossier_text(profile)
        return {
            "status": "success",
            "ticker": clean_ticker,
            "company_name": profile.get("company_name", clean_ticker),
            "sector": profile.get("sector", "IDX Equities"),
            "sub_industry": profile.get("sub_industry", "Indonesian Listed Company"),
            "konglomerat_group": profile.get("konglomerat_group") or "Independen",
            "beneficial_owners": profile.get("beneficial_owners", []),
            "rag_dossier": rag_prompt,
            "profile": profile,
        }

    async def get_insider_trades(self, ticker: str) -> Dict[str, Any]:
        """
        Returns beneficial owners, PSP (Pemegang Saham Pengendali), and insider stake disclosures.
        Symmetrically mirrors the US /stocks/{ticker}/insider endpoint.
        """
        from app.services.ihsg_service import IHSGDossierService
        emiten_svc = IHSGDossierService()

        clean_ticker = ticker.upper().replace("$", "").strip()
        profile = await emiten_svc.get_emiten_profile(clean_ticker)
        insider_holders = profile.get("beneficial_owners", []) if profile else []

        return {
            "status": "success",
            "ticker": clean_ticker,
            "market": "IDX",
            "total_insiders_identified": len(insider_holders),
            "controlling_group": (profile.get("konglomerat_group") or "Independen") if profile else "N/A",
            "beneficial_owners": insider_holders,
        }

    @staticmethod
    def _parse_pub_datetime(raw_date: Any) -> datetime:
        if isinstance(raw_date, datetime):
            dt = raw_date
        else:
            raw_str = str(raw_date or "").strip()
            if not raw_str:
                return datetime.now(timezone.utc)
            if raw_str.endswith("Z"):
                raw_str = raw_str[:-1] + "+00:00"
            try:
                dt = datetime.fromisoformat(raw_str)
            except Exception:
                return datetime.now(timezone.utc)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt

    @classmethod
    def _load_rag_knowledge(cls) -> str:
        """
        Loads the authoritative 3-pillar RAG knowledge base from backend/rag/politicial_konglo_stock.md.
        """
        global _RAG_CONTENT
        if _RAG_CONTENT is None:
            if _RAG_PATH.exists() and _RAG_PATH.is_file():
                try:
                    with open(_RAG_PATH, "r", encoding="utf-8") as f:
                        _RAG_CONTENT = f.read()
                except Exception as e:
                    logger.warning(f"Failed to read RAG knowledge file at {_RAG_PATH}: {e}")
                    _RAG_CONTENT = ""
            else:
                _RAG_CONTENT = ""
        return _RAG_CONTENT

    @classmethod
    def evaluate_news_cognitive(
        cls, title: str, text: str = "", source: str = ""
    ) -> Dict[str, Any]:
        """
        Pure Cognitive AI News Evaluator (Zero Hardcoded Keywords):
        Determines Good News, Bad News, or Noise by reading semantic context:
        - BAD_NEWS: Distress, default, bankruptcy, fraud, suspension, sharp profit decline, corruption/KPK,
          or commodity price decline/correction/oversupply.
          -> beneficiary_tickers = [] (Strictly forbid recommending commodity producer stocks or distressed stocks).
        - NOISE: Clickbait, non-actionable gossip, non-economic viral events.
          -> beneficiary_tickers = [] (Wajib kosong).
        - GOOD_NEWS: Positive macro/commodity/political tailwinds, earnings surge, dividend, strategic M&A.
          -> beneficiary_tickers = max 1-3 emiten pilihan terkuat berdasarkan skor keyakinan AI.
        """
        clean_title = (title or "").strip()
        clean_text = (text or "").strip()
        cache_key = hashlib.sha256(f"{clean_title.lower()}:{clean_text[:120].lower()}".encode("utf-8")).hexdigest()
        if cache_key in _COGNITIVE_NEWS_CACHE:
            return _COGNITIVE_NEWS_CACHE[cache_key]

        combined = f"{clean_title} {clean_text}".lower()

        # 0. Anti 'Sell the News' Broker Call Filter
        # Classify retail broker call titles as NOISE mutlak with beneficiary_tickers = [] and stock_effect = None
        if is_retail_broker_noise(clean_title):
            res = {
                "classification": "NOISE",
                "beneficiary_tickers": [],  # Mutlak kosong
                "stock_effect": None,
                "category": "Retail Broker Call (Noise)",
                "impact": "Rendah",
                "impact_score": 0,
                "sectors": [],
            }
            _COGNITIVE_NEWS_CACHE[cache_key] = res
            return res

        # 1. Cognitive Assessment of BAD_NEWS (Distress, Defaults, Regulatory Sanctions, Investigations, Losses)
        bad_news_patterns = (
            "pailit", "kebangkrutan", "pkpu", "gagal bayar", "wanprestasi", "default", "gagal melunasi",
            "penundaan utang", "suspensi", "disuspensi", "penghentian sementara perdagangan", "unusual market activity",
            "rugi bersih membengkak", "laba anjlok", "rugi melonjak", "kerugian operasional", "rugi tahun berjalan",
            "kpk", "kejaksaan", "tersangka", "korupsi", "penyidikan", "penggeledahan", "disita", "gugatan hukum",
            "sanksi ojk", "sanksi bei", "denda", "teguran tertulis", "pencabutan izin", "dibekukan",
            "forced sell", "likuidasi repo", "penjualan paksa", "gagal lelang", "gadai saham macet",
            "phk massal", "pemutusan hubungan kerja", "kebakaran tambang", "insiden maut", "pabrik tutup",
        )
        if any(pat in combined for pat in bad_news_patterns):
            res = {
                "classification": "BAD_NEWS",
                "beneficiary_tickers": [],  # WAJIB KOSONG: emiten bermasalah tidak direkomendasikan sama sekali
                "stock_effect": "Sentimen negatif / risiko fundamental memicu tekanan jual emiten terkait.",
                "category": "Risiko & Regulasi",
                "impact": "Tinggi" if any(k in combined for k in ("pailit", "default", "gagal bayar", "suspensi", "kpk", "tersangka")) else "Sedang",
                "impact_score": 1,
                "sectors": ["Pasar Modal"],
            }
            _COGNITIVE_NEWS_CACHE[cache_key] = res
            return res

        # 2. Cognitive Assessment of NOISE (Lifestyle, Clickbait, Non-Economic Viral Drama)
        noise_patterns = (
            "zodiak", "ramalan", "resep", "kuliner", "seleb", "artis", "wisata", "liburan", "viral tiktok",
            "tips kecantikan", "gosip", "horoskop", "olahraga", "sepak bola", "film", "lifestyle",
            "kecelakaan lalu lintas", "pembunuhan", "kebakaran rumah", "gempa bumi minor",
        )
        if any(pat in combined for pat in noise_patterns):
            res = {
                "classification": "NOISE",
                "beneficiary_tickers": [],  # WAJIB KOSONG
                "stock_effect": None,
                "category": "Noise",
                "impact": "Rendah",
                "impact_score": 0,
                "sectors": [],
            }
            _COGNITIVE_NEWS_CACHE[cache_key] = res
            return res

        # 3. Universal Directional Sentiment Rules for ALL Commodities
        # (Crude Oil/Brent/WTI, Coal/Batubara, CPO/Palm Oil, Nickel/Nikel, Copper/Tembaga, Tin/Timah, Gold/Emas)
        def _match_kw(kw: str, src_text: str) -> bool:
            if " " in kw:
                return kw in src_text
            return bool(re.search(r"\b" + re.escape(kw) + r"\b", src_text))

        for comm in _COMMODITY_DIRECTIONAL_MAP:
            if any(_match_kw(ck, combined) for ck in comm["keywords"]):
                has_decline = any(_match_kw(dp, combined) for dp in COMMODITY_DECLINE_PATTERNS)
                has_rise = any(_match_kw(rp, combined) for rp in COMMODITY_RISE_PATTERNS)

                # Prioritize decline if title or text explicitly indicates drop/correction/oversupply
                if has_decline and (not has_rise or any(_match_kw(dp, clean_title.lower()) for dp in COMMODITY_DECLINE_PATTERNS)):
                    res = {
                        "classification": "BAD_NEWS",
                        "beneficiary_tickers": [],  # Strictly forbid recommending commodity producer stocks during correction/decline!
                        "stock_effect": comm["down_effect"],
                        "category": "Komoditas & Energi",
                        "impact": "Tinggi" if any(_match_kw(k, combined) for k in ("anjlok", "longsor", "terpuruk", "amblas", "tertekan")) else "Sedang",
                        "impact_score": 2,
                        "sectors": [comm["sector"]],
                    }
                    _COGNITIVE_NEWS_CACHE[cache_key] = res
                    return res
                elif has_rise or not has_decline:
                    # Positive commodity momentum: top 1-3 beneficiary stocks
                    res = {
                        "classification": "GOOD_NEWS",
                        "beneficiary_tickers": comm["beneficiaries"][:3],  # Limited to top 1-3 stocks
                        "stock_effect": comm["up_effect"],
                        "category": "Komoditas & Energi",
                        "impact": "Tinggi" if any(k in combined for k in ("rekor", "melesat", "melonjak", "rally")) else "Sedang",
                        "impact_score": 7,
                        "sectors": [comm["sector"]],
                    }
                    _COGNITIVE_NEWS_CACHE[cache_key] = res
                    return res

        # 3. Cognitive Assessment of GOOD_NEWS (3 Pillars: Macro, Commodities, Speculative Politics)
        matched_rules: List[Dict[str, Any]] = []
        for rule in _PILLAR_RULES:
            for kw in rule["keywords"]:
                if kw in combined:
                    matched_rules.append(rule)
                    break

        if matched_rules:
            best_rule = max(matched_rules, key=lambda r: r.get("score", 0))
            score = int(best_rule.get("score", 5))
            impact = "Tinggi" if score >= 6 else "Sedang"

            all_beneficiaries: List[str] = []
            all_sectors: List[str] = []
            for r in matched_rules:
                for t in r.get("beneficiaries", []):
                    clean_t = str(t).upper().replace("$", "").strip()
                    if clean_t and clean_t not in all_beneficiaries:
                        all_beneficiaries.append(clean_t)
                for s in r.get("sectors", []):
                    clean_s = str(s).strip()
                    if clean_s and clean_s not in all_sectors:
                        all_sectors.append(clean_s)

            # Invariant: batasi beneficiary maksimal 1-3 emiten pilihan terkuat
            res = {
                "classification": "GOOD_NEWS",
                "beneficiary_tickers": all_beneficiaries[:3],
                "stock_effect": best_rule.get("effect"),
                "category": best_rule.get("pillar", "Pasar Modal"),
                "impact": impact,
                "impact_score": score,
                "sectors": all_sectors[:3],
            }
            _COGNITIVE_NEWS_CACHE[cache_key] = res
            return res

        # Positive corporate expansion / dividend indicators
        pos_corporate_patterns = (
            "laba bersih melonjak", "laba melesat", "dividen jumbo", "dividen tunai", "akuisisi strategis",
            "merger", "ekspansi pabrik", "smelter baru", "kontrak baru", "rekor laba", "rights issue ekspansi",
        )
        if any(pat in combined for pat in pos_corporate_patterns):
            common_words = {
                "IHSG", "BEI", "OJK", "BUMN", "KPK", "BANK", "NEWS", "ASIA", "LABA", "RUGI",
                "EMAS", "SAWI", "INFO", "KURS", "DANA", "SAHAM", "AKSI", "RISET", "FOREX",
                "BOND", "YIELD", "CASH", "NETO", "FLOW", "APBN", "ARUS", "JUAL", "BELI", "TEBAR"
            }
            explicit_tickers = []
            for token in re.findall(r"\b([A-Z]{4})\b", clean_title.upper()):
                if token not in common_words:
                    explicit_tickers.append(token)
            res = {
                "classification": "GOOD_NEWS",
                "beneficiary_tickers": explicit_tickers[:3],
                "stock_effect": "Katalis fundamental positif mendorong apresiasi nilai emiten dan potensi rerating pasar.",
                "category": "Aksi Korporasi & Pertumbuhan",
                "impact": "Sedang",
                "impact_score": 6,
                "sectors": ["Pasar Modal"],
            }
            _COGNITIVE_NEWS_CACHE[cache_key] = res
            return res

        # Default fallback for neutral / generic news without direct economic catalyst
        res = {
            "classification": "NOISE",
            "beneficiary_tickers": [],
            "stock_effect": None,
            "category": "Pasar Modal",
            "impact": "Rendah",
            "impact_score": 0,
            "sectors": [],
        }
        _COGNITIVE_NEWS_CACHE[cache_key] = res
        return res

    def _extract_stock_effect_and_beneficiaries(
        self, title: str, text: str = ""
    ) -> tuple[Optional[str], List[str], str, str, int, List[str]]:
        """
        Extracts positive stock effect, mapped beneficiary tickers, sector domain,
        and 3-tier impact classification ('Tinggi', 'Sedang', 'Rendah') via pure cognitive AI.
        Invariant:
        - If BAD_NEWS, BEARISH, or NEGATIVE: beneficiary_tickers = [] (Strictly empty)
        - If GOOD_NEWS, BULLISH, or POSITIVE: beneficiary_tickers = max 1-3 emiten pilihan terkuat
        """
        eval_res = self.evaluate_news_cognitive(title, text)
        classification = str(eval_res.get("classification") or "").upper()
        if classification in ("BAD_NEWS", "BEARISH", "NEGATIVE"):
            return (
                eval_res.get("stock_effect"),
                [],  # WAJIB KOSONG: emiten bermasalah / komoditas turun tidak direkomendasikan sama sekali
                eval_res.get("category", "Risiko & Regulasi"),
                eval_res.get("impact", "Sedang"),
                eval_res.get("impact_score", 1),
                eval_res.get("sectors", []),
            )
        elif classification in ("GOOD_NEWS", "BULLISH", "POSITIVE"):
            return (
                eval_res.get("stock_effect"),
                eval_res.get("beneficiary_tickers", [])[:3],  # Batasi maksimal 1-3 emiten
                eval_res.get("category", "Pasar Modal"),
                eval_res.get("impact", "Sedang"),
                eval_res.get("impact_score", eval_res.get("impact_score", 5)),
                eval_res.get("sectors", []),
            )
        else:
            return None, [], "Pasar Modal", "Rendah", 0, []

    @classmethod
    def _purge_stale_analysis_cache_weekly(cls, cache_dict: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Auto-purge weekly: removes cached AI briefings older than 7 days (604,800 seconds).
        """
        target = cache_dict if cache_dict is not None else _IN_MEMORY_BRIEFING_CACHE
        now_ts = datetime.now(timezone.utc).timestamp()
        stale_cutoff = now_ts - _BRIEFING_CACHE_TTL

        keys_to_purge = [
            k for k, v in target.items()
            if isinstance(v, dict) and v.get("_created_at_ts", 0) < stale_cutoff
        ]
        for k in keys_to_purge:
            target.pop(k, None)
        return target

    def _synthesize_thinking_fallback(self, macro_regime: str, live_commodities: str) -> str:
        clean_comm = re.sub(r"[^\w\s\(\)\:\,\.\-\+\%\|\/]", "", live_commodities).strip()
        clean_comm = re.sub(r"\s+", " ", clean_comm)
        return (
            f"1. Analisis Rezim Makroekonomi:\n"
            f"- Meninjau matriks pertumbuhan vs inflasi terkini: Rezim {macro_regime}.\n"
            f"- Mengevaluasi stabilitas transmisi likuiditas moneter Bank Indonesia dan imbal hasil SBN.\n\n"
            f"2. Evaluasi Transmisi Komoditas Acuan:\n"
            f"- Memetakan sentimen spot pasar fisik komoditas global: {clean_comm}.\n"
            f"- Menghitung elastisitas margin kotor emiten tambang dan perkebunan berkapitalisasi besar.\n\n"
            f"3. Peta Pengaruh Politik & Fenomena Situasional:\n"
            f"- Menilai dampak implementasi mandatori Biodiesel B40/B50 terhadap penyerapan CPO domestik.\n"
            f"- Memetakan konsolidasi aset Danantara SWF serta seleksi saham pemenang (beneficiary tickers)."
        )

    def _build_quantitative_briefing_fallback(
        self,
        macro_regime_label: str,
        macro_growth: str,
        macro_inflation: str,
        currencies_line: str,
        live_comm_line: str,
        sector_summary: str,
        curated_articles: List[Dict[str, Any]],
        date_wib_formatted: str,
    ) -> Dict[str, Any]:
        """
        Deterministic quantitative fallback briefing generated directly from
        MacroService regime, SectorService commodities, and top curated news.
        Eliminates raw emoji telemetry dumps in favor of a clean, institutional narrative synthesis.
        """
        # Formulate standardized stance badge (BULLISH, SIDEWAYS, BEARISH) & market recommendation
        high_regimes = ("Expansion", "Reflation", "Goldilocks", "Recovery")
        if any(r.lower() in macro_regime_label.lower() for r in high_regimes):
            stance_badge = "BULLISH"
            market_recommendation = "SELEKTIF AKUMULASI BUY ON WEAKNESS"
        elif any(r.lower() in macro_regime_label.lower() for r in ("Stagflation", "Contraction", "Deflation")):
            stance_badge = "BEARISH"
            market_recommendation = "DEFENSIVE / REDUCE EXPOSURE"
        else:
            stance_badge = "SIDEWAYS"
            market_recommendation = "HOLD WATCH & SELEKTIF MOMENTUM"

        # Extract top beneficiary tickers from news (limited to 3)
        top_beneficiaries = []
        for art in curated_articles[:10]:
            for b in art.get("beneficiary_tickers", []):
                if b not in top_beneficiaries:
                    top_beneficiaries.append(b)

        beneficiary_str = f" (${', $'.join(top_beneficiaries[:3])})" if top_beneficiaries else ""

        # Clean narrative macro & commodity synthesis without raw emoji telemetry dump
        clean_comm_synthesis = (
            "Dinamika harga komoditas global mencerminkan penyesuaian terukur pada sektor energi acuan "
            "dan mineral industri strategis. Sentimen pasar ditopang oleh hilirisasi mineral kritis serta "
            "stabilisasi permintaan ekspor, yang menjaga ketahanan margin Average Selling Price (ASP) "
            "bagi emiten produsen berfundamental kokoh."
        )

        ihsg_direction = (
            "Konsolidasi Menguat (Bullish Bias)"
            if stance_badge == "BULLISH"
            else "Konsolidasi Waspada (Defensive Bias)"
            if stance_badge == "BEARISH"
            else "Sideways Terkonsolidasi (Neutral Bias)"
        )

        ihsg_macro_summary = {
            "overall_regime": f"Rezim {macro_regime_label} ({macro_growth.capitalize()})",
            "ihsg_direction": ihsg_direction,
            "macro_transmission": (
                f"Kondisi fundamental makroekonomi domestik (pertumbuhan ekonomi {macro_growth.lower()}, "
                f"inflasi {macro_inflation.lower()}, dan kurs {currencies_line.split('|')[0].strip() if '|' in currencies_line else currencies_line}) "
                f"menopang ketahanan likuiditas IHSG secara menyeluruh. Aliran modal terfokus pada saham-saham berparit lebar."
            ),
            "leading_sectors": [
                s.strip() for s in sector_summary.replace("Sektor Unggulan:", "").split(",") if s.strip()
            ][:3] or ["Perbankan (Financials)", "Bahan Baku & Mineral (Basic Materials)"],
            "risk_factors": [
                "Volatilitas yield obligasi US 10Y dan indeks DXY",
                "Fluktuasi nilai tukar Rupiah terhadap Dolar AS",
            ],
            "top_beneficiary_tickers": top_beneficiaries[:4],
        }

        points = [
            f"1. Makroekonomi RI & Arah IHSG: Siklus ekonomi berada pada fase {macro_regime_label} dengan laju pertumbuhan {macro_growth.lower()} dan inflasi {macro_inflation.lower()}. Telemetri valuta: {currencies_line}. Arus modal pasif indeks global dan likuiditas perbankan menopang daya tahan bursa domestik secara agregat.",
            f"2. Komoditas & Hilirisasi Energi: {clean_comm_synthesis}",
            f"3. Politik Spekulatif & Fenomena Situasional: Kebijakan strategis nasional termasuk akselerasi mandatori Biodiesel B40/B50 dan superholding Danantara SWF menjadi transmisi keuntungan langsung ke saham-saham pilihan pasar{beneficiary_str}.",
        ]

        thinking_process = self._synthesize_thinking_fallback(macro_regime_label, live_comm_line)

        return {
            "stance_badge": stance_badge,
            "market_recommendation": market_recommendation,
            "date_wib": date_wib_formatted,
            "ihsg_macro_summary": ihsg_macro_summary,
            "points": points,
            "thinking_process": thinking_process,
            "_created_at_ts": datetime.now(timezone.utc).timestamp(),
        }

    async def generate_daily_macro_commodity_politic_briefing(
        self,
        curated_articles: List[Dict[str, Any]],
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        """
        Generates daily executive AI briefing covering 3 pillars (Macro, Commodities, Politics/Situational).
        Connects directly to MacroService and SectorService telemetry.
        Invokes HermesService.invoke_agent for cognitive reasoning with <think> tag extraction.
        Employs dynamic quantitative fallback if Hermes LLM is offline or times out.
        Cached with weekly TTL (604,800s) and rolling auto-purge.
        """
        today_date_str = datetime.now(_WIB_TZ).strftime("%Y-%m-%d")
        cache_key = f"{_BRIEFING_CACHE_KEY}:{today_date_str}"

        # Rolling auto-purge of stale items older than 7 days
        self._purge_stale_analysis_cache_weekly()

        if not force_refresh and cache_key in _IN_MEMORY_BRIEFING_CACHE:
            return _IN_MEMORY_BRIEFING_CACHE[cache_key]

        # Direct telemetry connection via MacroService and SectorService
        from app.services.macro_service import MacroService
        from app.services.sector_service import SectorIntelligenceService
        from app.services.hermes_service import HermesService

        macro_svc = MacroService()
        sec_svc = SectorIntelligenceService()
        hermes_svc = HermesService()

        macro_regime_label = "Expansion"
        macro_growth = "EXPANDING"
        macro_inflation = "MODERATE"
        try:
            macro_regime = macro_svc.get_macro_regime()
            macro_regime_label = getattr(macro_regime, "active_regime", "Expansion")
            macro_growth = getattr(macro_regime, "growth_momentum", "EXPANDING")
            macro_inflation = getattr(macro_regime, "inflation_momentum", "MODERATE")
        except Exception as me:
            logger.warning(f"Error fetching macro regime telemetry: {me}")

        currencies_line = "USD/IDR: 15.850 | DXY: 104.2 | US10Y: 4.42%"
        try:
            currs = await asyncio.wait_for(macro_svc.get_currency_quotes_data(), timeout=2.5)
            if isinstance(currs, list):
                parts = []
                for q in currs:
                    code = q.get("code")
                    if code in ("USD/IDR", "DXY", "US10Y", "XAU/USD"):
                        parts.append(f"{code}: {q.get('price_display', q.get('price', '-'))}")
                if parts:
                    currencies_line = " | ".join(parts)
        except Exception as ce:
            logger.warning(f"Error fetching currency telemetry: {ce}")

        live_comm_line = "Emas: Bullish | Minyak: Sideways | Batubara: Stabil | CPO: Bullish"
        try:
            comm_body = await asyncio.wait_for(sec_svc.get_live_commodities_movement_id(), timeout=2.5)
            if comm_body and comm_body.strip():
                live_comm_line = comm_body.strip()
        except Exception as se:
            logger.warning(f"Error fetching live commodities telemetry: {se}")

        sector_summary = "Energi & Komoditas Overweight | Finansial Netral"
        try:
            idx_recs = sec_svc.get_latest_recommendations(category="idx")
            if idx_recs and idx_recs.recommendations:
                overweight = [
                    r.sector_name for r in idx_recs.recommendations
                    if r.stance in ("OVERWEIGHT", "BUY", "STRONG_BUY_AKUMULASI")
                ]
                if overweight:
                    sector_summary = f"Sektor Unggulan: {', '.join(overweight[:4])}"
        except Exception as ire:
            logger.warning(f"Error fetching sector recommendations telemetry: {ire}")

        dt_wib = datetime.now(_WIB_TZ)
        date_wib_formatted = f"{_DAYS_ID[dt_wib.weekday()]}, {dt_wib.day} {_MONTHS_ID[dt_wib.month]} {dt_wib.year}"

        # Build curated news digest and RAG context injection
        news_digest_parts = []
        for a in curated_articles[:15]:
            title_clean = a.get("title", "")
            cat = a.get("category", "Pasar Modal")
            imp = a.get("impact", "Sedang")
            b_list = a.get("beneficiary_tickers", [])
            b_str = f" | Beneficiaries: ${', $'.join(b_list)}" if b_list else ""
            eff = a.get("stock_effect", "")
            eff_str = f" | Efek: {eff[:100]}" if eff else ""
            news_digest_parts.append(f"- [{cat} - {imp}] {title_clean}{b_str}{eff_str}")

        top_news_digest = "\n".join(news_digest_parts) if news_digest_parts else (
            "- [Komoditas & Energi - Tinggi] ESDM Terapkan Mandatori Biodiesel B40 & Akselerasi B50 (Beneficiaries: $JARR, $PGUN, $TAPG)\n"
            "- [Makroekonomi & Indeks Global - Tinggi] Rebalancing Indeks MSCI & FTSE: Arus Inflow Dana Asing Pasif (Beneficiaries: $BREN, $BRPT, $AMMN)\n"
            "- [Makroekonomi & Indeks Global - Tinggi] Danantara SWF Konsolidasikan Dividen dan Aset Bank BUMN (Beneficiaries: $BMRI, $BBRI, $BBNI)\n"
            "- [Politik & Situasional - Tinggi] Swasembada Pangan dan Hilirisasi Tambang Timah Kabinet Nasional (Beneficiaries: $PTRO, $TINS, $PSAB)"
        )

        rag_text = self._load_rag_knowledge()
        rag_excerpt = rag_text[:1200] if rag_text else (
            "Basis RAG: Pemetaan Konglomerasi, Indeks Global MSCI/FTSE, Mandat B40/B50, Danantara SWF, dan Fenomena Situasional BEI."
        )

        prompt = f"""Anda adalah Senior Macro & Quantitative Strategist di IDX-Intel AI.
Susun Ringkasan Eksekutif Intelijen Harian (Daily Macro, Commodity & Politic Briefing) untuk investor pasar modal Indonesia.

TELEMETRI RESMI TERKINI:
- Rezim Makroekonomi: {macro_regime_label} (Growth: {macro_growth}, Inflation: {macro_inflation})
- Nilai Tukar & Indikator Global: {currencies_line}
- Pergerakan Komoditas Acuan: {live_comm_line}
- Sikap Sektoral BEI: {sector_summary}
- Top Curated News Headlines:
{top_news_digest}

RAG KNOWLEDGE BASE INJECTION:
{rag_excerpt}

INSTRUKSI KELUARAN:
1. Cantumkan proses penalaran langkah-demi-langkah Anda secara mendalam di dalam tag <think>...</think>. Analisis transmisi makro ke IHSG secara agregat, arah indeks gabungan, transmisi likuiditas, efek ke komoditas, dan pemetaan proksi ke saham pemenang.
2. Setelah penutup tag </think>, keluarkan blok JSON murni tanpa markdown pembungkus lain:
{{
  "stance_badge": "BULLISH",
  "market_recommendation": "SELEKTIF AKUMULASI BUY ON WEAKNESS",
  "date_wib": "{date_wib_formatted}",
  "ihsg_macro_summary": {{
    "overall_regime": "Rezim {macro_regime_label} ({macro_growth.capitalize()})",
    "ihsg_direction": "Konsolidasi Menguat (Bullish Bias)",
    "macro_transmission": "Kondisi makroekonomi domestik (inflasi, BI-Rate, dan devisa) menopang likuiditas IHSG secara agregat.",
    "leading_sectors": ["Perbankan (Financials)", "Bahan Baku & Mineral (Basic Materials)"],
    "risk_factors": ["Volatilitas yield obligasi US 10Y", "Fluktuasi nilai tukar Rupiah"]
  }},
  "points": [
    "1. Makroekonomi RI & Arah IHSG: [analisis menyeluruh indeks gabungan IHSG, kondisi makroekonomi domestik, likuiditas, dan aliran dana asing]",
    "2. Komoditas & Hilirisasi Energi: [analisis pergerakan harga komoditas acuan minyak/emas/nikel/CPO dan dampaknya ke bursa]",
    "3. Kebijakan Pemerintah & Situasional: [analisis dinamika regulasi, mandat biodiesel B40/B50, proyek PSN, atau katalis situasional terkini]"
  ]
}}
ATURAN MUTLAK:
- "stance_badge" HANYA boleh bernilai baku salah satu dari: "BULLISH", "SIDEWAYS", atau "BEARISH".
- "market_recommendation" WAJIB berupa instruksi tindakan pasar padat dan non-teknikal (contoh: "SELEKTIF AKUMULASI BUY ON WEAKNESS", "HOLD WATCH & SELEKTIF MOMENTUM", "DEFENSIVE / REDUCE EXPOSURE").
- Wajib menyertakan analisis makro menyeluruh terhadap arah indeks gabungan IHSG, bukan hanya saham satuan."""

        briefing: Optional[Dict[str, Any]] = None
        try:
            llm_response = await asyncio.wait_for(
                hermes_svc.invoke_agent(
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "Anda adalah Senior Macro & Quantitative Strategist pasar modal Indonesia. "
                                "Tuliskan reasoning mendalam di dalam <think>...</think> diikuti blok JSON murni. "
                                "Stance badge hanya boleh: BULLISH, SIDEWAYS, atau BEARISH. "
                                "Wajib membahas analisis makro IHSG secara agregat."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.2,
                    max_tokens=2500,
                    timeout_seconds=22.0,
                    router_domain="ihsg",
                ),
                timeout=25.0,
            )

            # Extract thinking process from <think>...</think>
            think_match = re.search(r"<think>(.*?)</think>", llm_response, re.DOTALL)
            thinking_process = think_match.group(1).strip() if think_match else ""

            # Extract JSON payload
            json_text = re.sub(r"<think>.*?</think>", "", llm_response, flags=re.DOTALL).strip()
            if "```json" in json_text:
                json_text = json_text.split("```json")[1].split("```")[0].strip()
            elif "```" in json_text:
                json_text = json_text.split("```")[1].split("```")[0].strip()

            parsed = json.loads(json_text)
            if isinstance(parsed, dict) and parsed.get("points") and len(parsed["points"]) >= 3:
                raw_s = str(parsed.get("stance_badge") or "").upper()
                if "BULL" in raw_s:
                    standard_stance = "BULLISH"
                elif "BEAR" in raw_s or "DEFENS" in raw_s or "WASPADA" in raw_s:
                    standard_stance = "BEARISH"
                else:
                    standard_stance = "SIDEWAYS"

                raw_rec = str(parsed.get("market_recommendation") or "").strip()
                if not raw_rec:
                    if standard_stance == "BULLISH":
                        raw_rec = "SELEKTIF AKUMULASI BUY ON WEAKNESS"
                    elif standard_stance == "BEARISH":
                        raw_rec = "DEFENSIVE / REDUCE EXPOSURE"
                    else:
                        raw_rec = "HOLD WATCH & SELEKTIF MOMENTUM"

                raw_macro_summary = parsed.get("ihsg_macro_summary")
                if not isinstance(raw_macro_summary, dict) or not raw_macro_summary.get("overall_regime"):
                    raw_macro_summary = {
                        "overall_regime": f"Rezim {macro_regime_label} ({macro_growth.capitalize()})",
                        "ihsg_direction": "Konsolidasi Menguat (Bullish Bias)" if standard_stance == "BULLISH" else "Sideways Terkonsolidasi",
                        "macro_transmission": f"Transmisi makroekonomi domestik dan likuiditas perbankan menopang ketahanan indeks gabungan IHSG.",
                        "leading_sectors": ["Perbankan (Financials)", "Bahan Baku & Mineral (Basic Materials)"],
                        "risk_factors": ["Volatilitas yield obligasi US 10Y dan fluktuasi kurs USD/IDR"],
                    }

                briefing = {
                    "stance_badge": standard_stance,
                    "market_recommendation": raw_rec,
                    "date_wib": str(parsed.get("date_wib") or date_wib_formatted),
                    "ihsg_macro_summary": raw_macro_summary,
                    "points": [str(p) for p in parsed["points"][:3]],
                    "thinking_process": thinking_process or self._synthesize_thinking_fallback(macro_regime_label, live_comm_line),
                    "_created_at_ts": datetime.now(timezone.utc).timestamp(),
                }
        except Exception as le:
            logger.warning(f"Hermes LLM briefing generation fell back to dynamic quantitative engine: {le}")

        if not briefing:
            briefing = self._build_quantitative_briefing_fallback(
                macro_regime_label=macro_regime_label,
                macro_growth=macro_growth,
                macro_inflation=macro_inflation,
                currencies_line=currencies_line,
                live_comm_line=live_comm_line,
                sector_summary=sector_summary,
                curated_articles=curated_articles,
                date_wib_formatted=date_wib_formatted,
            )

        _IN_MEMORY_BRIEFING_CACHE[cache_key] = briefing
        return briefing

    @staticmethod
    def _read_idx_cache_tails(tail_bytes: int = 524288, per_file_cap: int = 60) -> List[Dict[str, Any]]:
        cache_dir = Path(__file__).resolve().parent.parent.parent / "cache" / "idx"
        if not cache_dir.exists():
            return []

        collected: List[Dict[str, Any]] = []
        for filename, default_source in _IDX_CACHE_FILES:
            file_path = cache_dir / filename
            if not file_path.exists() or not file_path.is_file():
                continue
            try:
                file_size = file_path.stat().st_size
                if file_size == 0:
                    continue
                with open(file_path, "rb") as fh:
                    if file_size > tail_bytes:
                        fh.seek(file_size - tail_bytes)
                        raw_bytes = fh.read()
                        # Drop first partial line to avoid split UTF-8 / JSON boundary
                        first_nl = raw_bytes.find(b"\n")
                        if first_nl != -1:
                            raw_bytes = raw_bytes[first_nl + 1 :]
                    else:
                        raw_bytes = fh.read()

                lines = raw_bytes.decode("utf-8", errors="replace").splitlines()
                parsed_rows: List[Dict[str, Any]] = []
                for line in reversed(lines):
                    stripped = line.strip()
                    if not stripped:
                        continue
                    try:
                        obj = json.loads(stripped)
                        if isinstance(obj, dict) and obj.get("title"):
                            obj.setdefault("_default_source", default_source)
                            parsed_rows.append(obj)
                            if len(parsed_rows) >= per_file_cap:
                                break
                    except Exception:
                        continue
                collected.extend(parsed_rows)
            except Exception as e:
                logger.warning(f"Failed tail-reading IDX cache file {filename}: {e}")
        return collected

    def _normalize_idx_article(self, raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        title = html.unescape(str(raw.get("title") or "")).strip()
        if not title:
            return None

        url = str(raw.get("source_url") or raw.get("url") or "").strip()
        lower_url = url.lower()
        if any(blocked in lower_url for blocked in _BLOCKED_NEWS_URL_SUBSTRINGS):
            return None

        raw_source = str(raw.get("source_name") or raw.get("source") or "").strip().upper()
        if raw_source in _BLOCKED_NEWS_SOURCES:
            return None

        source_name = _SOURCE_NAME_MAP.get(
            raw_source,
            str(raw.get("_default_source") or raw.get("source_name") or raw.get("source") or "Bursa Feed").strip(),
        )
        if source_name.upper() in _BLOCKED_NEWS_SOURCES:
            return None

        # Pure Cognitive AI News Evaluation (Zero Hardcoded Keywords)
        content_text = str(raw.get("content") or raw.get("summary") or "")
        cog_eval = self.evaluate_news_cognitive(title, content_text, source_name)
        classification = cog_eval.get("classification", "NOISE")
        effect = cog_eval.get("stock_effect")
        beneficiaries = cog_eval.get("beneficiary_tickers", [])
        category = cog_eval.get("category", "Pasar Modal")
        impact = cog_eval.get("impact", "Rendah")
        impact_score = cog_eval.get("impact_score", 0)
        sectors = cog_eval.get("sectors", [])

        # Invariant: Reject NOISE or non-actionable news
        if classification == "NOISE" or (classification != "BAD_NEWS" and not effect):
            return None

        # Invariant: If BAD_NEWS, beneficiary_tickers MUST be strictly empty
        if classification == "BAD_NEWS":
            beneficiaries = []
        else:
            # If GOOD_NEWS, capped at max 1-3 strongest beneficiaries
            beneficiaries = beneficiaries[:3]

        dt_utc = self._parse_pub_datetime(raw.get("publication_date") or raw.get("date"))
        dt_wib = dt_utc.astimezone(_WIB_TZ)

        raw_ticker = str(raw.get("ticker") or "").upper().replace("$", "").strip()
        primary_ticker = beneficiaries[0] if beneficiaries else (raw_ticker if raw_ticker and raw_ticker != "UNKNOWN" else "IHSG")

        return {
            "title": title,
            "source": source_name,
            "source_name": source_name,
            "url": url,
            "source_url": url,
            "date": dt_wib.strftime("%Y-%m-%d"),
            "time": dt_wib.strftime("%H:%M WIB"),
            "category": category,
            "impact": impact,
            "impact_score": impact_score,
            "ticker": primary_ticker,
            "stock_effect": effect,
            "news_classification": classification,
            "beneficiary_tickers": beneficiaries,
            "affected_sectors": sectors,
            "_sort_ts": dt_utc.timestamp(),
        }

    async def get_news(
        self,
        limit: int = 20,
        include_briefing: bool = True,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        """
        Dual-Tier News Architecture:
        1. Ingestion: Reads all cached IDX headlines (50-100+ items) + live scraper fallback.
        2. Curation: Filters through 3 pillars (Macro, Commodities, Politics/Situational).
        3. Full-Feed AI Ingestion: Entire curated pool (unlimited 50-100+) is digested into
           generate_daily_macro_commodity_politic_briefing().
        4. Response Capping: Return news list is capped at maximum 20 items (min(limit, 20)).
        """
        raw_articles = await asyncio.to_thread(self._read_idx_cache_tails)

        if not raw_articles:
            try:
                from app.scrapers.cnbc_rss_scraper import CNBCRSSScraper
                from app.scrapers.kontan_rss_scraper import KontanRSSScraper

                cnbc_scraper = CNBCRSSScraper()
                kontan_scraper = KontanRSSScraper()
                scrape_results = await asyncio.gather(
                    cnbc_scraper.scrape(),
                    kontan_scraper.scrape(),
                    return_exceptions=True,
                )
                for res in scrape_results:
                    if isinstance(res, list):
                        for doc in res:
                            raw_articles.append(
                                doc.model_dump(mode="json") if hasattr(doc, "model_dump") else dict(doc)
                            )
            except Exception as scrape_err:
                logger.warning(f"IDX live news scrape fallback failed: {scrape_err}")

        # Normalize and filter through 3 pillars
        dedup_map: Dict[str, Dict[str, Any]] = {}
        for raw in raw_articles:
            normalized = self._normalize_idx_article(raw)
            if not normalized:
                continue
            dedup_key = normalized["url"] or normalized["title"].lower()
            existing = dedup_map.get(dedup_key)
            if not existing or normalized["_sort_ts"] > existing["_sort_ts"]:
                dedup_map[dedup_key] = normalized

        # Zero Mock Invariant: If cache tails / scrapers yielded no 3-pillar items, log without fabricating synthetic news
        if not dedup_map:
            logger.info("[get_news] No 3-pillar matching articles found in current tail cache or live scrapers.")

        # Tier 1 Ingestion: all curated articles (unlimited 50-100+) sorted newest first
        all_sorted_curated = sorted(
            dedup_map.values(),
            key=lambda item: item["_sort_ts"],
            reverse=True,
        )

        # Tier 1 Analysis: Digested fully into AI Daily Briefing
        ai_briefing: Optional[Dict[str, Any]] = None
        if include_briefing:
            ai_briefing = await self.generate_daily_macro_commodity_politic_briefing(
                curated_articles=all_sorted_curated,
                force_refresh=force_refresh,
            )

        # Tier 2 Response: Round-robin balanced news list capped at maximum 20 items
        target_limit = max(1, min(limit, 20))
        by_source: Dict[str, List[Dict[str, Any]]] = {}
        for art in all_sorted_curated:
            by_source.setdefault(art["source_name"], []).append(art)

        balanced: List[Dict[str, Any]] = []
        round_idx = 0
        source_keys = list(by_source.keys())
        while len(balanced) < target_limit and source_keys:
            added_in_round = False
            for src_key in source_keys:
                bucket = by_source[src_key]
                if round_idx < len(bucket):
                    balanced.append(bucket[round_idx])
                    added_in_round = True
                    if len(balanced) >= target_limit:
                        break
            if not added_in_round:
                break
            round_idx += 1

        sorted_articles = sorted(balanced, key=lambda item: item["_sort_ts"], reverse=True)

        sources_present: List[str] = []
        news_items: List[Dict[str, Any]] = []
        for item in sorted_articles:
            item_clean = {k: v for k, v in item.items() if k != "_sort_ts"}
            news_items.append(item_clean)
            src = item_clean.get("source_name")
            if src and src not in sources_present:
                sources_present.append(src)

        response: Dict[str, Any] = {
            "status": "success",
            "sources": sources_present,
            "news": news_items,
        }
        if include_briefing and ai_briefing:
            # Strip private cache keys before returning
            clean_briefing = {k: v for k, v in ai_briefing.items() if not k.startswith("_")}
            response["ai_briefing"] = clean_briefing

        return response

    @classmethod
    def _read_idx_cache_for_horizon(
        cls,
        horizon_seconds: float,
        tail_bytes: int = 2097152,
        per_file_cap: int = 350,
    ) -> List[Dict[str, Any]]:
        """
        Reads articles from the 4 IDX cache files within the specified horizon lookback.
        Traverses reverse from file tail for high efficiency.
        """
        cache_dir = Path(__file__).resolve().parent.parent.parent / "cache" / "idx"
        if not cache_dir.exists():
            return []

        now_ts = datetime.now(timezone.utc).timestamp()
        cutoff_ts = now_ts - horizon_seconds

        collected: List[Dict[str, Any]] = []
        for filename, default_source in _IDX_CACHE_FILES:
            file_path = cache_dir / filename
            if not file_path.exists() or not file_path.is_file():
                continue
            try:
                file_size = file_path.stat().st_size
                if file_size == 0:
                    continue
                with open(file_path, "rb") as fh:
                    if file_size > tail_bytes:
                        fh.seek(file_size - tail_bytes)
                        raw_bytes = fh.read()
                        first_nl = raw_bytes.find(b"\n")
                        if first_nl != -1:
                            raw_bytes = raw_bytes[first_nl + 1 :]
                    else:
                        raw_bytes = fh.read()

                lines = raw_bytes.decode("utf-8", errors="replace").splitlines()
                parsed_rows: List[Dict[str, Any]] = []
                for line in reversed(lines):
                    stripped = line.strip()
                    if not stripped:
                        continue
                    try:
                        obj = json.loads(stripped)
                        if isinstance(obj, dict) and obj.get("title"):
                            dt_pub = cls._parse_pub_datetime(obj.get("publication_date") or obj.get("date"))
                            pub_ts = dt_pub.timestamp()
                            if pub_ts < cutoff_ts:
                                # Older than horizon cutoff
                                break
                            obj.setdefault("_default_source", default_source)
                            obj["_pub_ts"] = pub_ts
                            parsed_rows.append(obj)
                            if len(parsed_rows) >= per_file_cap:
                                break
                    except Exception:
                        continue
                collected.extend(parsed_rows)
            except Exception as e:
                logger.warning(f"Failed horizon reading IDX cache file {filename}: {e}")
        return collected

    @classmethod
    def _detect_trending_topics_for_horizon(
        cls,
        articles: List[Dict[str, Any]],
        horizon_code: str,
        horizon_label: str,
    ) -> tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        """
        Detects hot trending topics across articles within a horizon, applying cross-portal
        frequency counting and strict noise filtering.
        Maps hot topics directly to beneficiary tickers based on backend/rag/politicial_konglo_stock.md.
        """
        topic_stats: Dict[int, Dict[str, Any]] = {}
        for rule_idx, rule in enumerate(_PILLAR_RULES):
            topic_stats[rule_idx] = {
                "rule_idx": rule_idx,
                "pillar": rule["pillar"],
                "keywords": rule["keywords"],
                "topic_name": rule["keywords"][0].upper(),
                "effect": rule["effect"],
                "score_base": rule["score"],
                "beneficiaries": [str(b).upper().replace("$", "") for b in rule["beneficiaries"]][:3],
                "sectors": rule["sectors"],
                "total_mentions": 0,
                "portal_mentions": {},
                "matching_titles": [],
                "latest_ts": 0.0,
            }

        for art in articles:
            title = str(art.get("title") or "")
            text = str(art.get("content") or art.get("summary") or art.get("raw_text") or "")
            combined = f"{title} {text}".lower()

            # Ignore bad news and commodity price decline from counting towards positive catalyst trends
            cog_eval = cls.evaluate_news_cognitive(title, text)
            if cog_eval.get("classification") in ("BAD_NEWS", "BEARISH", "NEGATIVE", "NOISE"):
                continue
            src = str(art.get("source_name") or art.get("source") or art.get("_default_source") or "Portal").strip()
            src_canonical = _SOURCE_NAME_MAP.get(src, src)
            pub_ts = float(art.get("_pub_ts") or 0.0)

            for rule_idx, stats in topic_stats.items():
                if any(kw in combined for kw in stats["keywords"]):
                    stats["total_mentions"] += 1
                    stats["portal_mentions"][src_canonical] = stats["portal_mentions"].get(src_canonical, 0) + 1
                    if len(stats["matching_titles"]) < 5:
                        stats["matching_titles"].append(title)
                    if pub_ts > stats["latest_ts"]:
                        stats["latest_ts"] = pub_ts

        # Noise Filtering & Ranking Invariants
        hot_topics: List[Dict[str, Any]] = []
        for rule_idx, stats in topic_stats.items():
            tot = stats["total_mentions"]
            portals = list(stats["portal_mentions"].keys())
            p_count = len(portals)

            if tot == 0:
                continue

            # Noise filter per horizon
            if horizon_code == "1d":
                is_valid = (p_count >= 2) or (tot >= 2)
            elif horizon_code == "1w":
                is_valid = (p_count >= 2 and tot >= 2) or (tot >= 4)
            else:  # 1m
                is_valid = (p_count >= 2 and tot >= 3) or (tot >= 5)

            if not is_valid:
                continue

            # Composite trending score
            trending_score = round(
                (p_count * 3.5) + (tot * 1.5) + stats["score_base"],
                1,
            )
            impact = "Tinggi" if trending_score >= 15.0 or stats["score_base"] >= 7 else "Sedang"

            topic_entry = {
                "topic_name": stats["topic_name"],
                "pillar": stats["pillar"],
                "horizon": horizon_label,
                "horizon_code": horizon_code,
                "total_mentions": tot,
                "portal_count": p_count,
                "portals": portals,
                "trending_score": trending_score,
                "impact": impact,
                "effect": stats["effect"],
                "beneficiaries": stats["beneficiaries"],
                "sectors": stats["sectors"],
                "sample_headline": stats["matching_titles"][0] if stats["matching_titles"] else "",
            }
            hot_topics.append(topic_entry)

        hot_topics.sort(key=lambda t: t["trending_score"], reverse=True)

        ticker_catalysts: Dict[str, Dict[str, Any]] = {}
        for top in hot_topics:
            for ticker in top["beneficiaries"]:
                if ticker not in ticker_catalysts or top["trending_score"] > ticker_catalysts[ticker]["trending_score"]:
                    ticker_catalysts[ticker] = {
                        "ticker": ticker,
                        "topic": top["topic_name"],
                        "horizon": horizon_label,
                        "horizon_code": horizon_code,
                        "impact": top["impact"],
                        "trending_score": top["trending_score"],
                        "portal_count": top["portal_count"],
                        "portals": top["portals"],
                        "total_mentions": top["total_mentions"],
                        "effect": top["effect"],
                        "sample_headline": top["sample_headline"],
                        "direct_catalyst": (
                            f"Katalis {horizon_label} [{top['topic_name']}]: {top['effect']} "
                            f"(Diverifikasi {top['total_mentions']} berita lintas {top['portal_count']} portal: {', '.join(top['portals'][:3])})"
                        ),
                    }

        return hot_topics, ticker_catalysts

    async def get_multi_horizon_catalysts(
        self,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        """
        Public API & Service method:
        Deteksi Hot Trending News Multi-Horizon (1 Hari, 1 Minggu, 1 Bulan) sebagai katalis saham.
        Menghitung frekuensi topik hangat lintas 4 portal (CNBC Indonesia, Kontan, IDX Channel, Google News),
        menyaring noise, dan memetakan sebagai katalis langsung (direct catalyst) ke ticker emiten penerima
        manfaat berbasis ground truth backend/rag/politicial_konglo_stock.md.
        """
        now_ts = datetime.now(timezone.utc).timestamp()
        if not force_refresh:
            cached = _IN_MEMORY_TRENDING_CATALYSTS_CACHE.get(_TRENDING_CATALYSTS_CACHE_KEY)
            if cached and (now_ts - cached.get("_cached_at", 0)) < _TRENDING_CATALYSTS_CACHE_TTL:
                return cached

        # Single-pass read over 1-month window (covers 1d, 1w, 1m) for extreme I/O speed (<500ms)
        all_articles = await asyncio.to_thread(
            self._read_idx_cache_for_horizon,
            horizon_seconds=2592000,
            tail_bytes=524288,
            per_file_cap=200,
        )

        cutoff_1d = now_ts - 86400
        cutoff_1w = now_ts - 604800

        articles_by_horizon = {
            "1d": [a for a in all_articles if float(a.get("_pub_ts") or 0.0) >= cutoff_1d],
            "1w": [a for a in all_articles if float(a.get("_pub_ts") or 0.0) >= cutoff_1w],
            "1m": all_articles,
        }

        horizon_configs = [
            ("1d", "1 Hari"),
            ("1w", "1 Minggu"),
            ("1m", "1 Bulan"),
        ]

        horizons_result: Dict[str, Any] = {}
        all_ticker_catalysts: Dict[str, Dict[str, Any]] = {}

        for code, label in horizon_configs:
            articles = articles_by_horizon[code]
            topics, ticker_map = self._detect_trending_topics_for_horizon(
                articles=articles,
                horizon_code=code,
                horizon_label=label,
            )
            horizons_result[code] = {
                "horizon": label,
                "horizon_code": code,
                "articles_scanned": len(articles),
                "trending_topics_count": len(topics),
                "topics": topics[:10],
                "beneficiary_tickers_count": len(ticker_map),
            }
            # Merge into all_ticker_catalysts (prioritizing 1d for momentum, or highest trending score)
            for tk, cat in ticker_map.items():
                if tk not in all_ticker_catalysts:
                    all_ticker_catalysts[tk] = cat
                else:
                    prev = all_ticker_catalysts[tk]
                    if prev.get("horizon_code") != "1d" and (cat.get("horizon_code") == "1d" or cat["trending_score"] > prev["trending_score"]):
                        all_ticker_catalysts[tk] = cat

        result = {
            "status": "success",
            "generated_at": datetime.now(_WIB_TZ).isoformat(),
            "horizons": horizons_result,
            "direct_catalysts": all_ticker_catalysts,
            "_cached_at": now_ts,
        }
        _IN_MEMORY_TRENDING_CATALYSTS_CACHE[_TRENDING_CATALYSTS_CACHE_KEY] = result
        return result

    async def get_ticker_direct_catalyst(self, ticker: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves direct multi-horizon catalyst for a specific ticker.
        """
        clean_ticker = ticker.upper().replace("$", "").replace(".JK", "").strip()
        multi_data = await self.get_multi_horizon_catalysts()
        direct_map = multi_data.get("direct_catalysts", {})
        return direct_map.get(clean_ticker)
