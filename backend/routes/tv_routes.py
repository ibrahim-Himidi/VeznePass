"""
TV/Bekleme salonu ekranı API'leri.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.services import queue_service
from backend.services.websocket_manager import manager

from backend.routes.settings_routes import fetch_settings_dict

router = APIRouter(prefix="/api/tv", tags=["tv"])


@router.get("/current")
async def get_current():
    """Şu an çağrılan + son 3 çağrılan kişi bilgisi ve TV açık/kapalı durumu."""
    tv_data = await queue_service.get_tv_data()
    settings = await fetch_settings_dict()
    tv_data["tv_enabled"] = settings.get("tv_enabled", True)
    return tv_data


# ── WebSocket ──

@router.websocket("/ws")
async def websocket_tv(websocket: WebSocket):
    """TV ekranı gerçek zamanlı güncellemeler."""
    await manager.connect_tv(websocket)
    try:
        # İlk bağlantıda mevcut durumu gönder
        data = await queue_service.get_tv_data()
        settings = await fetch_settings_dict()
        data["tv_enabled"] = settings.get("tv_enabled", True)
        await websocket.send_json({"type": "INIT", **data})

        # Bağlantıyı canlı tut
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        manager.disconnect_tv(websocket)
    except Exception:
        manager.disconnect_tv(websocket)
