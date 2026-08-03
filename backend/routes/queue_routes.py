"""
Çalışan sıra alma ve sorgulama API'leri.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from backend.models import TakeNumberRequest, TakeNumberResponse, QueueStatusResponse
from backend.services import queue_service
from backend.services.websocket_manager import manager

from backend.routes.settings_routes import fetch_settings_dict

router = APIRouter(prefix="/api/queue", tags=["queue"])


@router.post("/take-number", response_model=TakeNumberResponse)
async def take_number(req: TakeNumberRequest):
    """
    Çalışan sıra alır.
    - Sistem sıra alımına açık mı kontrol eder
    - Çalışanı doğrular
    - Zaten sırada ise mevcut sırasını döner (mükerrer engeli)
    - Yeni sıra numarası üretir
    """
    settings = await fetch_settings_dict()
    if not settings.get("queue_enabled", True):
        raise HTTPException(status_code=400, detail="Sıra alma sistemi geçici olarak kapatılmıştır.")

    # Çalışanı bul
    employee = await queue_service.find_employee(req.full_name, req.tc_last4)
    if not employee:
        raise HTTPException(status_code=404, detail="Çalışan bulunamadı. Lütfen bilgilerinizi kontrol edin.")

    if employee.get("period_closed"):
        raise HTTPException(status_code=400, detail="Henüz ödeme sezonu başlatılmamıştır.")


    # Zaten ödendi mi?
    if employee["status"] == "PAID":
        raise HTTPException(status_code=400, detail="Maaşınız zaten ödenmiştir.")

    # Zaten sırada mı?
    existing = await queue_service.get_existing_ticket(employee["id"])
    if existing:
        # Mevcut sırasını döndür
        position = await queue_service.get_queue_position(existing["id"])
        return TakeNumberResponse(
            ticket_id=existing["id"],
            queue_number=existing["queue_number"],
            position=position["ahead_count"] + 1 if position else 1,
            ahead_count=position["ahead_count"] if position else 0,
            current_serving=position["current_serving"] if position else None,
            estimated_wait=position["estimated_wait"] if position else 0
        )

    # Yeni sıra numarası ata
    result = await queue_service.generate_queue_number(employee["id"])
    position = await queue_service.get_queue_position(result["ticket_id"])

    return TakeNumberResponse(
        ticket_id=result["ticket_id"],
        queue_number=result["queue_number"],
        position=position["ahead_count"] + 1 if position else 1,
        ahead_count=position["ahead_count"] if position else 0,
        current_serving=position["current_serving"] if position else None,
        estimated_wait=position["estimated_wait"] if position else 0
    )


@router.get("/status")
async def get_status(ticket_id: int):
    """Sıra durumu sorgulama (polling endpoint)."""
    position = await queue_service.get_queue_position(ticket_id)
    if not position:
        raise HTTPException(status_code=404, detail="Sıra bilgisi bulunamadı.")

    return position


@router.post("/cancel")
async def cancel_queue_ticket(ticket_id: int):
    """Çalışan sıradan çıkar (sırasını iptal eder)."""
    success = await queue_service.cancel_queue(ticket_id)
    if not success:
        raise HTTPException(status_code=400, detail="Sıra iptal edilemedi veya işlem bulunamadı.")

    # WebSocket ile tüm panellere bildirim gönder
    await manager.broadcast_admin({"type": "QUEUE_UPDATED"})
    await manager.broadcast_tv({"type": "QUEUE_UPDATED"})
    return {"message": "Sıranız iptal edildi."}


# ── WebSocket ──

@router.websocket("/ws/{ticket_id}")
async def websocket_queue(websocket: WebSocket, ticket_id: int):
    """Çalışan sıra takibi WebSocket endpoint."""
    await manager.connect_employee(ticket_id, websocket)
    try:
        # İlk bağlantıda mevcut durumu gönder
        position = await queue_service.get_queue_position(ticket_id)
        if position:
            await websocket.send_json(position)

        # Bağlantıyı canlı tut
        while True:
            # Client'tan ping/pong bekle
            data = await websocket.receive_text()
            # Ping aldıysa pong gönder
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        manager.disconnect_employee(ticket_id)
    except Exception:
        manager.disconnect_employee(ticket_id)
