"""
FastAPI ana uygulama dosyası.
Tüm router'ları bağlar, CORS yapılandırır ve statik dosyaları sunar.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import os

from backend.database import init_db
from backend.routes import queue_routes, admin_routes, tv_routes, settings_routes


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Uygulama başlangıcında veritabanını initialize eder."""
    await init_db()
    print("✅ Veritabanı hazır.")
    yield
    print("👋 Uygulama kapatılıyor.")


app = FastAPI(
    title="Maaş Sıra Yönetim Sistemi",
    description="Fabrika maaş dağıtım ve QR kodlu sıra yönetim sistemi",
    version="1.0.0",
    lifespan=lifespan
)

# CORS — yerel ağ erişimi için
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Router'ları
app.include_router(queue_routes.router)
app.include_router(admin_routes.router)
app.include_router(tv_routes.router)
app.include_router(settings_routes.router)

# Statik dosya sunumu
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")

# Statik dosyalar (CSS, JS, assets)
app.mount("/css", StaticFiles(directory=os.path.join(FRONTEND_DIR, "css")), name="css")
app.mount("/js", StaticFiles(directory=os.path.join(FRONTEND_DIR, "js")), name="js")
app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIR, "assets")), name="assets")


# HTML Sayfa Route'ları
@app.get("/")
async def serve_index():
    """Çalışan ekranı."""
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


@app.get("/admin")
async def serve_admin():
    """Admin/Vezne ekranı."""
    return FileResponse(os.path.join(FRONTEND_DIR, "admin.html"))


@app.get("/admin/settings")
@app.get("/settings")
async def serve_settings():
    """Admin Ayarlar & Analiz ekranı."""
    return FileResponse(os.path.join(FRONTEND_DIR, "settings.html"))


@app.get("/tv")
async def serve_tv():
    """TV/Bekleme salonu ekranı."""
    return FileResponse(os.path.join(FRONTEND_DIR, "tv.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
