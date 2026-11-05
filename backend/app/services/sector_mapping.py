import re
from typing import Any

from app.services.idx_universe import (
    OFFICIAL_IDX_TICKERS,
    AMBIGUOUS_IDX_TICKERS,
    NON_TICKER_STOPWORDS,
    COMMON_COMPANY_ALIASES,
    is_official_idx_ticker,
    is_ambiguous_idx_ticker,
)


# =====================================================================
# MULTI-MARKET SECTOR TAXONOMY
# 1. COMMODITY SECTORS (Expanded: Tin, Aluminium, Copper, Nickel, Gold, Oil, Coal, etc.)
# 2. S&P 500 & GLOBAL SECTORS (Semis, Big Tech, US Banks, Defense, Macro)
# 3. IDX-IC 11 OFFICIAL SECTORS
# =====================================================================

COMMODITY_TAXONOMY = {
    "tin": {
        "name": "Timah",
        "keywords": ["timah", "tin", "lme-tin", "rkab timah", "smelter timah", "balok timah"],
        "tickers": ["TINS"],
    },
    "aluminium": {
        "name": "Aluminium",
        "keywords": ["aluminium", "aluminum", "lme-alu", "smelter aluminium", "bauxite", "bauksit"],
        "tickers": ["INAI", "ALMI", "ALUM"],
    },
    "copper": {
        "name": "Tembaga",
        "keywords": ["tembaga", "copper", "konsentrat tembaga", "lme-copper", "hg1!", "cper"],
        "tickers": ["AMMN", "MDKA", "CPER", "FCX", "SCCO"],
    },
    "nickel": {
        "name": "Nikel",
        "keywords": ["nikel", "nickel", "lme-nickel", "feronikel", "npi", "baterai nikel", "hpal"],
        "tickers": ["INCO", "ANTM", "NCKL", "MBMA", "NICL", "VALE"],
    },
    "gold_silver": {
        "name": "Emas & Logam Mulia (XAU/USD)",
        "keywords": ["emas", "gold", "xau", "xauusd", "antam emas", "perak", "silver", "xag", "xagusd", "bullion", "safe haven", "gld", "slv", "spot gold"],
        "tickers": ["ANTM", "MDKA", "BRMS", "ARCI", "PSAB", "GLD", "SLV", "GDX", "IAU", "XAUUSD", "XAGUSD"],
    },
    "crude_oil": {
        "name": "Minyak Mentah",
        "keywords": ["minyak mentah", "crude oil", "brent", "wti", "opec", "lifting minyak", "harga minyak", "uso"],
        "tickers": ["MEDC", "ENRG", "ELSA", "RUIS", "USO", "BNO", "CL1!", "BRN1!"],
    },
    "coal": {
        "name": "Batu Bara",
        "keywords": ["batu bara", "batubara", "coal", "newcastle", "ici", "dmo batu bara"],
        "tickers": ["ADRO", "PTBA", "ITMG", "BUMI", "BYAN", "INDY", "HRUM", "DOID"],
    },
    "natural_gas": {
        "name": "Gas Alam",
        "keywords": ["gas alam", "natural gas", "lng", "lpg", "pipanisasi gas", "ung"],
        "tickers": ["PGAS", "RAJA", "UNG"],
    },
    "lithium_battery": {
        "name": "Litium & Mineral Baterai",
        "keywords": ["litium", "lithium", "battery metals", "ev battery", "katoda", "lit etf"],
        "tickers": ["ALB", "SQM", "LIT"],
    },
    "uranium_nuclear": {
        "name": "Uranium & Energi Nuklir",
        "keywords": ["uranium", "nuklir", "nuclear energy", "reaktor nuklir", "ura etf"],
        "tickers": ["CCJ", "URA"],
    },
    "cpo": {
        "name": "Kelapa Sawit",
        "keywords": ["cpo", "kelapa sawit", "sawit", "palm oil", "crude palm oil", "biodiesel", "b35", "b40", "mdex"],
        "tickers": ["AALI", "LSIP", "TAPG", "DSNG", "SSMS", "SIMP"],
    },
    "bitcoin": {
        "name": "Bitcoin & Crypto Macro",
        "keywords": ["bitcoin", "btc", "halving", "etf btc", "crypto", "digital gold", "satoshi"],
        "tickers": ["BTCUSD", "IBIT", "FBTC", "BITO", "MSTR", "COIN"],
    },
}

COMMODITY_BENCHMARK_US_ETFS: dict[str, list[str]] = {
    "crude_oil": ["$USO", "$XLE", "$BNO"],
    "natural_gas": ["$UNG"],
    "gold_silver": ["$GLD", "$SLV", "$GDX", "$IAU"],
    "copper": ["$CPER", "$COPX"],
    "nickel": ["$VALE", "$DBB"],
    "tin": ["$DBB"],
    "aluminium": ["$DBB"],
    "coal": ["$XLE", "$AMLP"],
    "lithium_battery": ["$LIT"],
    "uranium_nuclear": ["$URA", "$URNM"],
    "cpo": ["$DBA"],
    "bitcoin": ["$IBIT", "$FBTC", "$BITO", "$MSTR", "$COIN"],
}

SP500_TAXONOMY = {
    "us_broad_market_etfs": {
        "name": "US Broad Market & Benchmark ETFs",
        "keywords": ["s&p 500", "sp500", "nasdaq", "dow jones", "russell 2000", "wall street", "benchmark index", "broad market"],
        "tickers": ["SPY", "VOO", "QQQ", "DIA", "IWM", "^GSPC", "^IXIC", "^DJI"],
    },
    "us_semiconductors": {
        "name": "US Semiconductors & AI Hardware",
        "keywords": ["semiconductor", "semikonduktor", "chip", "gpu", "ai hardware", "foundry", "wafer", "chipmaker", "smh", "soxx"],
        "tickers": ["NVDA", "TSM", "AMD", "AVGO", "ASML", "QCOM", "INTC", "MU", "SMH", "SOXX"],
    },
    "us_mega_tech": {
        "name": "US Mega Tech & Cloud Platforms",
        "keywords": ["cloud computing", "hyperscaler", "enterprise ai", "software", "cybersecurity", "big tech", "xlk", "xlc"],
        "tickers": ["MSFT", "AAPL", "AMZN", "GOOGL", "GOOG", "META", "CRWD", "PANW", "XLK", "XLC"],
    },
    "us_financials": {
        "name": "US Mega Banks & Financial Services",
        "keywords": ["wall street banks", "investment banking", "net interest income", "credit loss provision", "xlf"],
        "tickers": ["JPM", "BAC", "WFC", "GS", "MS", "C", "XLF"],
    },
    "us_energy": {
        "name": "US Energy & Oil Majors",
        "keywords": ["us energy", "exxonmobil", "chevron", "conocophillips", "xle"],
        "tickers": ["XOM", "CVX", "COP", "SLB", "EOG", "XLE"],
    },
    "us_defense": {
        "name": "US Aerospace & Defense",
        "keywords": ["aerospace", "defense", "military contract", "pentagon", "pertahanan as", "xli"],
        "tickers": ["LMT", "RTX", "BA", "NOC", "GD", "XLI"],
    },
    "us_macro": {
        "name": "US Macro, The Fed & Treasury Yields",
        "keywords": ["cpi", "inflation", "federal reserve", "the fed", "kevin warsh", "donald trump", "trade tariffs", "treasury yield", "bond market", "us dollar", "dxy", "tlt", "uup"],
        "tickers": ["TLT", "UUP", "DXY", "^TNX", "^FVX", "^TYX"],
    },
}

IDX_TAXONOMY = {
    "financials": {
        "name": "Keuangan (Financials - Big Banks)",
        "keywords": ["bank", "perbankan", "kredit", "dpk", "nim", "npl", "bunga pinjaman", "ojk"],
        "tickers": ["BBCA", "BBRI", "BMRI", "BBNI", "BBTN", "BRIS", "BDMN"],
    },
    "energy": {
        "name": "Energi (Energy)",
        "keywords": ["energi", "migas", "eksplorasi migas", "tambang energi"],
        "tickers": ["ADRO", "PTBA", "PGAS", "MEDC", "AKRA", "ITMG", "BUMI"],
    },
    "basic_materials": {
        "name": "Barang Baku (Basic Materials)",
        "keywords": ["barang baku", "industri dasar", "petrokimia", "smelter"],
        "tickers": ["ANTM", "MDKA", "TPIA", "INCO", "AMMN", "BRPT", "INKP"],
    },
    "healthcare": {
        "name": "Kesehatan & Farmasi (Healthcare)",
        "keywords": ["kesehatan", "rumah sakit", "farmasi", "obat", "rawat inap", "bpjs kesehatan"],
        "tickers": ["MIKA", "HEAL", "SILO", "KLBF", "PRDA", "SRAJ"],
    },
    "technology": {
        "name": "Teknologi (Technology)",
        "keywords": ["teknologi", "fintech", "e-commerce", "data center", "startup", "ride hailing"],
        "tickers": ["GOTO", "BUKA", "EMTK", "DCII", "BELI", "WIFI"],
    },
    "infrastructure": {
        "name": "Infrastruktur (Infrastructure & Telco)",
        "keywords": ["infrastruktur", "telekomunikasi", "jalan tol", "menara telekomunikasi", "fiber optik"],
        "tickers": ["TLKM", "ISAT", "EXCL", "TOWR", "TBIG", "JSMR"],
    },
    "consumer_non_cyclical": {
        "name": "Konsumer Primer (Consumer Non-Cyclical / FMCG)",
        "keywords": ["fmcg", "makanan minuman", "sembako", "ritel pangan", "unggas", "poultry"],
        "tickers": ["ICBP", "INDF", "UNVR", "MYOR", "AMRT", "CMRY", "CPIN"],
    },
    "consumer_cyclical": {
        "name": "Konsumer Non-Primer (Consumer Cyclical / Otomotif & Ritel)",
        "keywords": ["otomotif", "kendaraan", "ritel gaya hidup", "elektronik rumah tangga"],
        "tickers": ["ASII", "ACES", "MAPI", "ERAA", "AUTO"],
    },
    "industrials": {
        "name": "Perindustrian (Industrials)",
        "keywords": ["perindustrian", "alat berat", "manufaktur", "komponen"],
        "tickers": ["UNTR", "ARNA", "MARK"],
    },
    "properties": {
        "name": "Properti & Real Estat (Properties)",
        "keywords": ["properti", "real estat", "perumahan", "lahan industri", "marketing sales"],
        "tickers": ["BSDE", "CTRA", "PWON", "SMRA", "ASRI", "DMAS"],
    },
    "transportation": {
        "name": "Transportasi & Logistik (Transportation)",
        "keywords": ["transportasi", "logistik", "pelayaran", "kontainer", "maskapai", "kargo"],
        "tickers": ["SMDR", "TMAS", "GIAA", "ASSA", "BIRD"],
    },
}

GLOBAL_SOURCES = {
    "YAHOO_FINANCE_REALTIME",
    "YAHOO_FINANCE",
    "TRADINGVIEW_REALTIME",
    "CNBC_GLOBAL",
    "CNBC_US",
    "MARKETWATCH",
}
DOMESTIC_SOURCES = {
    "IDX_DISCLOSURE",
    "CNBC_INDONESIA",
    "CNBC_MARKET_RSS",
    "CNBC_ID",
    "KONTAN",
    "GOOGLE_NEWS",
    "IDXCHANNEL_MARKET_NEWS",
    "IDN_FINANCIALS",
    "IPOT_NEWS",
}


def classify_document_to_sectors(
    title: str,
    text: str,
    ticker: str,
    source_name: str | None = None,
) -> list[tuple[str, str, str]]:
    """
    Classifies a news document into one or more sectors across the 3 pillars:
    Returns a list of tuples: (pillar_category, sector_key, sector_display_name)
    where pillar_category is one of: "commodity", "sp500", "idx".

    Enforces strict isolation:
    - Global sources (Yahoo Finance, TradingView, CNBC Global) are never mapped to "idx".
    - Domestic sources (IDX, CNBC ID, Kontan, Google News) are never mapped to "sp500".
    """
    matches: list[tuple[str, str, str]] = []
    combined_content = f"{title} {text} {ticker}".lower()

    # Helper matcher
    def match_item(info: dict[str, Any]) -> bool:
        tickers = info.get("tickers", [])
        if ticker.upper() in [t.upper() for t in tickers]:
            return True
        for t in tickers:
            if re.search(r"\b" + re.escape(t.lower()) + r"\b", combined_content):
                return True
        for kw in info.get("keywords", []):
            if re.search(r"\b" + re.escape(kw) + r"\b", combined_content):
                return True
        return False

    # 1. Check Commodity Taxonomy (Always evaluated across domestic & global)
    for key, info in COMMODITY_TAXONOMY.items():
        if match_item(info):
            matches.append(("commodity", key, info["name"]))

    # 2. Check S&P 500 Taxonomy (Only if not strictly a domestic source)
    if source_name not in DOMESTIC_SOURCES:
        for key, info in SP500_TAXONOMY.items():
            if match_item(info):
                matches.append(("sp500", key, info["name"]))

    # 3. Check IDX Taxonomy (Only if not strictly a global source)
    if source_name not in GLOBAL_SOURCES:
        for key, info in IDX_TAXONOMY.items():
            if match_item(info):
                matches.append(("idx", key, info["name"]))

    return matches


# =====================================================================
# STRICT MARKET ISOLATION & PURITY GUARDS
# =====================================================================
INDONESIAN_MARKET_MARKERS = re.compile(
    r"\b(?:tbk|perseroan|bursa efek indonesia|idx:|bei|ojk|ihsg|rupiah|pasar reguler|pasar negosiasi)\b|\bpt\s+[a-z0-9]+",
    re.IGNORECASE,
)

INDONESIAN_KONGLO_MARKERS = re.compile(
    r"\b(?:prajogo|barito|chandra asri|bren|salim|indofood|djarum|hartono|bakrie|bumi|brms|aguan|agung sedayu|panin|mukmin ali|hermanto tanoko|sukanto tanoto|boy thohir|tahir|sinarmas|cdia)\b",
    re.IGNORECASE,
)

US_MACRO_KEYWORDS = [
    "the fed", "federal reserve", "jerome powell", "fomc", "cpi", "ppi", "inflation",
    "treasury yield", "bond yield", "dxy", "us dollar", "dollar index", "trade tariff",
    "tariffs", "wall street", "s&p 500", "sp500", "nasdaq", "dow jones", "russell 2000",
    "crude oil", "brent", "wti", "natural gas", "gold", "silver", "copper", "aluminum",
    "semiconductor", "big tech", "interest rate", "us stocks", "kevin warsh", "trump",
]


def is_indonesian_market_content(title: str, text: str = "", symbols: list[str] | None = None) -> bool:
    """
    Returns True if the content is identified as an Indonesian domestic stock or corporate disclosure.
    Strictly used to prevent domestic Indonesian news from leaking into US/Global pipelines.
    """
    if symbols:
        for s in symbols:
            s_upper = s.upper()
            if s_upper.startswith("IDX:") or s_upper.endswith(".JK") or s_upper.endswith(".ID"):
                return True

    combined = f"{title} {text}"
    if INDONESIAN_MARKET_MARKERS.search(combined):
        return True
    if INDONESIAN_KONGLO_MARKERS.search(combined):
        return True

    return False


def is_valid_us_or_global_macro(title: str, text: str = "", symbols: list[str] | None = None) -> bool:
    """
    Validates whether an article qualifies as a genuine US Macro, S&P 500, or Global Commodity topic.
    """
    combined = f"{title} {text}".lower()
    for kw in US_MACRO_KEYWORDS:
        if re.search(r"\b" + re.escape(kw) + r"\b", combined):
            return True

    if symbols:
        us_exchanges = {"NASDAQ", "NYSE", "AMEX", "CBOE", "COMEX", "NYMEX", "LME", "CBOT", "ICE"}
        for s in symbols:
            parts = s.split(":")
            if len(parts) == 2 and parts[0].upper() in us_exchanges:
                return True

    return False


# =====================================================================
# FOREIGN EXCHANGE & REGIONAL NON-US MARKET DEFINITIONS
# =====================================================================

FOREIGN_EXCHANGE_SUFFIXES: tuple[str, ...] = (
    ".L", ".IL", ".LS",                 # London / UK (LSE)
    ".TO", ".V", ".CN",                 # Toronto / TSX / TSX-V (Canada)
    ".DE", ".F", ".BE", ".STU",         # Germany (Frankfurt, Xetra, Berlin)
    ".PA", ".AS", ".BR", ".MC", ".MI",  # Euronext (Paris, Amsterdam, Brussels, Madrid, Milan)
    ".SW", ".VI",                       # Swiss (SIX), Vienna
    ".ST", ".OL", ".CO", ".HE",         # Nordic (Stockholm, Oslo, Copenhagen, Helsinki)
    ".HK",                              # Hong Kong (HKEX)
    ".SS", ".SZ",                       # China (Shanghai, Shenzhen)
    ".TW", ".TWO",                      # Taiwan (TWSE)
    ".KS", ".KQ",                       # South Korea (KOSPI, KOSDAQ)
    ".T",                               # Japan (Tokyo / TSE)
    ".AX", ".NZ",                       # Australia (ASX), New Zealand (NZX)
    ".BO", ".NS",                       # India (BSE, NSE)
    ".SA",                              # Brazil (B3)
    ".TA",                              # Israel (TASE)
    ".JK", ".ID",                       # Indonesia (IDX)
)

NON_US_EXCHANGE_PREFIXES: set[str] = {
    "KRX", "TYO", "TSE", "HKEX", "LSE", "FWB", "XETRA", "ASX",
    "SSE", "SZSE", "BOM", "NSE", "TSX", "TSXV", "SGX", "B3", "MOEX",
    "TWSE", "SIX", "EURONEXT", "JSE", "TASE", "NZX", "BSE"
}

NON_US_MARKET_KEYWORDS: list[str] = [
    # Asian Markets & Bourses
    "asian stocks", "asia-pacific stocks", "asian shares", "asian markets", "asian tech",
    "tokyo stocks", "tokyo shares", "nikkei", "topix", "kospi", "kosdaq", "seoul shares", "korean stocks",
    "hang seng", "shanghai composite", "csi 300", "taiwan taiex", "sensex",
    "nifty 50", "asx 200", "australian shares", "singapore sti",
    # European Markets & Bourses
    "european stocks", "european shares", "european markets", "stoxx 600",
    "ftse 100", "ftse 250", "dax 40", "cac 40", "ibex 35", "ftse mib",
    "london stocks", "frankfurt shares", "paris stocks", "european central bank",
    "ecb policy", "bank of england", "bank of japan", "people's bank of china",
    # Canadian & Regional Bourses
    "toronto stock exchange", "tsx", "tsx venture",
    # Foreign Institutions, Grants & Regional Regulatory
    "eu innovation fund", "european commission", "european parliament", "brussels subsidy",
    "eu green deal", "metlen",
]

NON_US_CURRENCY_PATTERNS = re.compile(
    r"(?:€|£|C\$|A\$|¥|EUR\b|Euro\b|GBP\b|pence\b|CAD\b|AUD\b|JPY\b|KRW\b)",
    re.IGNORECASE,
)


def is_non_us_global_market(title: str, symbols: list[str] | None = None, text: str = "") -> bool:
    """
    Detects whether an article or symbols belong to foreign non-US markets
    (European, Asian, Canadian, UK, etc.).
    """
    combined = f"{title} {text}".lower()

    # 1. Check for foreign regional market keywords
    for kw in NON_US_MARKET_KEYWORDS:
        if kw in combined:
            return True

    # 2. Check for foreign currency markers (e.g. €126 million, £50 million, etc.)
    if NON_US_CURRENCY_PATTERNS.search(combined):
        if any(term in combined for term in [
            "eu innovation fund", "european union", "in europe", "uk ", "london",
            "canada", "toronto", "estonia", "germany", "france", "paris", "frankfurt"
        ]):
            return True

    # 3. Check symbols for non-US exchange prefixes and suffixes
    if symbols:
        for s in symbols:
            s_upper = s.upper().strip()
            # Check prefixes like TSX:NEO, LSE:MTLN, KRX:SKHY
            parts = s_upper.split(":")
            if len(parts) == 2 and parts[0] in NON_US_EXCHANGE_PREFIXES:
                return True
            # Check suffixes like MTLN.L, NEO.TO, 005930.KS
            if s_upper.endswith(FOREIGN_EXCHANGE_SUFFIXES):
                return True

    return False


def is_pure_us_alert(ticker: str, title: str, raw_text: str = "", extracted_data: dict[str, Any] | None = None) -> bool:
    """
    Pre-broadcast gatekeeper for BROADCAST_CHAT_ID_SP500.
    Guarantees zero tolerance against Indonesian corporate news AND foreign non-US regional news.
    """
    # 1. Reject if ticker fails single-stock validator
    if not is_valid_single_stock_ticker(ticker):
        return False

    # 2. Reject if ticker has any foreign exchange suffix (e.g. MTLN.L, NEO.TO)
    ticker_clean = ticker.upper().strip()
    if ticker_clean.endswith(FOREIGN_EXCHANGE_SUFFIXES):
        return False

    # 3. Reject if content is Indonesian market
    if is_indonesian_market_content(title=title, text=raw_text):
        return False
    if extracted_data:
        investor = str(extracted_data.get("investor_or_group") or "")
        if INDONESIAN_KONGLO_MARKERS.search(investor):
            return False

    # 4. Reject if content is non-US global market (European, Asian, Canadian, etc.)
    if is_non_us_global_market(title=title, text=raw_text):
        return False

    return True


# =====================================================================
# STRICT SINGLE-STOCK TICKER VALIDATION
# Rejects pseudo-tickers ($GLOBAL_MACRO), commodity futures ($GC),
# foreign indices ($KOSPI), currencies ($DXY), and noise words.
# =====================================================================

NON_STOCK_TICKER_BLACKLIST: set[str] = {
    # 1. Pseudo-tickers
    "GLOBAL_MACRO", "GLOBAL", "MACRO", "COMMODITY", "COMMODITIES",
    "GENERAL", "MARKET", "WALLSTREET", "UNKNOWN", "N/A", "NONE",

    # 2. Commodity Futures Symbols
    "GC", "SI", "CL", "NG", "HG", "PA", "PL", "ZC", "ZS", "ZW",
    "KC", "CT", "SB", "CC", "LBS", "NQ", "ES", "ZB", "ZN", "YM",
    "RTY", "TNX", "TYX", "FVX",

    # 3. Currencies & Crypto Symbols
    "DXY", "USD", "EUR", "GBP", "JPY", "CNY", "SGD", "AUD", "CAD",
    "CHF", "NZD", "IDR", "BTC", "ETH", "USDT", "USDC", "XRP", "SOL", "BNB", "DOGE",

    # 4. Market Indices & Benchmark Providers (Global & Domestic)
    "MSCI", "FTSE", "KOSPI", "NIKKEI", "N225", "DAX", "CAC", "HANGSENG", "HSI",
    "SENSEX", "NIFTY", "BIST", "MOEX", "TAIEX", "STI", "VIX", "SPX",
    "DJI", "IXIC", "RUT", "IHSG", "LQ45", "COMPOSITE", "IDX30", "KOMPAS100",
    "BISNIS27", "PEFINDO", "SRBI", "SVBI", "SBN", "SUN", "SBSN",

    # 5. Financial Transaction Types & Debt Instruments
    "REPO", "REPOS", "SUKUK", "OBLIGASI", "BOND", "BONDS", "YIELD", "KREDIT",
    "DEBT", "LOAN", "SWAP", "FOREX", "MUTUAL", "REKSA",

    # 6. Regulators, Government & Institutional Abbreviations
    "BANK", "BEI", "IDX", "OJK", "FED", "FOMC", "ECB", "BOJ", "BI",
    "APBN", "BUMN", "BUMD", "RUPS", "RUPST", "RUPSLB", "IPO", "PT", "TBK",
    "SAHAM", "EMITEN", "KBLI", "NPWP", "NIB", "PPN", "PPH", "BPJS", "KPK", "DPR",

    # 7. Common Indonesian Financial & Market Words (4-Letter All-Caps)
    # NOTE: Genuine listed tickers like CUAN (PT Petrindo Jaya Kreasi Tbk), LABA, POIN, AKSI
    # are strictly omitted so they can be parsed and dispatched as valid stocks.
    "DANA", "RUGI", "ARUS", "KURS", "SUKU", "PASAR", "BURSA",
    "MODAL", "EMISI", "DIVI", "NETO", "BRUTO", "UTANG",

    # 8. Generic English Financial Words & Noise
    "INFO", "NEWS", "CORP", "DEAL", "DEALS", "EARNINGS", "BUY", "SELL", "HOLD",
    "FLOW", "DROP", "PEAK", "DIP", "BOOM", "HALT", "SAFE", "FAST", "BEST",
    "RATE", "RATES", "FUND", "FUNDS", "TEST", "WEEK", "YEAR", "TIME",
}


def extract_idx_ticker_from_text(title: str, text: str = "") -> str:
    """
    Extracts authentic Indonesian stock ticker (4-letter uppercase code) from headline or news body.
    Adheres strictly to financial journalism standards:
    1. Highest Priority (Explicit Syntax): Parentheses (ENRG), brackets [BUMI], dollar $BBCA, or Tbk suffix (TLKM Tbk)
    2. Second Priority (Standalone in Title): Uppercase 4-letter word in title matching official BEI universe (e.g. BRMS)
    3. Third Priority (Company Aliases in Title): Well-known bank/corporate names (e.g. BRI -> BBRI, BCA -> BBCA, MANDIRI -> BMRI)
    4. Fourth Priority (Contextual Prefix with Ambiguity Guard): 'saham/emiten/kode [A-Z]{4}', strictly rejecting ambiguous words (pada, lagi, high, dll.)
    5. Fallback: Returns 'UNKNOWN' if no verified official BEI single-stock ticker is matched.
    """
    combined = f"{title} {text}".strip()
    if not combined:
        return "UNKNOWN"

    # Tier 0: Direct IPO Entity Marker in Title (e.g. "IPO CUAN", "IPO BREN", "IPO PGEO")
    for block in (title, text):
        ipo_matches = re.findall(r"\bIPO\s+([A-Za-z]{4})\b", block, flags=re.IGNORECASE)
        for cand in ipo_matches:
            cand_upper = cand.upper()
            if is_official_idx_ticker(cand_upper) and is_valid_single_stock_ticker(cand_upper):
                return cand_upper

    # Tier 1: Highest Priority - Explicit syntactic markers in title, then body
    for block in (title, text):
        paren_matches = re.findall(r"[\(\[]\s*\$?([A-Za-z]{4})\s*[\)\]]", block)
        for cand in paren_matches:
            cand_upper = cand.upper()
            if is_official_idx_ticker(cand_upper) and is_valid_single_stock_ticker(cand_upper):
                return cand_upper

    for block in (title, text):
        dollar_matches = re.findall(r"\$([A-Za-z]{4})\b", block)
        for cand in dollar_matches:
            cand_upper = cand.upper()
            if is_official_idx_ticker(cand_upper) and is_valid_single_stock_ticker(cand_upper):
                return cand_upper

    for block in (title, text):
        tbk_matches = re.findall(r"\b([A-Za-z]{4})\s+Tbk\b", block, flags=re.IGNORECASE)
        for cand in tbk_matches:
            cand_upper = cand.upper()
            if is_official_idx_ticker(cand_upper) and is_valid_single_stock_ticker(cand_upper):
                return cand_upper

    # Tier 2: Standalone 4-letter uppercase ticker in headline
    for word in re.findall(r"\b([A-Z]{4})\b", title):
        if is_official_idx_ticker(word) and not is_ambiguous_idx_ticker(word) and is_valid_single_stock_ticker(word):
            return word

    # Tier 3: Well-known company / bank alias in headline
    title_upper = title.upper()
    has_underwriter_broker = bool(re.search(r"\b(?:BRI\s+DANAREKSA|DANAREKSA\s+SEKURITAS|MANDIRI\s+SEKURITAS|BCA\s+SEKURITAS|BNI\s+SEKURITAS|PANIN\s+SEKURITAS)\b", title_upper))
    for alias in sorted(COMMON_COMPANY_ALIASES.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", title_upper):
            # Guard against broker/underwriter subsidiaries tagging bank parent stocks
            if has_underwriter_broker and alias in {"BRI", "BANK BRI", "BCA", "BANK BCA", "MANDIRI", "BANK MANDIRI", "BNI", "BANK BNI", "PANIN", "BANK PANIN"}:
                continue
            target_ticker = COMMON_COMPANY_ALIASES[alias]
            if is_official_idx_ticker(target_ticker) and is_valid_single_stock_ticker(target_ticker):
                return target_ticker

    # Tier 4: Contextual Prefix with strict case & ambiguity guard
    for block in (title, text):
        prefix_matches = re.findall(r"\b(?:saham|emiten|kode)\s+([A-Z]{4})\b", block)
        for cand in prefix_matches:
            if is_official_idx_ticker(cand) and not is_ambiguous_idx_ticker(cand) and is_valid_single_stock_ticker(cand):
                return cand

    # Tier 5: Fallback - Do not guess random words
    return "UNKNOWN"


def is_valid_single_stock_ticker(ticker: str | None) -> bool:
    """
    Strict gatekeeper for the single-stock corporate action intelligence pipeline.
    Guarantees that pseudo-tickers (GLOBAL_MACRO), commodity futures (GC, CL),
    foreign indices (KOSPI), currencies (DXY, USD), foreign tickers with suffixes (.L, .TO),
    and generic words are NEVER treated as a stock emiten or dispatched as a single-stock alert.
    """
    if not ticker or not isinstance(ticker, str):
        return False

    clean = ticker.upper().replace("$", "").strip()

    # Reject placeholder tokens
    if clean in {"UNKNOWN", "MACRO", "GLOBAL_MACRO"}:
        return False

    # Reject non-ticker stopwords
    if clean in NON_TICKER_STOPWORDS:
        return False

    # Reject if it has foreign exchange prefix like TSX:NEO, LSE:MTLN, KRX:SKHY
    if ":" in clean:
        prefix = clean.split(":")[0].strip()
        if prefix in NON_US_EXCHANGE_PREFIXES:
            return False
        clean = clean.split(":")[-1].strip()

    # Reject if contains futures/derivative suffix patterns like =F, ^, 1!, etc.
    if any(ch in clean for ch in ["=", "^", "!", "/", "@", "#", "%"]):
        return False

    # Reject if it has any non-US foreign exchange suffix (e.g. .L, .TO, .KS, .JK, .DE, etc.)
    if clean.endswith(FOREIGN_EXCHANGE_SUFFIXES):
        return False

    # Check against master blacklist
    if clean in NON_STOCK_TICKER_BLACKLIST:
        return False

    # Handle standard US dual-share classes strictly (e.g. BRK.A, BRK.B, BF.A, BF.B, HEI.A)
    # Foreign single-letter country codes like .L (London), .T (Tokyo) are strictly rejected above.
    if "." in clean:
        parts = clean.split(".")
        if len(parts) == 2 and parts[1] in {"A", "B", "C", "K"} and parts[0].isalpha() and (1 <= len(parts[0]) <= 5):
            clean = parts[0]
        else:
            return False

    # Must be purely alphabetic
    if not clean.isalpha():
        return False

    # Length constraint: 1 to 5 characters
    if not (1 <= len(clean) <= 5):
        return False

    return True

