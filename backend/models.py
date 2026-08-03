"""
Pydantic modelleri — API istek ve yanıt şemaları.
"""

from pydantic import BaseModel, Field
from typing import Optional, List


# ── Çalışan (Sıra Alma) ──

class TakeNumberRequest(BaseModel):
    """Çalışanın sıra almak için gönderdiği istek."""
    full_name: str = Field(..., min_length=2, description="Ad Soyad")
    tc_last4: str = Field(..., min_length=4, max_length=4, description="TC Son 4 Hane")


class TakeNumberResponse(BaseModel):
    """Sıra alma yanıtı."""
    ticket_id: int
    queue_number: str
    position: int
    ahead_count: int
    current_serving: Optional[str] = None
    estimated_wait: int  # saniye cinsinden


class QueueStatusResponse(BaseModel):
    """Sıra durumu sorgulama yanıtı."""
    ticket_id: int
    queue_number: str
    status: str  # WAITING, CALLED, COMPLETED, SKIPPED
    ahead_count: int
    current_serving: Optional[str] = None
    estimated_wait: int
    employee_name: Optional[str] = None


# ── Admin ──

class CurrentCallResponse(BaseModel):
    """Şu an çağrılan kişi bilgileri."""
    queue_id: int
    queue_number: str
    employee_name: str
    amount: float
    page_no: int
    line_no: int
    tc_last4: str


class QueueListItem(BaseModel):
    """Sıradaki kişi listesi öğesi."""
    queue_id: int
    queue_number: str
    employee_name: str
    status: str
    created_at: str


class EmployeeListItem(BaseModel):
    """Çalışan listesi öğesi (sıra almayan)."""
    employee_id: int
    full_name: str
    tc_last4: str
    amount: float
    page_no: int
    line_no: int
    status: str


class StatsResponse(BaseModel):
    """Dönem istatistikleri."""
    total_employees: int
    in_queue: int
    paid: int
    pending: int
    skipped: int


# ── TV ──

class TVResponse(BaseModel):
    """TV ekranı yanıtı."""
    current: Optional[CurrentCallResponse] = None
    recent: List[dict] = []
