"""etkinlik-rezervasyon uygulaması."""
from fastapi import FastAPI

from .etkinlikler import router as etkinlik_router
from .rezervasyonlar import router as rezervasyon_router

app = FastAPI(title="etkinlik-rezervasyon")
app.include_router(etkinlik_router)
app.include_router(rezervasyon_router)
