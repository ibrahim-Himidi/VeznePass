"""
Excel dosyası okuma servisi.
openpyxl ile .xlsx dosyalarını parse eder ve employees tablosuna yükler.
"""

from openpyxl import load_workbook
from backend.database import get_db
from io import BytesIO
from typing import Tuple


async def parse_and_import_excel(file_content: bytes, period_name: str, rows_per_page: int = 25) -> Tuple[int, str]:
    """
    Excel dosyasını parse edip veritabanına yükler.
    
    Desteklenen Sütun Yapıları (Başlık satırı dahil):
    Esnek Yapı 1: ID | TC / TC Son 4 | Ad Soyad | Maaş Tutarı
    Esnek Yapı 2: Ad Soyad | TC Son 4 | Maaş Tutarı | [Sayfa No] | [Satır No]
    
    Sayfa ve Satır No Excel'de bulunmazsa, `rows_per_page` değerine göre otomatik hesaplanır.
    """
    try:
        wb = load_workbook(filename=BytesIO(file_content), read_only=True)
        ws = wb.active

        if not ws:
            return 0, "Excel dosyasında aktif sayfa bulunamadı."

        db = await get_db()
        try:
            # Önceki aktif dönemleri kapat
            await db.execute("UPDATE payroll_periods SET is_active = 0 WHERE is_active = 1")

            # Yeni dönem oluştur
            cursor = await db.execute(
                "INSERT INTO payroll_periods (period_name, is_active) VALUES (?, 1)",
                (period_name,)
            )
            period_id = cursor.lastrowid

            count = 0
            errors = []
            valid_row_index = 0  # Başarılı yüklenen çalışan sırası (otomatik sayfa/satır için)

            for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                # Boş satır kontrolü
                if not row or all(v is None for v in row):
                    continue

                try:
                    # Hücreleri temizle
                    row_vals = [str(v).strip() if v is not None else "" for v in row]
                    
                    full_name = ""
                    tc_last4 = ""
                    amount = 0.0
                    page_no = None
                    line_no = None

                    # Sütun yapısını algıla:
                    # Senaryo A: [ID, TC, İsim, Tutar] -> 4+ sütun ve 1. sütun sayısal ID ise
                    if len(row_vals) >= 4 and row_vals[0].isdigit() and not row_vals[2].replace('.', '').replace(',', '').isdigit():
                        tc_val = row_vals[1]
                        tc_last4 = tc_val[-4:] if len(tc_val) >= 4 else tc_val
                        full_name = row_vals[2]
                        amount_str = row_vals[3].replace('₺', '').replace('.', '').replace(',', '.')
                        amount = float(amount_str)
                    else:
                        # Senaryo B: [İsim, TC, Tutar, (Sayfa), (Satır)]
                        full_name = row_vals[0]
                        tc_val = row_vals[1]
                        tc_last4 = tc_val[-4:] if len(tc_val) >= 4 else tc_val
                        amount_str = row_vals[2].replace('₺', '').replace('.', '').replace(',', '.')
                        amount = float(amount_str)

                        if len(row_vals) >= 5 and row_vals[3].isdigit() and row_vals[4].isdigit():
                            page_no = int(row_vals[3])
                            line_no = int(row_vals[4])

                    if not full_name:
                        continue

                    # Eğer Excel'de Sayfa ve Satır yoksa OTOMATİK HESAPLA:
                    if page_no is None or line_no is None:
                        page_no = (valid_row_index // rows_per_page) + 1
                        line_no = (valid_row_index % rows_per_page) + 1

                    await db.execute(
                        """INSERT OR IGNORE INTO employees
                           (period_id, full_name, tc_last4, amount, page_no, line_no)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (period_id, full_name, tc_last4, amount, page_no, line_no)
                    )
                    count += 1
                    valid_row_index += 1

                except (IndexError, TypeError, ValueError) as e:
                    errors.append(f"Satır {row_idx}: {str(e)}")
                    continue

            await db.commit()


            error_msg = ""
            if errors:
                error_msg = f"{len(errors)} satırda hata: " + "; ".join(errors[:5])
                if len(errors) > 5:
                    error_msg += f" ... ve {len(errors) - 5} hata daha"

            return count, error_msg

        finally:
            await db.close()

    except Exception as e:
        return 0, f"Excel dosyası okunamadı: {str(e)}"


async def generate_test_data() -> Tuple[int, str]:
    """
    Test amaçlı örnek çalışan verileri oluşturur.
    Excel dosyası olmadan sistemi test etmek için kullanılır.
    """
    db = await get_db()
    try:
        # Önceki aktif dönemleri kapat
        await db.execute("UPDATE payroll_periods SET is_active = 0 WHERE is_active = 1")

        # Test dönemi oluştur
        cursor = await db.execute(
            "INSERT INTO payroll_periods (period_name, is_active) VALUES ('Test Dönemi - Ağustos 2026', 1)"
        )
        period_id = cursor.lastrowid

        # Örnek çalışanlar
        test_employees = [
            ("Ahmet Yılmaz", "1234", 15000.00, 1, 1),
            ("Mehmet Kaya", "5678", 18500.50, 1, 2),
            ("Fatma Demir", "9012", 12000.00, 1, 3),
            ("Ali Çelik", "3456", 22000.75, 1, 4),
            ("Ayşe Şahin", "7890", 16500.00, 1, 5),
            ("Hasan Yıldız", "2345", 14000.00, 1, 6),
            ("Zeynep Arslan", "6789", 19000.25, 1, 7),
            ("Mustafa Doğan", "0123", 21000.00, 2, 1),
            ("Emine Aydın", "4567", 13500.00, 2, 2),
            ("İbrahim Öztürk", "8901", 17500.00, 2, 3),
            ("Hatice Kılıç", "1357", 15500.00, 2, 4),
            ("Hüseyin Aslan", "2468", 20000.00, 2, 5),
            ("Merve Koç", "3579", 11000.00, 2, 6),
            ("Osman Erdoğan", "4680", 23000.50, 2, 7),
            ("Elif Güneş", "5791", 16000.00, 3, 1),
            ("محمد العلي", "6802", 18000.00, 3, 2),
            ("أحمد حسن", "7913", 14500.00, 3, 3),
            ("عمر خالد", "8024", 19500.00, 3, 4),
            ("فاطمة محمود", "9135", 12500.00, 3, 5),
            ("خديجة يوسف", "0246", 17000.00, 3, 6),
        ]

        for emp in test_employees:
            await db.execute(
                """INSERT OR IGNORE INTO employees
                   (period_id, full_name, tc_last4, amount, page_no, line_no)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (period_id, *emp)
            )

        await db.commit()
        return len(test_employees), ""

    finally:
        await db.close()


async def close_active_period() -> bool:
    """Aktif ödeme dönemini kapatır ve tüm sıralar ile çalışan verilerini temizler."""
    db = await get_db()
    try:
        # Mevcut aktif dönemi al
        cursor = await db.execute("SELECT id FROM payroll_periods WHERE is_active = 1")
        active_periods = await cursor.fetchall()
        
        for p in active_periods:
            pid = p["id"]
            # O dönemin sırasını ve çalışanlarını sil
            await db.execute(
                "DELETE FROM queue WHERE employee_id IN (SELECT id FROM employees WHERE period_id = ?)",
                (pid,)
            )
            await db.execute("DELETE FROM employees WHERE period_id = ?", (pid,))

        # Dönemi deaktif et
        await db.execute("UPDATE payroll_periods SET is_active = 0 WHERE is_active = 1")
        await db.commit()
        return True
    finally:
        await db.close()



async def export_period_excel() -> BytesIO:
    """Mevcut aktif dönemin güncel durumunu Excel olarak dışa aktarır."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    db = await get_db()
    try:
        # Aktif dönem bilgisi
        cursor = await db.execute("SELECT id, period_name FROM payroll_periods WHERE is_active = 1 ORDER BY id DESC LIMIT 1")
        period = await cursor.fetchone()
        if not period:
            return None

        period_id = period["id"]

        # Çalışanlar ve Sıra Durumları
        query = """
            SELECT 
                e.full_name,
                e.tc_last4,
                e.amount,
                e.page_no,
                e.line_no,
                COALESCE(q.status, 'NO_QUEUE') as queue_status,
                q.queue_number,
                q.called_at,
                q.completed_at
            FROM employees e
            LEFT JOIN queue q ON e.id = q.employee_id
            WHERE e.period_id = ?
            ORDER BY e.page_no, e.line_no
        """
        cursor = await db.execute(query, (period_id,))
        rows = await cursor.fetchall()

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Maaş Ödeme Raporu"

        # Stil Tanımları
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1E40AF", end_color="1E40AF", fill_type="solid")
        center_align = Alignment(horizontal="center", vertical="center")
        left_align = Alignment(horizontal="left", vertical="center")
        right_align = Alignment(horizontal="right", vertical="center")

        headers = ["Sıra No", "Ad Soyad", "TC (Son 4)", "Maaş Tutarı", "Sayfa", "Satır", "Ödeme Durumu", "Kuyruk No"]
        ws.append(headers)

        # Header Stilleri
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center_align

        # Verileri Yaz
        status_map = {
            "PAID": "Ödendi",
            "SKIPPED": "Gelmeyip Atlandı",
            "WAITING": "Sırada Bekliyor",
            "CALLED": "Vezneye Çağrıldı",
            "NO_QUEUE": "Sıra Almadı"
        }

        for idx, r in enumerate(rows, 1):
            st = status_map.get(r["queue_status"], r["queue_status"])
            ws.append([
                idx,
                r["full_name"],
                r["tc_last4"],
                r["amount"],
                r["page_no"],
                r["line_no"],
                st,
                r["queue_number"] or "-"
            ])

            row_idx = idx + 1
            ws.cell(row=row_idx, column=1).alignment = center_align
            ws.cell(row=row_idx, column=2).alignment = left_align
            ws.cell(row=row_idx, column=3).alignment = center_align
            ws.cell(row=row_idx, column=4).alignment = right_align
            ws.cell(row=row_idx, column=4).number_format = '#,##0.00"₺"'
            ws.cell(row=row_idx, column=5).alignment = center_align
            ws.cell(row=row_idx, column=6).alignment = center_align
            ws.cell(row=row_idx, column=7).alignment = center_align
            ws.cell(row=row_idx, column=8).alignment = center_align

        # Genişlikleri Otomatik Ayarla
        for col in ws.columns:
            max_len = max(len(str(cell.value or '')) for cell in col)
            col_letter = openpyxl.utils.get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = max(max_len + 3, 12)

        output = BytesIO()
        wb.save(output)
        output.seek(0)
        return output

    finally:
        await db.close()

