"""CodeGuard backend giriş noktası.

Çalıştırma (backend klasöründe):  uvicorn app.main:app --reload --reload-dir app --port 8000
(--reload-dir app: yüklenen kodlar backend/yuklemeler altında; izlenirse her yüklemede sunucu yeniden başlar)
"""
import faulthandler
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import text

from app import ayarlar
from app.auth.eposta import router as eposta_router
from app.auth.github import router as github_router
from app.auth.github_app import router as github_app_router
from app.auth.google import router as google_router
from app.auth.oturum import router as oturum_router
from app.auth.sifre_sifirlama import router as sifre_sifirlama_router
from app.calistirma import kayit
from app.calistirma.canli import router as canli_router
from app.calistirma.router import router as calistirma_router
from app.db import motor
from app.github.router import router as github_repo_router

log = logging.getLogger("uvicorn.error")


class BeklenmeyenHata:
    """Yakalanmayan hatayı JSON 500'e çevirir (CORS katmanının içinde çalışan ASGI ara katmanı).
    Starlette'in kendi 500 yanıtı CORS'un dışında üretilir; tarayıcı onu okuyamaz ve site gerçek neden yerine
    "Sunucuya ulaşılamadı" der. Böylece site mesajı gösterir; ayrıntı (traceback) uvicorn penceresine yazılır."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        yanit_basladi = False

        async def gonder(mesaj):
            nonlocal yanit_basladi
            if mesaj["type"] == "http.response.start":
                yanit_basladi = True
            await send(mesaj)

        try:
            await self.app(scope, receive, gonder)
        except Exception as hata:
            log.exception("Beklenmeyen hata: %s %s", scope.get("method"), scope.get("path"))
            if yanit_basladi:
                raise
            yanit = JSONResponse(
                {"detail": f"Sunucuda beklenmeyen bir hata oluştu ({type(hata).__name__}). Ayrıntı uvicorn penceresinde."},
                status_code=500,
            )
            await yanit(scope, receive, send)


@asynccontextmanager
async def yasam_dongusu(_app: FastAPI):
    # Açılış 20 sn'yi aşarsa (uvicorn "Waiting for application startup."ta kalırsa) bütün iş parçacıklarının
    # yığını uvicorn penceresine yazılır; takıldığı satır görünür. Normal açılış ~1 sn, o zaman hiçbir şey yazılmaz.
    faulthandler.dump_traceback_later(20, exit=False)
    try:
        # Sunucu (ya da --reload) yeniden başlayınca yarıda kalan testler "hata" olarak kapatılır
        try:
            kayit.yarim_kalanlari_kapat()
        except Exception:  # noqa: BLE001 — veritabanı kapalıysa API yine açılır, /saglik bunu gösterir
            pass
    finally:
        faulthandler.cancel_dump_traceback_later()
    yield


app = FastAPI(title="CodeGuard API", lifespan=yasam_dongusu)

# Sıra önemli: sonra eklenen dışta kalır. BeklenmeyenHata CORS'un içinde olsun ki 500 yanıtı da CORS başlığı alsın.
app.add_middleware(BeklenmeyenHata)
# Yalnızca kendi frontend'imiz API'yi tarayıcıdan çağırabilir
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ayarlar.FRONTEND_URL, *ayarlar.EK_SITE_ADRESLERI],
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(eposta_router)
app.include_router(github_router)
app.include_router(github_app_router)
app.include_router(github_repo_router)
app.include_router(google_router)
app.include_router(oturum_router)
app.include_router(sifre_sifirlama_router)
app.include_router(calistirma_router)
app.include_router(canli_router)


@app.get("/", include_in_schema=False)
def ana_sayfa():
    """Backend'in kendi sayfası yok; adresi açan kişi API belgesine yönlendirilir."""
    return RedirectResponse("/docs")


@app.get("/saglik", tags=["sağlık"])
def saglik():
    """Kurulum kontrolü: API ayakta mı, veritabanına bağlanabiliyor mu?"""
    try:
        with motor.connect() as baglanti:
            baglanti.execute(text("select 1"))
        return {"api": "çalışıyor", "veritabani": "bağlı"}
    except Exception:  # noqa: BLE001 — ayrıntı kullanıcıya gösterilmez
        return {"api": "çalışıyor", "veritabani": "bağlanamadı (docker compose up -d çalıştı mı?)"}
