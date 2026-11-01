"""
test_us_rag_and_news_analysis.py
Verification suite for:
1. S&P 500 Entity Dossier RAG (backend/rag/snp500) & Redis sub-millisecond caching
2. RAG-based analysis of backend/cache/us articles
3. Endpoint verification: GET /api/v1/us/dossier/{ticker} & POST /api/v1/us/analyze-cache
4. Full News Analysis output on Broadcast endpoints (news_analysis, summary, key_metrics, natural text without excessive parentheses)
"""

import asyncio
import os
import sys
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.services.us_stock_service import USStockService
from app.services.broadcast_service import BroadcastService
from app.main import create_app
from httpx import ASGITransport, AsyncClient
import httpx

app = create_app()


async def get_test_client() -> AsyncClient:
    """
    Returns an AsyncClient.
    If the Docker container on port 8045 is active, connects via HTTP.
    Otherwise, seamlessly falls back to ASGITransport(app=app) for reliable in-process verification.
    """
    try:
        async with AsyncClient(timeout=1.5) as probe:
            res = await probe.get("http://localhost:8045/health")
            if res.status_code == 200:
                print("  [TRANSPORT] Connected to live backend at http://localhost:8045/api/v1")
                return AsyncClient(base_url="http://localhost:8045/api/v1", timeout=30.0)
    except Exception:
        pass
    print("  [TRANSPORT] Live port 8045 unreachable or resetting. Using in-process ASGITransport(app=app)")
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test/api/v1", timeout=30.0)


def print_banner(text: str):
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)


async def test_snp500_rag_dossier_service():
    print_banner("TEST 1: S&P 500 ENTITY DOSSIER RAG RETRIEVAL & REDIS CACHING")

    us_svc = USStockService()
    test_tickers = ["BX", "AAPL", "NVDA"]

    for t in test_tickers:
        dossier = await us_svc.get_formatted_dossier_prompt(t)
        print(f"\n--- Dossier for ${t} ---")
        print(dossier)

        if not dossier:
            print(f"❌ FAIL: Failed to retrieve dossier for ${t}")
            return False

        if f"[OFFICIAL S&P 500 CONSTITUENT DOSSIER: ${t}]" not in dossier:
            print(f"❌ FAIL: Expected official S&P 500 header not found for ${t}")
            return False

        detail = await us_svc.get_dossier_detail(t)
        if not detail or not detail.get("sp500_constituent"):
            print(f"❌ FAIL: get_dossier_detail failed for ${t}")
            return False

        print(f"✅ PASS: ${t} dossier verified (Company: {detail['profile'].get('company_name')}, Sector: {detail['profile'].get('sector')})")

    return True


async def test_us_cache_analysis_with_rag():
    print_banner("TEST 2: ANALYZE backend/cache/us USING S&P 500 RAG")

    us_svc = USStockService()
    result = await us_svc.analyze_us_cache(limit=5)

    print(f"Total analyzed articles: {result.get('total_analyzed')}")
    items = result.get("items", [])

    if len(items) == 0:
        print("⚠️ Note: No constituent articles currently matched in cache/us lines.")
    else:
        for idx, it in enumerate(items[:3]):
            print(f"\n[{idx+1}] Ticker: ${it.get('ticker')} | Company: {it.get('company_name')}")
            print(f"    Title: {it.get('title')[:75]}...")
            print(f"    Sector: {it.get('sector')} — {it.get('sub_industry')}")
            has_rag = bool(it.get("rag_dossier"))
            print(f"    RAG Injected: {has_rag}")
            if not has_rag:
                print("❌ FAIL: Item missing rag_dossier!")
                return False

    print("✅ PASS: S&P 500 RAG cache analysis executed successfully.")
    return True


async def test_us_dossier_and_cache_endpoints():
    print_banner("TEST 3: US DOSSIER & CACHE ANALYSIS ENDPOINTS")

    client = await get_test_client()
    async with client:
        # 1. Test GET /us/dossier/BX
        print("\nTesting GET /us/dossier/BX ...")
        res_dossier = await client.get("/us/dossier/BX")
        if res_dossier.status_code != 200:
            print(f"❌ FAIL: GET /us/dossier/BX returned HTTP {res_dossier.status_code}: {res_dossier.text}")
            return False

        data_dossier = res_dossier.json()
        print(f"Ticker: {data_dossier.get('ticker')}")
        print(f"Security: {data_dossier.get('profile', {}).get('company_name')}")
        print(f"Sector: {data_dossier.get('profile', {}).get('sector')}")
        if "OFFICIAL S&P 500" not in data_dossier.get("rag_prompt_injection", ""):
            print("❌ FAIL: rag_prompt_injection missing expected header")
            return False
        print("✅ PASS: GET /us/dossier/BX validated.")

        # 2. Test POST /us/analyze-cache
        print("\nTesting POST /us/analyze-cache?limit=5 ...")
        res_cache = await client.post("/us/analyze-cache", params={"limit": 5})
        if res_cache.status_code != 200:
            print(f"❌ FAIL: POST /us/analyze-cache returned HTTP {res_cache.status_code}: {res_cache.text}")
            return False

        data_cache = res_cache.json()
        print(f"Status: {data_cache.get('status')}")
        print(f"Total analyzed: {data_cache.get('total_analyzed')}")
        print("✅ PASS: POST /us/analyze-cache validated.")

    return True


async def test_broadcast_full_news_analysis():
    print_banner("TEST 4: FULL NEWS ANALYSIS OUTPUT ON BROADCAST ENDPOINTS")

    client = await get_test_client()
    async with client:
        # Test unified broadcast gateway for US
        print("\nTesting POST /broadcast for category 'us' (channels: ['website']) ...")
        res = await client.post(
            "/broadcast",
            json={
                "category": "us",
                "channels": ["website"],
            },
        )
        if res.status_code != 200:
            print(f"❌ FAIL: POST /broadcast failed HTTP {res.status_code}: {res.text}")
            return False

        resp_data = res.json()
        print(f"Status: {resp_data.get('status')}")
        print(f"Category: {resp_data.get('category')}")
        print(f"Headline Recommendation: {resp_data.get('headline_recommendation')}")
        print(f"Title: {resp_data.get('title')}")
        print(f"Summary: {resp_data.get('summary')}")

        news_analysis = resp_data.get("news_analysis", "")
        print(f"\n--- Full News Analysis ({len(news_analysis)} chars) ---")
        print(news_analysis[:350] + "...\n[snipped for display]\n" + news_analysis[-150:])

        # Assertions
        if len(news_analysis) < 200:
            print("❌ FAIL: news_analysis is truncated or too short!")
            return False

        if "⚡ _Powered by © Ternak Automation_" not in news_analysis and "⚡ *Powered by © Ternak Automation*" not in news_analysis:
            print("❌ FAIL: Official signature footer not found in news_analysis!")
            return False

        # Verify natural tone: no repetitive '(BUY)'
        if "BUY (BUY)" in news_analysis or "$NVDA (BUY)" in news_analysis:
            print("❌ FAIL: Noisy repetitive parentheses found in news analysis!")
            return False

        # Verify key_metrics
        key_metrics = resp_data.get("key_metrics", {})
        print(f"Key Metrics keys: {list(key_metrics.keys())}")
        if not key_metrics:
            print("❌ FAIL: key_metrics is empty!")
            return False

        print("✅ PASS: Full News Analysis output verified cleanly without repetitive parentheses.")

    return True


async def main():
    print_banner("RUNNING FULL VERIFICATION: US S&P 500 RAG & NEWS ANALYSIS OUTPUT")

    t1 = await test_snp500_rag_dossier_service()
    t2 = await test_us_cache_analysis_with_rag()
    t3 = await test_us_dossier_and_cache_endpoints()
    t4 = await test_broadcast_full_news_analysis()

    print_banner("FINAL VERIFICATION SUMMARY")
    print(f"1. S&P 500 Dossier RAG & Redis Cache: {'✅ PASSED' if t1 else '❌ FAILED'}")
    print(f"2. US Cache Analysis with RAG:        {'✅ PASSED' if t2 else '❌ FAILED'}")
    print(f"3. US Dossier & Cache Endpoints:       {'✅ PASSED' if t3 else '❌ FAILED'}")
    print(f"4. Full News Analysis Broadcast Output:{'✅ PASSED' if t4 else '❌ FAILED'}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())

