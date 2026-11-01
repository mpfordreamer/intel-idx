"""
Official Indonesia Stock Exchange (IDX / BEI) Universe & Intelligence Engine.
Guarantees zero false alerts for non-stock words (HIGH, LAGI, REPO, MSCI)
and resolves ambiguity between tickers and common Indonesian words (PADA, BISA, EMAS).
"""

from __future__ import annotations

import json
from pathlib import Path

# 1. Master Official BEI Ticker Universe (951 officially listed stocks)
_TICKERS_FILE = Path(__file__).parent / "idx_tickers.json"

if _TICKERS_FILE.exists():
    try:
        with open(_TICKERS_FILE, "r", encoding="utf-8") as _f:
            OFFICIAL_IDX_TICKERS: frozenset[str] = frozenset(json.load(_f))
    except Exception:
        OFFICIAL_IDX_TICKERS = frozenset()
else:
    OFFICIAL_IDX_TICKERS = frozenset()

# 2. Ambiguity Guard: Real IDX Tickers that coincide with common words in Indonesian/English.
# These tickers MUST NEVER be extracted simply because the plain word appears in text or headline.
# They require explicit syntax: (TICKER), [TICKER], $TICKER, or TICKER Tbk.
AMBIGUOUS_IDX_TICKERS: frozenset[str] = frozenset({
    # Common Indonesian prepositions, pronouns, nouns & verbs that match real IDX tickers
    "PADA", "DEWI", "JAYA", "NUSA", "ASRI", "INDO", "AYAM", "GULA", "IKAN",
    "ROTI", "KOPI", "TAXI", "BANK", "BEER", "CARE", "CASH", "TRUE", "SAFE",
    "FAST", "GOOD", "HOME", "LIFE", "LIVE", "STAR", "WOOD", "BOAT", "BOBA",
    "BOLA", "BOSS", "BULL", "CAMP", "CARS", "CITY", "COAL", "DATA", "DEAL",
    "DEPO", "EAST", "EDGE", "FILM", "FIRE", "FISH", "FOOD", "GOLF", "GOLD",
    "HERO", "HILL", "HOKI", "HOPE", "ICON", "IDEA", "KING", "KOTA", "LAND",
    "LION", "LUCK", "MAIN", "MICE", "MIDI", "MINA", "MIRA", "NAIK", "NICE",
    "NINE", "OILS", "PACK", "PADI", "PART", "PLAN", "POOL", "PORT", "PURA",
    "PURE", "PURI", "REAL", "ROCK", "RODA", "SAGE", "SAME", "SOCI", "SOFA",
    "SOLA", "SOUL", "SWAT", "TAMA", "TAMU", "TARA", "TECH", "TOOL", "TOPS",
    "TOYS", "UANG", "UNIT", "VAST", "WINE", "WINR", "WINS", "ZONE",
})

# Words that look like tickers but are strictly commodities, indices, or common noise
NON_TICKER_STOPWORDS: frozenset[str] = frozenset({
    "EMAS", "GOLD", "PERAK", "NSIK", "SAHAM", "EMITEN", "BURSA", "PASAR",
    "IHSG", "LQ45", "IDX30", "KOMPAS100", "MSCI", "REPO", "HIGH", "LAGI",
    "DARI", "KITA", "BISA", "SAAT", "AKAN", "KAMI", "MAKA", "LAIN", "IKUT",
    "LALU", "AGAR", "BAGI", "JUGA", "HANYA", "LEBIH", "SUDAH", "TELAH", "DEPAN",
    "KEMARIN", "BESOK", "TAHUN", "BULAN", "HARI", "PUKUL", "NILAI", "TOTAL",
    "DANA", "AKSI", "KASUS", "SIAP", "BORONG", "JUAL", "BELI", "LEPAS",
    "TURUN", "ANJLOK", "TERUS", "DROP", "FLOW", "PEAK", "NEWS", "INFO", "CORP",
    "HSC", "UMA", "SUSPENSI", "DIVIDEN", "RUPS", "RUPSLB", "RIGHTS", "ISSUE",
})

# 3. Popular Company & Bank Name Aliases in Indonesian Financial Media
COMMON_COMPANY_ALIASES: dict[str, str] = {
    # Big Banks
    "BRI": "BBRI",
    "BANK BRI": "BBRI",
    "BCA": "BBCA",
    "BANK BCA": "BBCA",
    "MANDIRI": "BMRI",
    "BANK MANDIRI": "BMRI",
    "BNI": "BBNI",
    "BANK BNI": "BBNI",
    "BTN": "BBTN",
    "BANK BTN": "BBTN",
    "BSI": "BRIS",
    "BANK BSI": "BRIS",
    "DANAMON": "BDMN",
    "BANK DANAMON": "BDMN",
    "PANIN": "PNBN",
    "BANK PANIN": "PNBN",
    "CIMB NIAGA": "BNGA",
    "BANK PERMATA": "BNLI",

    # Major Conglomerates & Blue Chips
    "ASTRA": "ASII",
    "ASTRA INTERNATIONAL": "ASII",
    "TELKOM": "TLKM",
    "TELKOM INDONESIA": "TLKM",
    "INDOSAT": "ISAT",
    "INDOSAT OOREDOO": "ISAT",
    "XL AXIATA": "EXCL",
    "ANTAM": "ANTM",
    "ANEKA TAMBANG": "ANTM",
    "BUKALAPAK": "BUKA",
    "GOTO": "GOTO",
    "GOJEK TOKOPEDIA": "GOTO",
    "UNILEVER": "UNVR",
    "INDOFOOD": "INDF",
    "INDOFOOD CBP": "ICBP",
    "SEMEN INDONESIA": "SMGR",
    "INDAH KIAT": "INKP",
    "TJIWI KIMIA": "TKIM",
    "BARITO PACIFIC": "BRPT",
    "BARITO RENEWABLES": "BREN",
    "CHANDRA ASRI": "TPIA",
    "PETROSEA": "PTRO",
    "BUMI RESOURCES": "BUMI",
    "BUMI MINERALS": "BRMS",
    "BUMI RESOURCES MINERALS": "BRMS",
    "ENERGI MEGA PERSADA": "ENRG",
    "MEDCO ENERGI": "MEDC",
    "ADARO ENERGY": "ADRO",
    "ADARO MINERALS": "ADMR",
    "ADARO ANDALAN": "AADI",
    "BAYAN RESOURCES": "BYAN",
    "BUKIT ASAM": "PTBA",
    "MERDEKA COPPER": "MDKA",
    "MERDEKA BATTERY": "MBMA",
    "AMMAN MINERAL": "AMMN",
    "VALE INDONESIA": "INCO",
    "TIMAH": "TINS",
    "HARUM ENERGY": "HRUM",
    "INDOMOBIL": "IMAS",
    "MITRA ADIPERKASA": "MAPI",
    "SUMMARECON": "SMRA",
    "BUMI SERPONG DAMAI": "BSDE",
    "CIPUTRA": "CTRA",
    "PAKUWON": "PWON",
    "PANIN FINANCIAL": "PNLF",
    "SARATOGA": "SRTG",
    "PERTAMINA GEOTHERMAL": "PGEO",
    "JASA MARGA": "JSMR",
    "KALBE FARMA": "KLBF",
    "KIMIA FARMA": "KAEF",
    "SIDO MUNCUL": "SIDO",
    "MAYORA": "MYOR",
    "CHAROEN POKPHAND": "CPIN",
    "JAPFA": "JPFA",
}


def is_official_idx_ticker(ticker: str | None) -> bool:
    """Validates if candidate ticker is an official 4-letter stock listed on BEI."""
    if not ticker or not isinstance(ticker, str):
        return False
    clean = ticker.upper().replace("$", "").strip()
    return clean in OFFICIAL_IDX_TICKERS


def is_ambiguous_idx_ticker(ticker: str | None) -> bool:
    """Checks if a ticker collides with everyday words and needs explicit syntax formatting."""
    if not ticker:
        return False
    clean = ticker.upper().replace("$", "").strip()
    return clean in AMBIGUOUS_IDX_TICKERS or clean in NON_TICKER_STOPWORDS
