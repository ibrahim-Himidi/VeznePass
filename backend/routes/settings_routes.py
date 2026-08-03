"""
Admin Ayarlar ve Analiz API Router'ı — Sistem Şalterleri, Ödemeler ve Analizler.
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List
from backend.database import get_db
from backend.services.websocket_manager import manager

router = APIRouter(prefix="/api/settings", tags=["settings"])


class SettingsUpdatePayload(BaseModel):
    tv_enabled: Optional[bool] = None
    queue_enabled: Optional[bool] = None


async def fetch_settings_dict():
    """Veritabanından tüm ayarları sözlük olarak çeker."""
    db = await get_db()
    try:
        cursor = await db.execute("SELECT key, value FROM system_settings")
        rows = await cursor.fetchall()
        settings = {}
        for row in rows:
            settings[row["key"]] = row["value"]
        
        return {
            "tv_enabled": settings.get("tv_enabled", "1") == "1",
            "queue_enabled": settings.get("queue_enabled", "1") == "1"
        }
    finally:
        await db.close()


@router.get("")
async def get_settings():
    """Mevcut sistem ayarlarını getirir."""
    return await fetch_settings_dict()


@router.post("")
async def update_settings(payload: SettingsUpdatePayload):
    """Sistem ayarlarını günceller ve değişiklikleri yayınlar."""
    db = await get_db()
    try:
        if payload.tv_enabled is not None:
            val = "1" if payload.tv_enabled else "0"
            await db.execute("INSERT INTO system_settings (key, value) VALUES ('tv_enabled', ?) ON CONFLICT(key) DO UPDATE SET value=?", (val, val))

        if payload.queue_enabled is not None:
            val = "1" if payload.queue_enabled else "0"
            await db.execute("INSERT INTO system_settings (key, value) VALUES ('queue_enabled', ?) ON CONFLICT(key) DO UPDATE SET value=?", (val, val))

        await db.commit()
    finally:
        await db.close()

    updated = await fetch_settings_dict()

    # TV & Çalışan ekranlarına anlık durum bildir
    await manager.broadcast_tv({"type": "SETTINGS_UPDATE", "settings": updated})
    
    return {"success": True, "settings": updated}


@router.get("/paid-list")
async def get_paid_list(q: str = Query("", description="Arama terimi")):
    """Ödemesi tamamlanmış çalışanların listesini ve detaylarını getirir."""
    db = await get_db()
    try:
        cursor = await db.execute("SELECT id FROM payroll_periods WHERE is_active = 1 LIMIT 1")
        period = await cursor.fetchone()
        if not period:
            return {"total_count": 0, "total_sum": 0, "items": []}

        query = """
            SELECT 
                e.id as employee_id,
                e.full_name,
                e.tc_last4,
                e.amount,
                e.page_no,
                e.line_no,
                q.queue_number,
                q.completed_at,
                q.called_at,
                q.created_at as queue_created_at
            FROM employees e
            LEFT JOIN queue q ON e.id = q.employee_id
            WHERE e.period_id = ? AND e.status = 'PAID'
        """
        params = [period["id"]]
        if q.strip():
            query += " AND (e.full_name LIKE ? OR e.tc_last4 LIKE ? OR q.queue_number LIKE ?)"
            term = f"%{q.strip()}%"
            params.extend([term, term, term])

        query += " ORDER BY q.completed_at DESC"

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()

        total_paid_sum = sum(r["amount"] for r in rows)

        items = []
        for r in rows:
            items.append({
                "employee_id": r["employee_id"],
                "full_name": r["full_name"],
                "tc_last4": r["tc_last4"],
                "amount": r["amount"],
                "page_no": r["page_no"],
                "line_no": r["line_no"],
                "queue_number": r["queue_number"] or "Sırasız (Direkt)",
                "completed_at": r["completed_at"] or "-"
            })

        return {
            "total_count": len(items),
            "total_sum": total_paid_sum,
            "items": items
        }
    finally:
        await db.close()


@router.get("/unpaid-list")
async def get_unpaid_list(q: str = Query("", description="Arama terimi")):
    """Henüz ödeme almamış tüm çalışanların listesi (Sıradakiler ve Sıra Almayanlar)."""
    db = await get_db()
    try:
        cursor = await db.execute("SELECT id FROM payroll_periods WHERE is_active = 1 LIMIT 1")
        period = await cursor.fetchone()
        if not period:
            return {"total_count": 0, "total_sum": 0, "items": []}

        query = """
            SELECT 
                e.id as employee_id,
                e.full_name,
                e.tc_last4,
                e.amount,
                e.page_no,
                e.line_no,
                e.status as employee_status,
                q.id as queue_id,
                q.queue_number,
                q.status as queue_status,
                q.created_at as queue_created_at
            FROM employees e
            LEFT JOIN queue q ON e.id = q.employee_id
            WHERE e.period_id = ? AND e.status != 'PAID'
        """
        params = [period["id"]]
        if q.strip():
            query += " AND (e.full_name LIKE ? OR e.tc_last4 LIKE ? OR q.queue_number LIKE ?)"
            term = f"%{q.strip()}%"
            params.extend([term, term, term])

        query += " ORDER BY e.page_no ASC, e.line_no ASC"

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()

        total_unpaid_sum = sum(r["amount"] for r in rows)

        items = []
        for r in rows:
            status_label = "Sıra Almadı"
            if r["queue_status"] == "WAITING":
                status_label = f"Sırada ({r['queue_number']})"
            elif r["queue_status"] == "CALLED":
                status_label = f"Veznede ({r['queue_number']})"
            elif r["queue_status"] == "SKIPPED":
                status_label = "Atlandı"

            items.append({
                "employee_id": r["employee_id"],
                "full_name": r["full_name"],
                "tc_last4": r["tc_last4"],
                "amount": r["amount"],
                "page_no": r["page_no"],
                "line_no": r["line_no"],
                "queue_number": r["queue_number"],
                "status": status_label,
                "has_queue": r["queue_id"] is not None
            })

        return {
            "total_count": len(items),
            "total_sum": total_unpaid_sum,
            "items": items
        }
    finally:
        await db.close()


@router.get("/analytics")
async def get_analytics():
    """Ödeme ve Sıra Performans Analizi."""
    db = await get_db()
    try:
        # Aktif dönem bul
        cursor = await db.execute("SELECT id, period_name FROM payroll_periods WHERE is_active = 1 LIMIT 1")
        period = await cursor.fetchone()
        if not period:
            return {
                "active_period": False,
                "period_name": "",
                "total_budget": 0,
                "paid_sum": 0,
                "unpaid_sum": 0,
                "completion_percentage": 0,
                "total_employees": 0,
                "paid_employees": 0,
                "unpaid_employees": 0,
                "avg_wait_minutes": 0,
                "avg_process_minutes": 0,
                "hourly_stats": []
            }

        period_id = period["id"]

        # Genel Ödeme Toplamları
        cursor = await db.execute("""
            SELECT 
                COUNT(*) as total_employees,
                SUM(amount) as total_budget,
                SUM(CASE WHEN status = 'PAID' THEN amount ELSE 0 END) as paid_sum,
                SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END) as paid_count,
                SUM(CASE WHEN status != 'PAID' THEN amount ELSE 0 END) as unpaid_sum,
                SUM(CASE WHEN status != 'PAID' THEN 1 ELSE 0 END) as unpaid_count
            FROM employees
            WHERE period_id = ?
        """, (period_id,))
        stats = await cursor.fetchone()

        total_budget = stats["total_budget"] or 0
        paid_sum = stats["paid_sum"] or 0
        unpaid_sum = stats["unpaid_sum"] or 0
        total_employees = stats["total_employees"] or 0
        paid_count = stats["paid_count"] or 0
        unpaid_count = stats["unpaid_count"] or 0

        pct = round((paid_sum / total_budget * 100), 1) if total_budget > 0 else 0

        # Bekleme & İşlem süreleri (Saniyenin dakikaya çevrilmesi)
        cursor = await db.execute("""
            SELECT 
                AVG(STRFTIME('%s', called_at) - STRFTIME('%s', created_at)) as avg_wait_sec,
                AVG(STRFTIME('%s', completed_at) - STRFTIME('%s', called_at)) as avg_process_sec
            FROM queue
            WHERE status = 'COMPLETED' AND called_at IS NOT NULL AND completed_at IS NOT NULL
        """)
        times = await cursor.fetchone()
        avg_wait_min = round((times["avg_wait_sec"] or 0) / 60, 1)
        avg_process_min = round((times["avg_process_sec"] or 0) / 60, 1)

        # Saatlik Ödeme Dağılımı
        cursor = await db.execute("""
            SELECT 
                STRFTIME('%H:00', completed_at) as hour,
                COUNT(*) as count,
                SUM(e.amount) as hourly_sum
            FROM queue q
            JOIN employees e ON q.employee_id = e.id
            WHERE q.status = 'COMPLETED' AND q.completed_at IS NOT NULL
            GROUP BY hour
            ORDER BY hour ASC
        """)
        hourly_rows = await cursor.fetchall()
        hourly_stats = [{"hour": r["hour"], "count": r["count"], "sum": r["hourly_sum"] or 0} for r in hourly_rows]

        return {
            "active_period": True,
            "period_name": period["period_name"] or "Aktif Dönem",
            "total_budget": total_budget,
            "paid_sum": paid_sum,
            "unpaid_sum": unpaid_sum,
            "completion_percentage": pct,
            "total_employees": total_employees,
            "paid_employees": paid_count,
            "unpaid_employees": unpaid_count,
            "avg_wait_minutes": avg_wait_min,
            "avg_process_minutes": avg_process_min,
            "hourly_stats": hourly_stats
        }
    finally:
        await db.close()
