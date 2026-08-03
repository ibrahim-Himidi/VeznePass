"""
Sıra yönetim servisi — atomik sıra numarası üretimi ve sıra işlemleri.
"""

from backend.database import get_db
from typing import Optional, List, Tuple
import time


async def get_active_period_id() -> Optional[int]:
    """Aktif maaş döneminin ID'sini döndürür."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT id FROM payroll_periods WHERE is_active = 1 ORDER BY id DESC LIMIT 1"
        )
        row = await cursor.fetchone()
        return row["id"] if row else None
    finally:
        await db.close()


async def find_employee(full_name: str, tc_last4: str) -> Optional[dict]:
    """Çalışanı ad ve TC son 4 hane ile bulur."""
    period_id = await get_active_period_id()
    if not period_id:
        return {"period_closed": True}

    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT id, full_name, tc_last4, amount, page_no, line_no, status
               FROM employees
               WHERE period_id = ? AND full_name = ? COLLATE NOCASE AND tc_last4 = ?""",
            (period_id, full_name.strip(), tc_last4.strip())
        )
        row = await cursor.fetchone()
        if row:
            return dict(row)
        return None
    finally:
        await db.close()



async def get_existing_ticket(employee_id: int) -> Optional[dict]:
    """Çalışanın mevcut sıra bilgisini döndürür (mükerrer sıra engeli)."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT id, queue_number, status FROM queue
               WHERE employee_id = ? AND status IN ('WAITING', 'CALLED')""",
            (employee_id,)
        )
        row = await cursor.fetchone()
        if row:
            return dict(row)
        return None
    finally:
        await db.close()


async def generate_queue_number(employee_id: int) -> dict:
    """
    Atomik sıra numarası üretir.
    BEGIN IMMEDIATE ile eşzamanlılık koruması sağlar.
    Sıra formatı: A101, A102, ...
    """
    db = await get_db()
    try:
        # Atomik işlem başlat
        await db.execute("BEGIN IMMEDIATE")

        # Son sıra numarasını al
        cursor = await db.execute(
            "SELECT queue_number FROM queue ORDER BY id DESC LIMIT 1"
        )
        last = await cursor.fetchone()

        if last:
            # A101 -> 101 -> 102 -> A102
            last_num = int(last["queue_number"][1:])
            new_num = last_num + 1
        else:
            new_num = 101  # İlk sıra numarası

        queue_number = f"A{new_num}"

        # Sıraya ekle
        cursor = await db.execute(
            "INSERT INTO queue (employee_id, queue_number) VALUES (?, ?)",
            (employee_id, queue_number)
        )
        queue_id = cursor.lastrowid

        # Çalışan durumunu güncelle
        await db.execute(
            "UPDATE employees SET status = 'IN_QUEUE' WHERE id = ?",
            (employee_id,)
        )

        await db.commit()

        return {
            "ticket_id": queue_id,
            "queue_number": queue_number
        }
    except Exception as e:
        await db.rollback()
        raise e
    finally:
        await db.close()


async def get_queue_position(queue_id: int) -> dict:
    """Sıradaki pozisyon ve önündeki kişi sayısını hesaplar."""
    period_id = await get_active_period_id()
    if not period_id:
        return {"period_closed": True}

    db = await get_db()
    try:
        # Kendi sıra bilgisi
        cursor = await db.execute(
            """SELECT q.id, q.queue_number, q.status, q.employee_id,
                      e.full_name, e.amount, e.page_no, e.line_no
               FROM queue q
               JOIN employees e ON q.employee_id = e.id
               WHERE q.id = ? AND e.period_id = ?""",
            (queue_id, period_id)
        )
        ticket = await cursor.fetchone()
        if not ticket:
            return None


        # Önündeki kişi sayısı (WAITING durumunda ve daha küçük ID'li)
        cursor = await db.execute(
            "SELECT COUNT(*) as cnt FROM queue WHERE status = 'WAITING' AND id < ?",
            (queue_id,)
        )
        ahead = await cursor.fetchone()
        ahead_count = ahead["cnt"] if ahead else 0

        # Şu an işlem gören (CALLED durumundaki)
        cursor = await db.execute(
            """SELECT q.queue_number FROM queue q
               WHERE q.status = 'CALLED'
               ORDER BY q.called_at DESC LIMIT 1"""
        )
        current = await cursor.fetchone()
        current_serving = current["queue_number"] if current else None

        return {
            "ticket_id": queue_id,
            "queue_number": ticket["queue_number"],
            "status": ticket["status"],
            "ahead_count": ahead_count,
            "current_serving": current_serving,
            "estimated_wait": ahead_count * 40,  # saniye
            "employee_name": ticket["full_name"]
        }
    finally:
        await db.close()


async def call_next() -> Optional[dict]:
    """Sıradaki bir sonraki kişiyi çağırır."""
    period_id = await get_active_period_id()
    if not period_id:
        return None

    db = await get_db()
    try:
        await db.execute("BEGIN IMMEDIATE")

        cursor = await db.execute(
            """SELECT q.id, q.queue_number, q.employee_id,
                      e.full_name, e.amount, e.page_no, e.line_no, e.tc_last4
               FROM queue q
               JOIN employees e ON q.employee_id = e.id
               WHERE q.status = 'WAITING' AND e.period_id = ?
               ORDER BY q.id ASC LIMIT 1""",
            (period_id,)
        )
        next_in_queue = await cursor.fetchone()

        if not next_in_queue:
            await db.rollback()
            return None

        # CALLED durumuna güncelle
        await db.execute(
            "UPDATE queue SET status = 'CALLED', called_at = CURRENT_TIMESTAMP WHERE id = ?",
            (next_in_queue["id"],)
        )

        await db.commit()

        return {
            "queue_id": next_in_queue["id"],
            "queue_number": next_in_queue["queue_number"],
            "employee_name": next_in_queue["full_name"],
            "amount": next_in_queue["amount"],
            "page_no": next_in_queue["page_no"],
            "line_no": next_in_queue["line_no"],
            "tc_last4": next_in_queue["tc_last4"]
        }
    except Exception as e:
        await db.rollback()
        raise e
    finally:
        await db.close()



async def call_specific(queue_id: int) -> Optional[dict]:
    """Belirli bir kişiyi sıra dışı çağırır."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT q.id, q.queue_number, q.employee_id,
                      e.full_name, e.amount, e.page_no, e.line_no, e.tc_last4
               FROM queue q
               JOIN employees e ON q.employee_id = e.id
               WHERE q.id = ? AND q.status = 'WAITING'""",
            (queue_id,)
        )
        row = await cursor.fetchone()
        if not row:
            return None

        await db.execute(
            "UPDATE queue SET status = 'CALLED', called_at = CURRENT_TIMESTAMP WHERE id = ?",
            (queue_id,)
        )
        await db.commit()

        return {
            "queue_id": row["id"],
            "queue_number": row["queue_number"],
            "employee_name": row["full_name"],
            "amount": row["amount"],
            "page_no": row["page_no"],
            "line_no": row["line_no"],
            "tc_last4": row["tc_last4"]
        }
    finally:
        await db.close()


async def mark_paid(queue_id: int) -> bool:
    """Sıradaki kişiyi ödendi olarak işaretler."""
    db = await get_db()
    try:
        # Queue'yu COMPLETED yap (Hem WAITING hem CALLED olan kişiler ödendi olarak işaretlenebilir)
        cursor = await db.execute(
            """UPDATE queue SET status = 'COMPLETED', completed_at = CURRENT_TIMESTAMP
               WHERE id = ? AND status IN ('WAITING', 'CALLED')""",
            (queue_id,)
        )
        if cursor.rowcount == 0:
            return False

        # Employee'yi PAID yap
        await db.execute(
            """UPDATE employees SET status = 'PAID'
               WHERE id = (SELECT employee_id FROM queue WHERE id = ?)""",
            (queue_id,)
        )
        await db.commit()
        return True
    finally:
        await db.close()


async def skip_current(queue_id: int) -> bool:
    """Gelmeyeni atlar."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """UPDATE queue SET status = 'SKIPPED', completed_at = CURRENT_TIMESTAMP
               WHERE id = ? AND status IN ('WAITING', 'CALLED')""",
            (queue_id,)
        )
        if cursor.rowcount == 0:
            return False

        await db.execute(
            """UPDATE employees SET status = 'SKIPPED'
               WHERE id = (SELECT employee_id FROM queue WHERE id = ?)""",
            (queue_id,)
        )
        await db.commit()
        return True
    finally:
        await db.close()


async def instant_pay(employee_id: int) -> Optional[dict]:
    """
    Sıra almamış çalışana anında sıra verip ödeme yapar.
    Tek adımda: sıra ata → CALLED yap → COMPLETED yap → PAID yap.
    """
    db = await get_db()
    try:
        await db.execute("BEGIN IMMEDIATE")

        # Çalışanı kontrol et
        cursor = await db.execute(
            "SELECT id, full_name, amount, page_no, line_no, tc_last4 FROM employees WHERE id = ? AND status = 'PENDING'",
            (employee_id,)
        )
        emp = await cursor.fetchone()
        if not emp:
            await db.rollback()
            return None

        # Son sıra numarasını al
        cursor = await db.execute(
            "SELECT queue_number FROM queue ORDER BY id DESC LIMIT 1"
        )
        last = await cursor.fetchone()
        new_num = int(last["queue_number"][1:]) + 1 if last else 101
        queue_number = f"A{new_num}"

        # Sıraya ekle ve anında tamamla
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        cursor = await db.execute(
            """INSERT INTO queue (employee_id, queue_number, status, called_at, completed_at)
               VALUES (?, ?, 'COMPLETED', ?, ?)""",
            (employee_id, queue_number, now, now)
        )

        # Çalışanı PAID yap
        await db.execute(
            "UPDATE employees SET status = 'PAID' WHERE id = ?",
            (employee_id,)
        )

        await db.commit()

        return {
            "queue_id": cursor.lastrowid,
            "queue_number": queue_number,
            "employee_name": emp["full_name"],
            "amount": emp["amount"],
            "page_no": emp["page_no"],
            "line_no": emp["line_no"],
            "tc_last4": emp["tc_last4"]
        }
    except Exception as e:
        await db.rollback()
        raise e
    finally:
        await db.close()


async def get_queue_list() -> List[dict]:
    """Aktif sıra listesini döndürür."""
    period_id = await get_active_period_id()
    if not period_id:
        return []

    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT q.id as queue_id, q.queue_number, e.full_name as employee_name,
                      e.amount, e.page_no, e.line_no, e.tc_last4,
                      q.status, q.created_at
               FROM queue q
               JOIN employees e ON q.employee_id = e.id
               WHERE q.status IN ('WAITING', 'CALLED') AND e.period_id = ?
               ORDER BY q.id ASC""",
            (period_id,)
        )

        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()



async def get_no_queue_list(search: str = "") -> List[dict]:
    """Sıra almamış çalışanları döndürür."""
    period_id = await get_active_period_id()
    if not period_id:
        return []

    db = await get_db()
    try:
        query = """
            SELECT e.id as employee_id, e.full_name, e.tc_last4,
                   e.amount, e.page_no, e.line_no, e.status
            FROM employees e
            WHERE e.period_id = ? AND e.status = 'PENDING'
        """
        params = [period_id]

        if search:
            query += " AND (e.full_name LIKE ? OR e.tc_last4 LIKE ?)"
            params.extend([f"%{search}%", f"%{search}%"])

        query += " ORDER BY e.full_name ASC"

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def search_employees(query: str) -> dict:
    """Tüm çalışanları arar (sırada olanlar + olmayanlar)."""
    period_id = await get_active_period_id()
    if not period_id:
        return {"in_queue": [], "no_queue": []}

    db = await get_db()
    try:
        search_term = f"%{query}%"

        # Sırada olanlar
        cursor = await db.execute(
            """SELECT q.id as queue_id, q.queue_number, e.full_name as employee_name,
                      q.status, q.created_at
               FROM queue q
               JOIN employees e ON q.employee_id = e.id
               WHERE q.status IN ('WAITING', 'CALLED')
                 AND (e.full_name LIKE ? OR e.tc_last4 LIKE ?)
               ORDER BY q.id ASC""",
            (search_term, search_term)
        )
        in_queue = [dict(r) for r in await cursor.fetchall()]

        # Sıra almayanlar
        cursor = await db.execute(
            """SELECT e.id as employee_id, e.full_name, e.tc_last4,
                      e.amount, e.page_no, e.line_no, e.status
               FROM employees e
               WHERE e.period_id = ? AND e.status = 'PENDING'
                 AND (e.full_name LIKE ? OR e.tc_last4 LIKE ?)
               ORDER BY e.full_name ASC""",
            (period_id, search_term, search_term)
        )
        no_queue = [dict(r) for r in await cursor.fetchall()]

        return {"in_queue": in_queue, "no_queue": no_queue}
    finally:
        await db.close()


async def get_stats() -> dict:
    """Dönem istatistiklerini döndürür."""
    period_id = await get_active_period_id()
    if not period_id:
        return {"total_employees": 0, "in_queue": 0, "paid": 0, "pending": 0, "skipped": 0}

    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT COUNT(*) as cnt FROM employees WHERE period_id = ?", (period_id,)
        )
        total = (await cursor.fetchone())["cnt"]

        cursor = await db.execute(
            "SELECT COUNT(*) as cnt FROM employees WHERE period_id = ? AND status = 'IN_QUEUE'", (period_id,)
        )
        in_queue = (await cursor.fetchone())["cnt"]

        cursor = await db.execute(
            "SELECT COUNT(*) as cnt FROM employees WHERE period_id = ? AND status = 'PAID'", (period_id,)
        )
        paid = (await cursor.fetchone())["cnt"]

        cursor = await db.execute(
            "SELECT COUNT(*) as cnt FROM employees WHERE period_id = ? AND status = 'PENDING'", (period_id,)
        )
        pending = (await cursor.fetchone())["cnt"]

        cursor = await db.execute(
            "SELECT COUNT(*) as cnt FROM employees WHERE period_id = ? AND status = 'SKIPPED'", (period_id,)
        )
        skipped = (await cursor.fetchone())["cnt"]

        return {
            "total_employees": total,
            "in_queue": in_queue,
            "paid": paid,
            "pending": pending,
            "skipped": skipped
        }
    finally:
        await db.close()


async def get_tv_data() -> dict:
    """TV ekranı için veri döndürür."""
    period_id = await get_active_period_id()
    if not period_id:
        return {
            "period_closed": True,
            "current": None,
            "recent": []
        }

    db = await get_db()
    try:
        # Şu an çağrılan
        cursor = await db.execute(
            """SELECT q.id as queue_id, q.queue_number, e.full_name as employee_name,
                      e.amount, e.page_no, e.line_no, e.tc_last4
               FROM queue q
               JOIN employees e ON q.employee_id = e.id
               WHERE q.status = 'CALLED' AND e.period_id = ?
               ORDER BY q.called_at DESC LIMIT 1""",
            (period_id,)
        )
        current = await cursor.fetchone()

        # Son tamamlanan 3 kişi
        cursor = await db.execute(
            """SELECT q.queue_number, e.full_name as employee_name
               FROM queue q
               JOIN employees e ON q.employee_id = e.id
               WHERE q.status IN ('COMPLETED', 'CALLED') AND e.period_id = ?
               ORDER BY q.called_at DESC LIMIT 4""",
            (period_id,)
        )

        recent_rows = await cursor.fetchall()
        # İlk eleman current olabilir, geri kalanları al
        recent = []
        for r in recent_rows:
            if current and r["queue_number"] == current["queue_number"]:
                continue
            recent.append({"queue_number": r["queue_number"], "employee_name": r["employee_name"]})
            if len(recent) >= 3:
                break

        return {
            "current": dict(current) if current else None,
            "recent": recent
        }
    finally:
        await db.close()


async def get_all_waiting_ticket_ids() -> List[int]:
    """Tüm bekleyen sıra ID'lerini döndürür (bildirim için)."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT id FROM queue WHERE status = 'WAITING' ORDER BY id ASC"
        )
        rows = await cursor.fetchall()
        return [r["id"] for r in rows]
    finally:
        await db.close()


async def cancel_queue(queue_id: int) -> bool:
    """Sıradan çıkan / sırasını iptal eden çalışanın durumunu sıfırlar/iptal eder."""
    db = await get_db()
    try:
        await db.execute("BEGIN IMMEDIATE")

        cursor = await db.execute(
            "SELECT employee_id, status FROM queue WHERE id = ?",
            (queue_id,)
        )
        row = await cursor.fetchone()
        if not row:
            await db.rollback()
            return False

        employee_id = row["employee_id"]

        # Zaten tamamlanmışsa iptal etme
        if row["status"] == "COMPLETED":
            await db.rollback()
            return False

        # Queue kaydını CANCELLED yap
        await db.execute(
            "UPDATE queue SET status = 'CANCELLED', completed_at = CURRENT_TIMESTAMP WHERE id = ?",
            (queue_id,)
        )

        # Çalışanın durumunu tekrar PENDING yap
        await db.execute(
            "UPDATE employees SET status = 'PENDING' WHERE id = ?",
            (employee_id,)
        )

        await db.commit()
        return True
    except Exception as e:
        await db.rollback()
        raise e
    finally:
        await db.close()
