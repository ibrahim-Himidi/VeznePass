"""
Admin/Vezne API'leri — Excel yükleme, sıra yönetimi, arama.
"""

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Query
from backend.services import queue_service, excel_service
from backend.services.websocket_manager import manager

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/upload-excel")
async def upload_excel(
    file: UploadFile = File(...), 
    period_name: str = Form("Maaş Dönemi"),
    rows_per_page: int = Form(25)
):
    """Excel dosyası yükleyerek yeni maaş dönemi başlatır."""
    if not file.filename.endswith(('.xlsx', '.xls')):
        raise HTTPException(status_code=400, detail="Sadece .xlsx dosyaları kabul edilir.")

    content = await file.read()
    count, error = await excel_service.parse_and_import_excel(content, period_name, rows_per_page)

    if count == 0 and error:
        raise HTTPException(status_code=400, detail=error)

    return {
        "success": True,
        "message": f"{count} çalışan başarıyla yüklendi.",
        "count": count,
        "errors": error if error else None
    }






@router.post("/call-next")
async def call_next():
    """Sıradaki bir sonraki kişiyi çağırır."""
    result = await queue_service.call_next()
    if not result:
        raise HTTPException(status_code=404, detail="Sırada bekleyen kimse yok.")

    # WebSocket bildirimleri
    tv_data = await queue_service.get_tv_data()
    waiting_ids = await queue_service.get_all_waiting_ticket_ids()

    async def get_employee_data(ticket_id):
        return await queue_service.get_queue_position(ticket_id)

    await manager.notify_queue_update(
        affected_ticket_ids=waiting_ids,
        tv_data={"type": "CALL", **tv_data},
        employee_data_fn=get_employee_data
    )

    # Çağrılan kişiye de bildirim
    called_ticket_id = result["queue_id"]
    called_data = await queue_service.get_queue_position(called_ticket_id)
    if called_data:
        await manager.notify_employee(called_ticket_id, called_data)

    return result


@router.post("/mark-paid/{queue_id}")
async def mark_paid(queue_id: int):
    """Ödeme yapıldı olarak işaretler."""
    success = await queue_service.mark_paid(queue_id)
    if not success:
        raise HTTPException(status_code=400, detail="İşlem gerçekleştirilemedi.")

    # WebSocket bildirimleri
    tv_data = await queue_service.get_tv_data()
    waiting_ids = await queue_service.get_all_waiting_ticket_ids()

    async def get_employee_data(ticket_id):
        return await queue_service.get_queue_position(ticket_id)

    await manager.notify_queue_update(
        affected_ticket_ids=waiting_ids,
        tv_data={"type": "PAID", **tv_data},
        employee_data_fn=get_employee_data
    )

    # Ödenen kişiye bildirim
    completed_data = await queue_service.get_queue_position(queue_id)
    if completed_data:
        await manager.notify_employee(queue_id, completed_data)

    return {"success": True, "message": "Ödeme kaydedildi."}


@router.post("/skip/{queue_id}")
async def skip_current(queue_id: int):
    """Gelmeyeni atlar."""
    success = await queue_service.skip_current(queue_id)
    if not success:
        raise HTTPException(status_code=400, detail="İşlem gerçekleştirilemedi.")

    # Atlanan kişiye bildirim
    skipped_data = await queue_service.get_queue_position(queue_id)
    if skipped_data:
        await manager.notify_employee(queue_id, skipped_data)

    # TV bildirimi
    tv_data = await queue_service.get_tv_data()
    await manager.broadcast_tv({"type": "SKIP", **tv_data})

    return {"success": True, "message": "Kişi atlandı."}


@router.post("/call-specific/{queue_id}")
async def call_specific(queue_id: int):
    """Belirli bir kişiyi sıra dışı çağırır."""
    result = await queue_service.call_specific(queue_id)
    if not result:
        raise HTTPException(status_code=404, detail="Kişi bulunamadı veya zaten sırada değil.")

    # WebSocket bildirimleri
    tv_data = await queue_service.get_tv_data()
    waiting_ids = await queue_service.get_all_waiting_ticket_ids()

    async def get_employee_data(ticket_id):
        return await queue_service.get_queue_position(ticket_id)

    await manager.notify_queue_update(
        affected_ticket_ids=waiting_ids,
        tv_data={"type": "CALL", **tv_data},
        employee_data_fn=get_employee_data
    )

    # Çağrılan kişiye bildirim
    called_data = await queue_service.get_queue_position(queue_id)
    if called_data:
        await manager.notify_employee(queue_id, called_data)

    return result


@router.post("/instant-pay/{employee_id}")
async def instant_pay(employee_id: int):
    """Sıra almamış çalışana anında ödeme yapar."""
    result = await queue_service.instant_pay(employee_id)
    if not result:
        raise HTTPException(status_code=404, detail="Çalışan bulunamadı veya zaten ödendi.")

    return result


@router.get("/queue-list")
async def get_queue_list():
    """Aktif sıra listesini döndürür."""
    return await queue_service.get_queue_list()


@router.get("/no-queue-list")
async def get_no_queue_list(q: str = Query("", description="Arama terimi")):
    """Sıra almamış çalışanları döndürür."""
    return await queue_service.get_no_queue_list(q)


@router.get("/search")
async def search_employees(q: str = Query(..., min_length=1, description="Arama terimi")):
    """Tüm çalışanlarda arama yapar."""
    return await queue_service.search_employees(q)


@router.get("/stats")
async def get_stats():
    """Dönem istatistiklerini döndürür."""
    return await queue_service.get_stats()


@router.get("/export-excel")
async def export_excel():
    """Mevcut dönemin güncel durumunu gösteren Excel raporunu indirir."""
    from fastapi.responses import StreamingResponse
    excel_stream = await excel_service.export_period_excel()
    if not excel_stream:
        raise HTTPException(status_code=404, detail="Aktif ödeme dönemi bulunamadı.")
    
    headers = {
        "Content-Disposition": "attachment; filename=maas_odeme_raporu.xlsx"
    }
    return StreamingResponse(
        excel_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers
    )


@router.post("/close-period")
async def close_period():
    """Aktif ödeme dönemini kapatır."""
    success = await excel_service.close_active_period()
    if not success:
        raise HTTPException(status_code=400, detail="Kapatılacak aktif bir dönem bulunamadı.")

    # WebSocket üzerinden TV ve tüm çalışanlara dönemin kapandığını yayınla
    await manager.broadcast_tv({"type": "PERIOD_CLOSED", "period_closed": True, "current": None, "recent": []})
    await manager.notify_queue_update(
        affected_ticket_ids=[],
        tv_data={"type": "PERIOD_CLOSED", "period_closed": True, "current": None, "recent": []},
        employee_data_fn=None
    )

    return {
        "success": True,
        "message": "Ödeme dönemi başarıyla kapatıldı."
    }
