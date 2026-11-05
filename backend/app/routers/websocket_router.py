"""
websocket_router.py — Full Duplex WebSocket Endpoint for Real-Time Market Streaming.
Path: /ws/market-stream
Emits 1-second cadence tick payloads for BTC, IHSG, S&P 500, and XAU.
"""

import json
import time
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.services.realtime_stream_service import manager, LIVE_PRICES_STATE
from app.utils.logger import get_logger

logger = get_logger("routers.websocket")

router = APIRouter(tags=["Real-Time Streaming WebSocket"])


@router.websocket("/ws/market-stream")
async def websocket_market_stream(websocket: WebSocket):
    """
    Full Duplex WebSocket endpoint for 1-second market ticks.
    Client can send:
    - {"action": "subscribe", "assets": ["BTC", "IHSG", "SPX", "XAU"]}
    - {"action": "ping"} -> responds with {"type": "pong", "timestamp": ...}
    - {"action": "get_snapshot"} -> responds with immediate 4-asset dictionary
    """
    await manager.connect(websocket)

    # Immediately push baseline snapshot to newly connected client
    try:
        now_ts = int(time.time())
        snapshot_payload = {
            "type": "snapshot",
            "timestamp": now_ts,
            "data": list(LIVE_PRICES_STATE.values()),
        }
        await websocket.send_text(json.dumps(snapshot_payload))
    except Exception as e:
        logger.debug(f"Error sending initial snapshot to client: {e}")

    try:
        while True:
            raw_text = await websocket.receive_text()
            if not raw_text:
                continue

            try:
                msg = json.loads(raw_text)
                action = msg.get("action", "").lower()

                if action == "ping":
                    pong_payload = {"type": "pong", "timestamp": int(time.time())}
                    await websocket.send_text(json.dumps(pong_payload))

                elif action == "subscribe":
                    assets = msg.get("assets", ["BTC", "IHSG", "SPX", "XAU"])
                    manager.update_subscription(websocket, assets)
                    ack = {"type": "subscribed", "assets": list(assets)}
                    await websocket.send_text(json.dumps(ack))

                elif action == "get_snapshot":
                    snap = {
                        "type": "snapshot",
                        "timestamp": int(time.time()),
                        "data": list(LIVE_PRICES_STATE.values()),
                    }
                    await websocket.send_text(json.dumps(snap))

            except json.JSONDecodeError:
                pass

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.warning(f"WebSocket client error: {e}")
        manager.disconnect(websocket)

