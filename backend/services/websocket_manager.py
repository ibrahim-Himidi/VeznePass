"""
WebSocket bağlantı yöneticisi.
Çalışan ve TV ekranlarına gerçek zamanlı bildirim gönderir.
"""

from fastapi import WebSocket
from typing import Dict, List
import json
import asyncio


class ConnectionManager:
    """WebSocket bağlantılarını yönetir."""

    def __init__(self):
        # Çalışan bağlantıları: ticket_id -> WebSocket
        self.employee_connections: Dict[int, WebSocket] = {}
        # TV bağlantıları: birden fazla TV olabilir
        self.tv_connections: List[WebSocket] = []

    # ── Çalışan Bağlantıları ──

    async def connect_employee(self, ticket_id: int, websocket: WebSocket):
        """Çalışan WebSocket bağlantısını kabul eder."""
        await websocket.accept()
        self.employee_connections[ticket_id] = websocket

    def disconnect_employee(self, ticket_id: int):
        """Çalışan bağlantısını kaldırır."""
        self.employee_connections.pop(ticket_id, None)

    async def notify_employee(self, ticket_id: int, data: dict):
        """Belirli bir çalışana bildirim gönderir."""
        ws = self.employee_connections.get(ticket_id)
        if ws:
            try:
                await ws.send_json(data)
            except Exception:
                self.disconnect_employee(ticket_id)

    # ── TV Bağlantıları ──

    async def connect_tv(self, websocket: WebSocket):
        """TV WebSocket bağlantısını kabul eder."""
        await websocket.accept()
        self.tv_connections.append(websocket)

    def disconnect_tv(self, websocket: WebSocket):
        """TV bağlantısını kaldırır."""
        if websocket in self.tv_connections:
            self.tv_connections.remove(websocket)

    async def broadcast_tv(self, data: dict):
        """Tüm TV'lere bildirim gönderir."""
        disconnected = []
        for ws in self.tv_connections:
            try:
                await ws.send_json(data)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            self.disconnect_tv(ws)

    # ── Toplu Bildirim ──

    async def notify_queue_update(self, affected_ticket_ids: List[int], tv_data: dict, employee_data_fn=None):
        """
        Sıra güncellemesini ilgili çalışanlara ve TV'ye bildirir.
        employee_data_fn: Her ticket_id için özel veri üreten async fonksiyon.
        """
        # TV'ye bildirim
        await self.broadcast_tv(tv_data)

        # İlgili çalışanlara bildirim
        for ticket_id in affected_ticket_ids:
            if ticket_id in self.employee_connections:
                if employee_data_fn:
                    data = await employee_data_fn(ticket_id)
                else:
                    data = tv_data
                await self.notify_employee(ticket_id, data)


# Global instance
manager = ConnectionManager()
