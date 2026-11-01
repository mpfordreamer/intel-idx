#!/usr/bin/env python3
"""
test_all_domain_dispatches_to_phone.py — Live WhatsApp Multi-Domain Dispatch Test.
Sequentially generates and dispatches live market intelligence alerts for:
1. BTC (Bitcoin Intelligence)
2. XAU (Spot Gold & Macro Radar)
3. US (Wall Street & S&P 500)
4. IDX (Indonesian Stock Exchange BEI/IHSG)
5. MACRO (Global Macro & 12 Commodities)

Target Phone: 6285183071646@c.us

Run in terminal:
    python tests/test_all_domain_dispatches_to_phone.py
"""

import asyncio
from datetime import datetime
from pathlib import Path
import sys
import time

# Ensure backend root on sys.path
backend_root = Path(__file__).resolve().parent.parent
if str(backend_root) not in sys.path:
    sys.path.insert(0, str(backend_root))

from httpx import ASGITransport, AsyncClient
from app.main import create_app
from app.config import get_settings

app = create_app()
settings = get_settings()

TARGET_PHONE = "6285183071646@c.us"

DOMAINS = [
    {
        "key": "btc",
        "name": "🟠 Bitcoin Intelligence",
        "desc": "Spot Price, Halving Cycle, Institutional ETF Flows, SMC Levels",
    },
    {
        "key": "xau",
        "name": "🟡 Spot Gold & Macro",
        "desc": "XAU/USD Spot, US 10Y TIPS Yield, DXY Index, Gold Mining Proxies",
    },
    {
        "key": "us",
        "name": "🇺🇸 Wall Street & S&P 500",
        "desc": "US Sector Stances, Tech/Macro Rotation, Benchmark ETFs (SPY/QQQ/SMH)",
    },
    {
        "key": "idx",
        "name": "🇮🇩 IDX Domestic (BEI/IHSG)",
        "desc": "11 IDX-IC Sectors, Smart Money Accumulation, Corporate Actions",
    },
    {
        "key": "macro",
        "name": "🌐 Global Macro & Commodities",
        "desc": "12 Commodities (Oil, Gold, Coal, CPO, Nickel), Inflation Hedge",
    },
]


def print_banner(text: str):
    print("\n" + "=" * 78)
    print(f"  {text}")
    print("=" * 78)


def print_step(step_num: int, total_steps: int, title: str):
    print(f"\n[{step_num}/{total_steps}] 🚀 {title}")
    print("-" * 78)


async def main():
    print_banner("IDX-INTEL AI: LIVE MULTI-DOMAIN WHATSAPP ALERT DISPATCH TEST")
    print(f"  Target Nomor WhatsApp : {TARGET_PHONE}")
    print(f"  WAHA Session Name     : {settings.WAHA_SESSION}")
    print(f"  Waktu Eksekusi        : {datetime.now().strftime('%Y-%m-%d %H:%M:%S WIB')}")

    transport = ASGITransport(app=app)
    results_summary = []

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # =====================================================================
        # PRE-FLIGHT CHECK: WAHA SESSION HEALTH
        # =====================================================================
        print_step(0, len(DOMAINS), "Pre-Flight Check: WAHA Connection Status")
        status_resp = await client.get("/api/v1/waha/status")
        if status_resp.status_code == 200:
            s_data = status_resp.json()
            state = s_data.get("state", "UNKNOWN")
            print(f"  [INFO] WAHA Session State : {state} (Session: {s_data.get('session_id')})")
            if state != "WORKING":
                print(f"\n  ⚠️  [PERINGATAN] Sesi WAHA berstatus '{state}', bukan 'WORKING'.")
                print("  Pastikan Anda telah memindai QR code di http://localhost:3002/dashboard/ atau http://localhost:8045/api/v1/waha/qr/view")
                if state == "FAILED":
                    print("  Mencoba menyegarkan sesi via restart...")
                    await client.post("/api/v1/waha/restart")
        else:
            print(f"  [WARN] Endpoint status merespons HTTP {status_resp.status_code}")

        # =====================================================================
        # LOOP DOMAIN DISPATCHES
        # =====================================================================
        for idx, dom in enumerate(DOMAINS, start=1):
            key = dom["key"]
            name = dom["name"]
            desc = dom["desc"]

            print_step(idx, len(DOMAINS), f"Generating & Dispatching {name}")
            print(f"  Cakupan Data  : {desc}")
            print(f"  Target Nomor  : {TARGET_PHONE}")

            start_t = time.perf_counter()
            try:
                # Dispatch alert without manual message to trigger auto-generation from live intelligence
                resp = await client.post(
                    "/api/v1/broadcast/whatsapp",
                    json={
                        "category": key,
                        "target": TARGET_PHONE,
                    },
                )
                latency_ms = round((time.perf_counter() - start_t) * 1000, 1)

                if resp.status_code == 200:
                    data = resp.json()
                    wa_res = data.get("platforms_dispatched", {}).get("whatsapp", {})
                    delivered = wa_res.get("delivered", False)
                    detail = wa_res.get("detail", "N/A")
                    rec = data.get("headline_recommendation", "N/A")
                    title = data.get("title", f"{key.upper()} Intelligence")

                    print(f"  [HTTP 200] Latensi      : {latency_ms} ms")
                    print(f"  Rekomendasi AI          : 🎯 {rec}")
                    print(f"  Judul Intelijen         : {title}")
                    print(f"  Status Terkirim         : {'✅ SUKSES (DELIVERED)' if delivered else '❌ GAGAL'}")
                    print(f"  Detail Gateway          : {detail}")

                    results_summary.append({
                        "domain": key.upper(),
                        "name": name,
                        "rec": rec,
                        "delivered": delivered,
                        "latency_ms": latency_ms,
                        "detail": detail,
                    })
                else:
                    print(f"  [ERROR] HTTP {resp.status_code}: {resp.text}")
                    results_summary.append({
                        "domain": key.upper(),
                        "name": name,
                        "rec": "ERROR",
                        "delivered": False,
                        "latency_ms": latency_ms,
                        "detail": f"HTTP {resp.status_code}",
                    })
            except Exception as e:
                print(f"  [EXCEPTION] Gagal mengirim domain {key}: {e}")
                results_summary.append({
                    "domain": key.upper(),
                    "name": name,
                    "rec": "EXCEPTION",
                    "delivered": False,
                    "latency_ms": 0,
                    "detail": str(e),
                })

            # Interval 2.5 seconds to prevent rate-limiting and ensure sequential chat arrival
            if idx < len(DOMAINS):
                print("  ⏳ Menunggu jeda 2.5 detik sebelum pesan berikutnya...")
                await asyncio.sleep(2.5)

    # =========================================================================
    # FINAL STRUCTURED REPORT TABLE
    # =========================================================================
    print_banner("RINGKASAN HASIL PENGUJIAN MULTI-DOMAIN DISPATCH KE WHATSAPP")
    print(f"{'DOMAIN':<8} | {'NAMA INTELIJEN':<30} | {'REKOMENDASI':<18} | {'STATUS':<15} | {'LATENSI'}")
    print("-" * 78)

    all_delivered = True
    for r in results_summary:
        status_str = "✅ DELIVERED" if r["delivered"] else "❌ FAILED"
        if not r["delivered"]:
            all_delivered = False
        print(f"{r['domain']:<8} | {r['name']:<30} | {r['rec']:<18} | {status_str:<15} | {r['latency_ms']} ms")

    print("-" * 78)
    if all_delivered:
        print("  🎉 SELURUH 5 DOMAIN PASAR BERHASIL TERKIRIM DAN DITERIMA DI WHATSAPP!")
        print(f"     Silakan periksa aplikasi WhatsApp Anda di nomor {TARGET_PHONE}.\n")
    else:
        print("  ⚠️  Beberapa pesan belum terkirim. Periksa detail gateway pada log di atas.\n")


if __name__ == "__main__":
    asyncio.run(main())

