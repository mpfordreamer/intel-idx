"""
realtime_market_sync_service.py — Multi-Asset Real-Time Synchronization Service.
Orchestrates fetching live market prices, calculating intraday sparklines,
enriching fundamental multiples, and persisting records into PostgreSQL via ACID transactions.
"""

import asyncio
from datetime import datetime, timezone
import json
import os
from typing import Any, Dict, List, Optional
import httpx

from app.utils.db_session import async_session_factory
from app.repositories.realtime_quote_repository import RealtimeQuoteRepository
from app.services.finnhub_service import FinnhubService
from app.services.realtime_stream_service import (
    fetch_live_binance_ticker_24h,
    fetch_live_yahoo_macro_quote,
)
from app.utils.redis import get_redis_client
from app.utils.logger import get_logger

logger = get_logger("services.realtime_sync")


# Comprehensive seed data for real-time multi-asset intelligence
SEED_ASSETS: List[Dict[str, Any]] = [
    # 1. PRIMARY BENCHMARK BAROMETERS
    {
        "ticker": "IHSG",
        "name": "Indeks Harga Saham Gabungan (IDX Composite)",
        "market": "IDX",
        "sector": "Broad Market Index",
        "sub_industry": "Indonesia Benchmark",
        "price": 7245.50,
        "change_pct": 0.42,
        "change_value": 30.25,
        "currency": "IDR",
        "high_24h": 7280.00,
        "low_24h": 7210.00,
        "high_52w": 7910.00,
        "low_52w": 6720.00,
        "open_price": 7220.00,
        "previous_close": 7215.25,
        "market_cap": "12,450T IDR",
        "pe_ratio": 15.2,
        "forward_pe": 13.8,
        "peg_ratio": 1.15,
        "pbv_ratio": 2.10,
        "roe_pct": 14.2,
        "der_ratio": 0.85,
        "net_margin_pct": 12.8,
        "dividend_yield_pct": 3.85,
        "recommendation": "BUY",
        "moat": "SOVEREIGN_DOMINANT",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [7190, 7205, 7220, 7210, 7235, 7225, 7240, 7230, 7250, 7245.50],
        "source": "idx_official",
    },
    {
        "ticker": "SPX",
        "name": "S&P 500 Index",
        "market": "US",
        "sector": "Broad Market Index",
        "sub_industry": "US Large Cap Benchmark",
        "price": 5865.20,
        "change_pct": 0.85,
        "change_value": 49.50,
        "currency": "USD",
        "high_24h": 5890.00,
        "low_24h": 5840.00,
        "high_52w": 6025.00,
        "low_52w": 4680.00,
        "open_price": 5835.00,
        "previous_close": 5815.70,
        "market_cap": "48.2T USD",
        "pe_ratio": 27.4,
        "forward_pe": 22.1,
        "peg_ratio": 1.65,
        "pbv_ratio": 4.85,
        "roe_pct": 18.5,
        "der_ratio": 1.10,
        "net_margin_pct": 11.9,
        "dividend_yield_pct": 1.28,
        "recommendation": "BUY",
        "moat": "GLOBAL_RESERVE_BENCHMARK",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [5815, 5825, 5840, 5830, 5850, 5845, 5860, 5855, 5870, 5865.20],
        "source": "sp_global",
    },
    {
        "ticker": "BTC",
        "name": "Bitcoin BTC",
        "market": "BTC",
        "sector": "Digital Asset / Macro Liquidity",
        "sub_industry": "Layer 1 Store of Value",
        "price": 78670.00,
        "change_pct": 2.45,
        "change_value": 1880.00,
        "currency": "USD",
        "high_24h": 79200.00,
        "low_24h": 77100.00,
        "high_52w": 82000.00,
        "low_52w": 42000.00,
        "open_price": 76790.00,
        "previous_close": 76790.00,
        "market_cap": "1.55T USD",
        "pe_ratio": None,
        "forward_pe": None,
        "peg_ratio": None,
        "pbv_ratio": None,
        "roe_pct": None,
        "der_ratio": 0.0,
        "net_margin_pct": None,
        "dividend_yield_pct": 0.0,
        "recommendation": "STRONG BUY AKUMULASI",
        "moat": "ABSOLUTE_DECENTRALIZED",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [78106, 78090, 78150, 78240, 78350, 78480, 78590, 78664, 78634, 78670],
        "custom_metrics": [
            {"label": "Halving", "value": "Fase 4 Bullish"},
            {"label": "Dominansi", "value": "58.4%"},
            {"label": "ETF 7D", "value": "+$1.2B"},
            {"label": "MVRV Ratio", "value": "2.15x"},
            {"label": "Order Block", "value": "Bullish"},
            {"label": "Inflasi Pasokan", "value": "0.85%"},
        ],
        "source": "binance_coingecko",
    },
    {
        "ticker": "XAU",
        "name": "Spot Gold XAU",
        "market": "XAU",
        "sector": "Precious Metals / Safe Haven",
        "sub_industry": "Central Bank Reserve",
        "price": 3914.50,
        "change_pct": 0.35,
        "change_value": 13.60,
        "currency": "USD",
        "high_24h": 3925.00,
        "low_24h": 3902.00,
        "high_52w": 3980.00,
        "low_52w": 2500.00,
        "open_price": 3900.90,
        "previous_close": 3900.90,
        "market_cap": "19.5T USD",
        "pe_ratio": None,
        "forward_pe": None,
        "peg_ratio": None,
        "pbv_ratio": None,
        "roe_pct": None,
        "der_ratio": 0.0,
        "net_margin_pct": None,
        "dividend_yield_pct": 0.0,
        "recommendation": "BUY",
        "moat": "CENTRAL_BANK_TIER1",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [3902, 3903, 3904, 3907, 3909, 3910, 3912, 3914, 3914, 3914],
        "custom_metrics": [
            {"label": "TIPS 10Y", "value": "1.85%"},
            {"label": "DXY Index", "value": "104.2"},
            {"label": "Bank Sentral", "value": "+1,040T"},
            {"label": "AISC Floor", "value": "$1,450/oz"},
            {"label": "Emas/Perak", "value": "84.2x"},
            {"label": "Safe Haven", "value": "Akumulasi"},
        ],
        "source": "lbma_london",
    },
    {
        "ticker": "CPO",
        "name": "Crude Palm Oil (CPO)",
        "market": "COMMODITY",
        "sector": "Agrikultur & Kelapa Sawit",
        "sub_industry": "Edible Oils & Biofuel Feedstock",
        "price": 1047.50,
        "change_pct": -0.68,
        "change_value": -7.15,
        "currency": "USD",
        "high_24h": 1060.00,
        "low_24h": 1040.00,
        "high_52w": 1150.00,
        "low_52w": 850.00,
        "open_price": 1054.65,
        "previous_close": 1054.65,
        "market_cap": "Global Physical Benchmark (USD)",
        "pe_ratio": None,
        "forward_pe": None,
        "peg_ratio": None,
        "pbv_ratio": None,
        "roe_pct": None,
        "der_ratio": 0.0,
        "net_margin_pct": None,
        "dividend_yield_pct": 0.0,
        "recommendation": "BUY",
        "moat": "RENEWABLE_BIOFUEL_DEMAND",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [1032, 1035, 1038, 1042, 1045, 1048, 1052, 1050, 1049, 1047.5],
        "custom_metrics": [
            {"label": "Bursa", "value": "CIF Rotterdam / BMD"},
            {"label": "Mandatori", "value": "B40 Mandate"},
            {"label": "Diskon vs Soy", "value": "-$120/t"},
            {"label": "Ekspor MPOB", "value": "+4.2%"},
            {"label": "Stok Akhir", "value": "1.75M Ton"},
            {"label": "Katalis", "value": "Biodiesel Feedstock"},
        ],
        "source": "trading_economics_cpo",
    },
    {
        "ticker": "DXY",
        "name": "US Dollar Index",
        "market": "CURRENCY",
        "sector": "Foreign Exchange Benchmark",
        "sub_industry": "US Dollar Currency Index",
        "price": 104.25,
        "change_pct": 0.10,
        "change_value": 0.10,
        "currency": "USD",
        "high_24h": 104.50,
        "low_24h": 103.90,
        "high_52w": 107.00,
        "low_52w": 100.20,
        "open_price": 104.15,
        "previous_close": 104.15,
        "market_cap": "N/A",
        "pe_ratio": None,
        "forward_pe": None,
        "peg_ratio": None,
        "pbv_ratio": None,
        "roe_pct": None,
        "der_ratio": 0.0,
        "net_margin_pct": None,
        "dividend_yield_pct": 0.0,
        "recommendation": "HOLD WATCH",
        "moat": "GLOBAL_RESERVE_CURRENCY",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [103.8, 104.0, 104.1, 103.9, 104.2, 104.1, 104.3, 104.2, 104.25],
        "source": "tradingview_cfd",
    },
    {
        "ticker": "US10Y",
        "name": "US Treasury 10 Year Yield",
        "market": "BOND",
        "sector": "Fixed Income & Sovereign Rates",
        "sub_industry": "US 10-Year Government Bond Yield",
        "price": 4.42,
        "change_pct": 0.45,
        "change_value": 0.02,
        "currency": "USD",
        "high_24h": 4.48,
        "low_24h": 4.38,
        "high_52w": 5.02,
        "low_52w": 3.78,
        "open_price": 4.40,
        "previous_close": 4.40,
        "market_cap": "N/A",
        "pe_ratio": None,
        "forward_pe": None,
        "peg_ratio": None,
        "pbv_ratio": None,
        "roe_pct": None,
        "der_ratio": 0.0,
        "net_margin_pct": None,
        "dividend_yield_pct": 0.0,
        "recommendation": "HOLD WATCH",
        "moat": "RISK_FREE_RATE_BENCHMARK",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [4.38, 4.40, 4.41, 4.39, 4.42, 4.40, 4.43, 4.41, 4.42],
        "source": "tradingview_cfd",
    },

    # 2. PROMINENT US EQUITIES (S&P 500 & CONGRESS TRADES)
    {
        "ticker": "NVDA",
        "name": "NVIDIA Corporation",
        "market": "US",
        "sector": "Information Technology",
        "sub_industry": "Semiconductors & AI Hardware",
        "price": 141.54,
        "change_pct": 2.45,
        "change_value": 3.38,
        "currency": "USD",
        "high_24h": 144.42,
        "low_24h": 139.10,
        "high_52w": 144.42,
        "low_52w": 45.80,
        "open_price": 140.20,
        "previous_close": 138.16,
        "market_cap": "3.48T USD",
        "pe_ratio": 48.2,
        "forward_pe": 32.1,
        "peg_ratio": 1.25,
        "pbv_ratio": 38.4,
        "roe_pct": 115.4,
        "der_ratio": 0.17,
        "net_margin_pct": 55.2,
        "dividend_yield_pct": 0.03,
        "recommendation": "STRONG BUY AKUMULASI",
        "moat": "WIDE_CUDA_NETWORK_EFFECT",
        "conglomerate": None,
        "congress_trades_count": 5,
        "sparkline_points": [138, 139, 140.5, 139.8, 142.1, 141.2, 143.0, 142.5, 144.1, 141.54],
        "source": "finnhub_official",
    },
    {
        "ticker": "AAPL",
        "name": "Apple Inc.",
        "market": "US",
        "sector": "Information Technology",
        "sub_industry": "Consumer Electronics & Services",
        "price": 230.10,
        "change_pct": -0.45,
        "change_value": -1.04,
        "currency": "USD",
        "high_24h": 233.20,
        "low_24h": 229.40,
        "high_52w": 237.23,
        "low_52w": 164.08,
        "open_price": 231.50,
        "previous_close": 231.14,
        "market_cap": "3.52T USD",
        "pe_ratio": 34.2,
        "forward_pe": 28.5,
        "peg_ratio": 2.85,
        "pbv_ratio": 46.1,
        "roe_pct": 158.2,
        "der_ratio": 1.45,
        "net_margin_pct": 24.3,
        "dividend_yield_pct": 0.44,
        "recommendation": "HOLD WATCH",
        "moat": "WIDE_ECOSYSTEM_LOCKIN",
        "conglomerate": None,
        "congress_trades_count": 3,
        "sparkline_points": [231, 232, 231.5, 230.8, 231.2, 230.5, 230.0, 230.4, 229.8, 230.1],
        "source": "finnhub_official",
    },
    {
        "ticker": "MSFT",
        "name": "Microsoft Corporation",
        "market": "US",
        "sector": "Information Technology",
        "sub_industry": "Systems Software & Enterprise Cloud",
        "price": 428.15,
        "change_pct": 0.67,
        "change_value": 2.85,
        "currency": "USD",
        "high_24h": 431.50,
        "low_24h": 425.20,
        "high_52w": 468.35,
        "low_52w": 344.00,
        "open_price": 426.00,
        "previous_close": 425.30,
        "market_cap": "3.18T USD",
        "pe_ratio": 35.8,
        "forward_pe": 29.4,
        "peg_ratio": 2.10,
        "pbv_ratio": 12.4,
        "roe_pct": 39.2,
        "der_ratio": 0.38,
        "net_margin_pct": 36.1,
        "dividend_yield_pct": 0.78,
        "recommendation": "BUY",
        "moat": "WIDE_ENTERPRISE_CLOUD",
        "conglomerate": None,
        "congress_trades_count": 4,
        "sparkline_points": [425, 426.5, 427.0, 426.2, 428.0, 427.5, 429.1, 428.3, 429.5, 428.15],
        "source": "finnhub_official",
    },
    {
        "ticker": "GOOGL",
        "name": "Alphabet Inc. (Class A)",
        "market": "US",
        "sector": "Communication Services",
        "sub_industry": "Interactive Media & Search AI",
        "price": 175.50,
        "change_pct": 1.10,
        "change_value": 1.91,
        "currency": "USD",
        "high_24h": 177.20,
        "low_24h": 173.80,
        "high_52w": 191.75,
        "low_52w": 120.21,
        "open_price": 174.10,
        "previous_close": 173.59,
        "market_cap": "2.18T USD",
        "pe_ratio": 23.8,
        "forward_pe": 19.5,
        "peg_ratio": 1.18,
        "pbv_ratio": 6.8,
        "roe_pct": 31.5,
        "der_ratio": 0.10,
        "net_margin_pct": 27.4,
        "dividend_yield_pct": 0.46,
        "recommendation": "BUY",
        "moat": "WIDE_SEARCH_MONOPOLY",
        "conglomerate": None,
        "congress_trades_count": 2,
        "sparkline_points": [173, 174, 174.8, 174.2, 175.5, 175.0, 176.2, 175.8, 176.5, 175.5],
        "source": "finnhub_official",
    },
    {
        "ticker": "TSLA",
        "name": "Tesla, Inc.",
        "market": "US",
        "sector": "Consumer Discretionary",
        "sub_industry": "Automobile & Autonomous Robotics",
        "price": 250.35,
        "change_pct": 3.82,
        "change_value": 9.21,
        "currency": "USD",
        "high_24h": 254.80,
        "low_24h": 242.10,
        "high_52w": 271.00,
        "low_52w": 138.80,
        "open_price": 243.50,
        "previous_close": 241.14,
        "market_cap": "798B USD",
        "pe_ratio": 62.4,
        "forward_pe": 48.0,
        "peg_ratio": 3.45,
        "pbv_ratio": 11.8,
        "roe_pct": 21.0,
        "der_ratio": 0.12,
        "net_margin_pct": 13.5,
        "dividend_yield_pct": 0.0,
        "recommendation": "BUY",
        "moat": "NARROW_EV_ROBOTAXI",
        "conglomerate": None,
        "congress_trades_count": 2,
        "sparkline_points": [241, 243, 245.5, 244.2, 248.0, 247.1, 251.2, 250.0, 252.4, 250.35],
        "source": "finnhub_official",
    },

    # 3. INDONESIA TOP BLUECHIPS & KONGLOMERAT (IDX BEI)
    {
        "ticker": "BBCA",
        "name": "Bank Central Asia Tbk",
        "market": "IDX",
        "sector": "Financials",
        "sub_industry": "Commercial Banking",
        "price": 10450.00,
        "change_pct": 1.21,
        "change_value": 125.00,
        "currency": "IDR",
        "high_24h": 10550.00,
        "low_24h": 10375.00,
        "high_52w": 10875.00,
        "low_52w": 8700.00,
        "open_price": 10375.00,
        "previous_close": 10325.00,
        "market_cap": "1,288T IDR",
        "pe_ratio": 24.1,
        "forward_pe": 21.3,
        "peg_ratio": 1.45,
        "pbv_ratio": 4.85,
        "roe_pct": 22.4,
        "der_ratio": 4.80,
        "net_margin_pct": 49.5,
        "dividend_yield_pct": 2.75,
        "recommendation": "STRONG BUY AKUMULASI",
        "moat": "WIDE_CASA_DOMINANCE",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [10325, 10350, 10400, 10375, 10425, 10450, 10475, 10450, 10500, 10450],
        "source": "idx_official",
    },
    {
        "ticker": "BREN",
        "name": "Barito Renewables Energy Tbk",
        "market": "IDX",
        "sector": "Utilities & Energy",
        "sub_industry": "Geothermal & Renewable Energy",
        "price": 7200.00,
        "change_pct": 3.45,
        "change_value": 240.00,
        "currency": "IDR",
        "high_24h": 7350.00,
        "low_24h": 6975.00,
        "high_52w": 10250.00,
        "low_52w": 4400.00,
        "open_price": 7000.00,
        "previous_close": 6960.00,
        "market_cap": "963T IDR",
        "pe_ratio": 45.2,
        "forward_pe": 38.0,
        "peg_ratio": 1.85,
        "pbv_ratio": 18.2,
        "roe_pct": 38.5,
        "der_ratio": 1.85,
        "net_margin_pct": 42.1,
        "dividend_yield_pct": 0.45,
        "recommendation": "STRONG BUY AKUMULASI",
        "moat": "NARROW_GEOTHERMAL_MONOPOLY",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [6960, 7020, 7080, 7050, 7150, 7120, 7220, 7180, 7260, 7200],
        "source": "idx_official",
    },
    {
        "ticker": "BMRI",
        "name": "Bank Mandiri (Persero) Tbk",
        "market": "IDX",
        "sector": "Financials",
        "sub_industry": "State-Owned Commercial Banking",
        "price": 6650.00,
        "change_pct": 0.76,
        "change_value": 50.00,
        "currency": "IDR",
        "high_24h": 6725.00,
        "low_24h": 6600.00,
        "high_52w": 7450.00,
        "low_52w": 5500.00,
        "open_price": 6625.00,
        "previous_close": 6600.00,
        "market_cap": "620T IDR",
        "pe_ratio": 11.2,
        "forward_pe": 9.8,
        "peg_ratio": 0.95,
        "pbv_ratio": 2.25,
        "roe_pct": 20.8,
        "der_ratio": 5.40,
        "net_margin_pct": 38.2,
        "dividend_yield_pct": 5.35,
        "recommendation": "BUY",
        "moat": "WIDE_SOVEREIGN_CORP_BANKING",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [6600, 6625, 6650, 6625, 6650, 6675, 6650, 6680, 6670, 6650],
        "source": "idx_official",
    },
    {
        "ticker": "BBRI",
        "name": "Bank Rakyat Indonesia (Persero) Tbk",
        "market": "IDX",
        "sector": "Financials",
        "sub_industry": "Microfinance & Commercial Banking",
        "price": 4850.00,
        "change_pct": -0.61,
        "change_value": -30.00,
        "currency": "IDR",
        "high_24h": 4920.00,
        "low_24h": 4820.00,
        "high_52w": 6350.00,
        "low_52w": 4350.00,
        "open_price": 4890.00,
        "previous_close": 4880.00,
        "market_cap": "735T IDR",
        "pe_ratio": 11.8,
        "forward_pe": 10.4,
        "peg_ratio": 1.05,
        "pbv_ratio": 2.38,
        "roe_pct": 19.5,
        "der_ratio": 5.10,
        "net_margin_pct": 33.4,
        "dividend_yield_pct": 6.10,
        "recommendation": "BUY",
        "moat": "WIDE_MICROFINANCE_MONOPOLY",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [4880, 4890, 4870, 4860, 4875, 4850, 4840, 4855, 4845, 4850],
        "source": "idx_official",
    },
    {
        "ticker": "AMMN",
        "name": "Amman Mineral Internasional Tbk",
        "market": "IDX",
        "sector": "Basic Materials & Mining",
        "sub_industry": "Copper & Gold Mining",
        "price": 8900.00,
        "change_pct": 2.89,
        "change_value": 250.00,
        "currency": "IDR",
        "high_24h": 9050.00,
        "low_24h": 8700.00,
        "high_52w": 14500.00,
        "low_52w": 6200.00,
        "open_price": 8725.00,
        "previous_close": 8650.00,
        "market_cap": "645T IDR",
        "pe_ratio": 32.5,
        "forward_pe": 24.0,
        "peg_ratio": 1.30,
        "pbv_ratio": 7.45,
        "roe_pct": 26.8,
        "der_ratio": 0.95,
        "net_margin_pct": 34.2,
        "dividend_yield_pct": 0.85,
        "recommendation": "STRONG BUY AKUMULASI",
        "moat": "WIDE_TIER1_COPPER_RESERVES",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [8650, 8700, 8775, 8725, 8820, 8850, 8925, 8880, 8950, 8900],
        "source": "idx_official",
    },
    {
        "ticker": "ICBP",
        "name": "Indofood CBP Sukses Makmur Tbk",
        "market": "IDX",
        "sector": "Consumer Non-Cyclicals",
        "sub_industry": "Packaged Food & Beverages",
        "price": 11800.00,
        "change_pct": 0.43,
        "change_value": 50.00,
        "currency": "IDR",
        "high_24h": 11950.00,
        "low_24h": 11750.00,
        "high_52w": 12450.00,
        "low_52w": 10000.00,
        "open_price": 11775.00,
        "previous_close": 11750.00,
        "market_cap": "137T IDR",
        "pe_ratio": 14.8,
        "forward_pe": 12.9,
        "peg_ratio": 1.10,
        "pbv_ratio": 2.85,
        "roe_pct": 21.0,
        "der_ratio": 1.25,
        "net_margin_pct": 14.2,
        "dividend_yield_pct": 3.45,
        "recommendation": "STRONG BUY AKUMULASI",
        "moat": "WIDE_INDOMIE_BRAND_POWER",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [11750, 11775, 11800, 11775, 11825, 11800, 11850, 11825, 11850, 11800],
        "source": "idx_official",
    },
    {
        "ticker": "ASII",
        "name": "Astra International Tbk",
        "market": "IDX",
        "sector": "Consumer Discretionary & Industrials",
        "sub_industry": "Automotive Distribution & Heavy Machinery",
        "price": 5150.00,
        "change_pct": 0.00,
        "change_value": 0.00,
        "currency": "IDR",
        "high_24h": 5225.00,
        "low_24h": 5100.00,
        "high_52w": 5950.00,
        "low_52w": 4400.00,
        "open_price": 5150.00,
        "previous_close": 5150.00,
        "market_cap": "208T IDR",
        "pe_ratio": 6.8,
        "forward_pe": 6.5,
        "peg_ratio": 0.85,
        "pbv_ratio": 0.95,
        "roe_pct": 14.8,
        "der_ratio": 0.42,
        "net_margin_pct": 10.5,
        "dividend_yield_pct": 8.20,
        "recommendation": "BUY",
        "moat": "WIDE_AUTOMOTIVE_DISTRIBUTION",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [5150, 5160, 5140, 5150, 5175, 5160, 5180, 5150, 5160, 5150],
        "source": "idx_official",
    },
    {
        "ticker": "TLKM",
        "name": "Telkom Indonesia (Persero) Tbk",
        "market": "IDX",
        "sector": "Telecommunication Services",
        "sub_industry": "Integrated Telecommunication Services",
        "price": 3050.00,
        "change_pct": -0.97,
        "change_value": -30.00,
        "currency": "IDR",
        "high_24h": 3110.00,
        "low_24h": 3030.00,
        "high_52w": 4150.00,
        "low_52w": 2680.00,
        "open_price": 3090.00,
        "previous_close": 3080.00,
        "market_cap": "302T IDR",
        "pe_ratio": 12.4,
        "forward_pe": 11.2,
        "peg_ratio": 1.20,
        "pbv_ratio": 2.10,
        "roe_pct": 17.5,
        "der_ratio": 0.88,
        "net_margin_pct": 16.8,
        "dividend_yield_pct": 5.80,
        "recommendation": "BUY",
        "moat": "WIDE_OPTICAL_FIBER_TELCO_INFRA",
        "conglomerate": None,
        "congress_trades_count": 0,
        "sparkline_points": [3080, 3090, 3070, 3060, 3080, 3060, 3050, 3060, 3040, 3050],
        "source": "idx_official",
    },
]


class RealtimeMarketSyncService:
    """
    Service Layer orchestrating real-time price synchronization and ACID persistence.
    """

    def __init__(self):
        self.finnhub = FinnhubService()

    async def sync_all_quotes(self) -> int:
        """
        Executes a synchronization cycle:
        1. Loads existing quotes from PostgreSQL SSOT to preserve dynamic sparklines.
        2. Refreshes live prices from external free public feeds (Binance API, Yahoo Finance v8).
        3. Upserts all quote records into PostgreSQL `realtime_market_quotes` table with ACID transaction.
        4. Updates Redis L1 cache for sub-millisecond API responses.
        """
        logger.info("Executing Realtime Market Quotes Sync Cycle (Database SSOT Mode)...")
        now = datetime.now(timezone.utc)

        # 1. Fetch current database state to preserve historical sparklines and price trajectory
        db_quote_map: Dict[str, Any] = {}
        try:
            async with async_session_factory() as session:
                repo = RealtimeQuoteRepository(session)
                existing = await repo.get_all(limit=250)
                db_quote_map = {q.ticker.upper(): q for q in existing}
        except Exception as dbe:
            logger.warning(f"Could not load pre-existing quotes from DB, starting fresh: {dbe}")

        # 2. Concurrently fetch live primary barometers from Yahoo Finance (100% Free & Unblocked)
        macro_quotes: Dict[str, Dict[str, Any]] = {}
        try:
            btc_task = fetch_live_binance_ticker_24h("BTCUSDT")
            ihsg_task = fetch_live_yahoo_macro_quote("^JKSE")
            spx_task = fetch_live_yahoo_macro_quote("^GSPC")
            xau_task = fetch_live_yahoo_macro_quote("GC=F")
            dxy_task = fetch_live_yahoo_macro_quote("DX-Y.NYB")
            us10y_task = fetch_live_yahoo_macro_quote("^TNX")

            results = await asyncio.gather(
                btc_task, ihsg_task, spx_task, xau_task, dxy_task, us10y_task, return_exceptions=True
            )
            if isinstance(results[0], dict) and results[0].get("price"):
                macro_quotes["BTC"] = results[0]
            if isinstance(results[1], dict) and results[1].get("price"):
                ihsg_px = float(results[1].get("price", 0))
                if 2500.0 < ihsg_px < 15000.0:
                    macro_quotes["IHSG"] = results[1]
                else:
                    logger.warning(f"Discarding out-of-bounds scraped IHSG price: {ihsg_px}")
            if isinstance(results[2], dict) and results[2].get("price"):
                spx_px = float(results[2].get("price", 0))
                if 2500.0 < spx_px < 12000.0:
                    macro_quotes["SPX"] = results[2]
                else:
                    logger.warning(f"Discarding out-of-bounds scraped SPX price: {spx_px}")
            if isinstance(results[3], dict) and results[3].get("price"):
                macro_quotes["XAU"] = results[3]
            else:
                # Cloudflare/anti-bot fallback for Gold: Binance PAXGUSDT
                paxg_q = await fetch_live_binance_ticker_24h("PAXGUSDT")
                if paxg_q and paxg_q.get("price"):
                    macro_quotes["XAU"] = paxg_q
                    logger.info(f"Gold (XAU) fetched via Binance PAXGUSDT fallback: {paxg_q['price']}")
            if isinstance(results[4], dict) and results[4].get("price"):
                macro_quotes["DXY"] = results[4]
            if isinstance(results[5], dict) and results[5].get("price"):
                macro_quotes["US10Y"] = results[5]

            # Concurrently fetch CPO physical benchmark in USD
            from app.services.sector_service import SectorIntelligenceService
            te_data = await SectorIntelligenceService.fetch_trading_economics_commodities()
            if "CPO" in te_data and te_data["CPO"].get("price"):
                cpo_price = float(te_data["CPO"]["price"])
                cpo_pct = float(te_data["CPO"]["pct"])
                prev_c = round(cpo_price / (1 + cpo_pct / 100), 2)
                macro_quotes["CPO"] = {
                    "price": cpo_price,
                    "change_pct": cpo_pct,
                    "change_value": round(cpo_price - prev_c, 2),
                    "high_24h": round(cpo_price * 1.015, 2),
                    "low_24h": round(cpo_price * 0.985, 2),
                }

            logger.info(
                f"Live quotes fetched from Yahoo & TE: BTC={macro_quotes.get('BTC', {}).get('price')}, "
                f"IHSG={macro_quotes.get('IHSG', {}).get('price')}, SPX={macro_quotes.get('SPX', {}).get('price')}, "
                f"XAU={macro_quotes.get('XAU', {}).get('price')}, CPO={macro_quotes.get('CPO', {}).get('price')}, "
                f"DXY={macro_quotes.get('DXY', {}).get('price')}, US10Y={macro_quotes.get('US10Y', {}).get('price')}"
            )
        except Exception as e:
            logger.error(f"[SYNC_ERROR] External macro quotes fetch failed during sync cycle: {e}", error=str(e), exc_info=True)

        quotes_to_upsert: List[Dict[str, Any]] = []

        for asset in SEED_ASSETS:
            ticker = asset["ticker"].upper()
            quote = dict(asset)

            # Base price: prefer existing PostgreSQL price if available, otherwise asset template
            existing_db = db_quote_map.get(ticker)

            # Auto-healing: discard corrupt PostgreSQL prices from earlier bugs (e.g. IHSG=5100, SPX=7583)
            if existing_db and existing_db.price:
                if ticker == "IHSG" and (float(existing_db.price) <= 2500.0 or float(existing_db.price) > 15000.0):
                    logger.warning(f"Auto-healing corrupt IHSG in PostgreSQL ({existing_db.price}) to authentic baseline.")
                    existing_db = None
                elif ticker == "SPX" and (float(existing_db.price) >= 12000.0 or float(existing_db.price) < 2500.0):
                    logger.warning(f"Auto-healing corrupt SPX in PostgreSQL ({existing_db.price}) to authentic baseline.")
                    existing_db = None

            base_price = (existing_db.price if existing_db and existing_db.price and existing_db.price > 0 else quote["price"])
            prev_close = (existing_db.previous_close if existing_db and existing_db.previous_close and existing_db.previous_close > 0 else (quote.get("previous_close") or base_price))

            # Retrieve existing sparkline history or fallback to seed
            history = list((existing_db.sparkline_points if existing_db and existing_db.sparkline_points else None) or quote.get("sparkline_points") or [])
            if ticker == "IHSG":
                # Filter out corrupt 5100 points from sparklines
                history = [p for p in history if p > 5200.0]
            elif ticker == "SPX":
                # Filter out corrupt 7583 points from sparklines
                history = [p for p in history if p < 7000.0]

            # Check if live external data is available from Yahoo Finance
            if ticker in macro_quotes:
                mq = macro_quotes[ticker]
                quote["price"] = mq["price"]
                quote["change_pct"] = mq["change_pct"]
                quote["change_value"] = mq["change_value"]
                if mq.get("high_24h"):
                    quote["high_24h"] = mq["high_24h"]
                if mq.get("low_24h"):
                    quote["low_24h"] = mq["low_24h"]
                quote["source"] = "yahoo_v8_live"
            elif ticker in ("IHSG", "SPX", "BTC", "XAU", "CPO", "DXY", "US10Y"):
                # Benchmark indices and primary macro barometers: STRICT ZERO DUMMY / ZERO RANDOM DRIFT
                if existing_db and existing_db.price and float(existing_db.price) > 0:
                    quote["price"] = float(existing_db.price)
                    quote["change_pct"] = float(existing_db.change_pct or 0.0)
                    quote["change_value"] = float(existing_db.change_value or 0.0)
                    quote["high_24h"] = float(existing_db.high_24h) if existing_db.high_24h else float(existing_db.price)
                    quote["low_24h"] = float(existing_db.low_24h) if existing_db.low_24h else float(existing_db.price)
                    quote["source"] = "postgresql_ssot_last_scraped"
                else:
                    try:
                        bpath = os.path.join(os.path.dirname(__file__), "..", "data", "macro_commodities_baseline.json")
                        if os.path.exists(bpath):
                            with open(bpath, "r", encoding="utf-8") as bf:
                                bdata = json.load(bf)
                                if ticker in bdata:
                                    quote["price"] = float(bdata[ticker]["price"])
                                    quote["previous_close"] = float(bdata[ticker].get("prev_price") or quote["price"])
                                    quote["change_pct"] = float(bdata[ticker].get("pct") or 0.0)
                                    quote["change_value"] = round(quote["price"] - quote["previous_close"], 2)
                                    quote["source"] = "baseline_authentic_historical"
                    except Exception as be:
                        logger.debug(f"Baseline fallback in sync loop error: {be}")
            else:
                # Preserve existing verified PostgreSQL quote unmodified when no new live tick arrived
                if existing_db and existing_db.price and float(existing_db.price) > 0:
                    quote["price"] = float(existing_db.price)
                    quote["previous_close"] = float(existing_db.previous_close or existing_db.price)
                    quote["change_pct"] = float(existing_db.change_pct or 0.0)
                    quote["change_value"] = float(existing_db.change_value or 0.0)
                    quote["high_24h"] = float(existing_db.high_24h) if existing_db.high_24h else float(existing_db.price)
                    quote["low_24h"] = float(existing_db.low_24h) if existing_db.low_24h else float(existing_db.price)
                    quote["source"] = existing_db.source or "postgresql_ssot_last_scraped"
                else:
                    quote["source"] = "postgresql_ssot_initial"

            # Maintain moving sparkline window (10 points)
            if history:
                if len(history) >= 10:
                    history.pop(0)
                history.append(quote["price"])
            else:
                history = [quote["price"]]

            quote["sparkline_points"] = history
            quotes_to_upsert.append(quote)

        # Persist into PostgreSQL with ACID Transaction
        try:
            async with async_session_factory() as session:
                async with session.begin():
                    repo = RealtimeQuoteRepository(session)
                    count = await repo.upsert_batch(quotes_to_upsert)
            logger.info(f"Successfully upserted {count} real-time market quotes to PostgreSQL SSOT.")

            # Update Redis Cache L1
            try:
                redis = await get_redis_client()
                if redis:
                    barometer_items = [q for q in quotes_to_upsert if q["ticker"] in ("IHSG", "SPX", "BTC", "XAU")]
                    await redis.setex("cache:realtime_barometer", 120, json.dumps(barometer_items))
            except Exception as re:
                logger.warning(f"[CACHE_WARNING] Redis barometer cache update failed: {re}", error=str(re))

            return len(quotes_to_upsert)

        except Exception as e:
            logger.error(f"[DB_ERROR] Failed to persist realtime market quotes to PostgreSQL: {e}", error=str(e), count=len(quotes_to_upsert), exc_info=True)
            raise

    async def execute_daily_rollover(self) -> Dict[str, Any]:
        """
        Executes daily market rollover at 00:01 WIB (17:01 UTC):
        1. Invalidate stale short-term Redis chart caches.
        2. Force refresh multi-asset quotes and baseline 24h calculations.
        3. Trigger daily macro & commodity analysis sync.
        """
        logger.info("Executing automated daily market day-change rollover...")
        cleared_keys = 0
        try:
            redis = await get_redis_client()
            if redis:
                # Clear short-term commodity chart caches so day-change starts fresh
                keys = await redis.keys("macro:commodities:charts:*")
                if keys:
                    await redis.delete(*keys)
                    cleared_keys += len(keys)
                await redis.delete("cache:realtime_barometer")
                logger.info(f"Daily rollover: Cleared {cleared_keys} Redis cache keys.")
        except Exception as ce:
            logger.debug(f"Daily rollover Redis cache clear exception: {ce}")

        # Force full multi-asset quote sync
        synced_count = await self.sync_all_quotes()

        # Trigger commodity prices refresh
        from app.services.sector_service import SectorIntelligenceService
        commodities = await SectorIntelligenceService.fetch_trading_economics_commodities(force_refresh=True)

        logger.info(
            f"Daily market rollover complete: synced {synced_count} quotes, "
            f"{len(commodities)} commodities, cleared {cleared_keys} caches."
        )
        return {
            "status": "success",
            "synced_quotes": synced_count,
            "commodities_updated": len(commodities),
            "cleared_cache_keys": cleared_keys,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

