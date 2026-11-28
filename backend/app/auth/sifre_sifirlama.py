"""Şifre sıfırlama (bkz. docs/sifre-sifirlama.md).

- POST /auth/sifre-sifirla          { eposta }         → her durumda 200 { ok: true }
- POST /auth/sifre-sifirla/kontrol  { anahtar }        → 200 { eposta: "h***@gmail.com" } · 400 geçersiz
- POST /auth/sifre-yenile           { anahtar, sifre } → 200 { ...kullanıcı, token } · 400 geçersiz

Güvenlik:
- Yanıt, e-postanın kayıtlı olup olmadığını sezdirmez. E-posta yanıttan sonra arka planda gönderilir.
- Bağlantıdaki anahtar 32 baytlık rastgele bir değerdir. Veritabanında yalnızca SHA-256 özeti durur;
  veritabanı sızsa bile bağlantı üretilemez.
- Bağlantı SIFRE_SIFIRLAMA_DAKIKA (varsayılan 30) dakika geçerli ve tek kullanımlıktır. Yeni istek eskileri iptal eder.
- Anahtar bağlantıda `#` sonrasında durur: tarayıcı bu kısmı sunucuya ve başka sitelere (Referer) göndermez.
- Şifre değişince `sifre_degisme` güncellenir; daha önce verilmiş bütün oturum token'ları geçersiz olur (oturum.py).
- Kötüye kullanım sınırı (sunucu belleğinde): aynı e-postaya 15 dakikada en fazla 3 e-posta (fazlası sessizce
  atlanır); aynı IP'den 15 dakikada en fazla 10 istek (fazlası 429).
"""
import hashlib
import html as html_kacis
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select

from app import ayarlar, posta
from app.auth.kullanicilar import disari_ver, eposta_ile_bul, id_ile_bul
from app.auth.sifre import sifre_ozetle
from app.auth.token import token_uret
from app.db import oturum_ac
from app.modeller import Kullanici, SifreSifirlama

router = APIRouter(prefix="/auth", tags=["e-posta"])

GECERSIZ = "Bağlantı geçersiz ya da süresi dolmuş. Yeniden şifre sıfırlama iste."
PENCERE_SN = 15 * 60
EPOSTA_SINIRI = 3
IP_SINIRI = 10


# ── İstek sınırı (tek süreç, bellekte; canlıda tek sunucu için yeterli) ──
_istekler: dict[str, list[float]] = {}
_kilit = threading.Lock()


def _sinir_asildi(anahtar: str, sinir: int) -> bool:
    simdi = time.monotonic()
    with _kilit:
        liste = [t for t in _istekler.get(anahtar, []) if simdi - t < PENCERE_SN]
        asildi = len(liste) >= sinir
        if not asildi:
            liste.append(simdi)
        _istekler[anahtar] = liste
        if len(_istekler) > 10000:  # bellek şişmesin
            for k in [k for k, v in _istekler.items() if not v or simdi - v[-1] >= PENCERE_SN]:
                del _istekler[k]
        return asildi


def _ozet(anahtar: str) -> str:
    return hashlib.sha256(anahtar.encode()).hexdigest()


def _maskele(eposta: str) -> str:
    """humeyra@gmail.com → h***@gmail.com"""
    ad, _, alan = eposta.partition("@")
    return f"{ad[:1]}***@{alan}"


def _simdi() -> datetime:
    return datetime.now(timezone.utc)


# ── Uçlar ──


class SifirlamaIstegi(BaseModel):
    eposta: EmailStr


class KontrolIstegi(BaseModel):
    anahtar: str = Field(min_length=10, max_length=200)


class YenilemeIstegi(BaseModel):
    anahtar: str = Field(min_length=10, max_length=200)
    sifre: str = Field(min_length=8, max_length=128)


@router.post("/sifre-sifirla")
def sifre_sifirla(istek: SifirlamaIstegi, request: Request, arka_plan: BackgroundTasks):
    ip = request.client.host if request.client else "?"
    if _sinir_asildi("ip:" + ip, IP_SINIRI):
        raise HTTPException(429, "Çok fazla istek gönderildi. Birkaç dakika sonra tekrar dene.")
    eposta = istek.eposta.strip().lower()
    # E-posta başına sınır sessizdir: yanıt yine aynı (kayıtlı olup olmadığı ya da sınır sezdirilmez)
    if not _sinir_asildi("eposta:" + eposta, EPOSTA_SINIRI):
        kullanici = eposta_ile_bul(eposta)
        if kullanici:
            anahtar = _baglanti_olustur(kullanici["id"])
            arka_plan.add_task(_eposta_gonder, kullanici["eposta"], kullanici.get("ad") or "", anahtar)
    return {"ok": True}


@router.post("/sifre-sifirla/kontrol")
def kontrol(istek: KontrolIstegi):
    """Yeni şifre ekranı açılınca: bağlantı hâlâ geçerli mi, hangi hesap için?"""
    with oturum_ac() as db:
        kayit = _gecerli_kayit(db, istek.anahtar)
        if not kayit:
            raise HTTPException(400, GECERSIZ)
        k = db.get(Kullanici, kayit.kullanici_id)
        return {"eposta": _maskele(k.eposta)}


@router.post("/sifre-yenile")
def sifre_yenile(istek: YenilemeIstegi):
    yeni_ozet = sifre_ozetle(istek.sifre)
    with oturum_ac() as db:
        kayit = _gecerli_kayit(db, istek.anahtar, kilitle=True)
        if not kayit:
            raise HTTPException(400, GECERSIZ)
        simdi = _simdi()
        kullanici = db.get(Kullanici, kayit.kullanici_id)
        kullanici.sifre_hash = yeni_ozet
        kullanici.sifre_degisme = simdi
        kayit.kullanildi = simdi
        # Bu kullanıcının diğer (kullanılmamış) bağlantıları da iptal
        db.execute(
            delete(SifreSifirlama).where(SifreSifirlama.kullanici_id == kullanici.id, SifreSifirlama.id != kayit.id)
        )
        db.commit()
        kullanici_id = kullanici.id
    # Yeni şifreyle oturum açılmış sayılır (eski oturumlar geçersiz oldu)
    return {**disari_ver(id_ile_bul(kullanici_id)), "token": token_uret(kullanici_id)}


# ── Yardımcılar ──


def _baglanti_olustur(kullanici_id: str) -> str:
    anahtar = secrets.token_urlsafe(32)
    with oturum_ac() as db:
        # Önceki kullanılmamış bağlantılar iptal: yalnızca en son gönderilen çalışır
        db.execute(
            delete(SifreSifirlama).where(SifreSifirlama.kullanici_id == kullanici_id, SifreSifirlama.kullanildi.is_(None))
        )
        db.add(
            SifreSifirlama(
                kullanici_id=kullanici_id,
                anahtar_ozet=_ozet(anahtar),
                bitis=_simdi() + timedelta(minutes=ayarlar.SIFRE_SIFIRLAMA_DAKIKA),
            )
        )
        db.commit()
    return anahtar


def _gecerli_kayit(db, anahtar: str, kilitle: bool = False) -> SifreSifirlama | None:
    sorgu = select(SifreSifirlama).where(SifreSifirlama.anahtar_ozet == _ozet(anahtar))
    if kilitle:  # aynı bağlantıyla aynı anda iki istek gelirse yalnızca biri kullanabilsin
        sorgu = sorgu.with_for_update()
    kayit = db.scalar(sorgu)
    if not kayit or kayit.kullanildi or kayit.bitis <= _simdi():
        return None
    return kayit


def _eposta_gonder(eposta: str, ad: str, anahtar: str) -> None:
    baglanti = f"{ayarlar.FRONTEND_URL}/#sifre-sifirla={anahtar}"
    dakika = ayarlar.SIFRE_SIFIRLAMA_DAKIKA
    selam = f"Merhaba {ad}," if ad else "Merhaba,"
    metin = (
        f"{selam}\n\n"
        "CodeGuard hesabın için şifre sıfırlama isteği aldık. Yeni şifreni belirlemek için bağlantıyı aç:\n\n"
        f"{baglanti}\n\n"
        f"Bağlantı {dakika} dakika geçerli ve yalnızca bir kez kullanılabilir.\n"
        "Bu isteği sen yapmadıysan bu e-postayı yok sayabilirsin; şifren değişmez.\n\n"
        "CodeGuard"
    )
    # Ad kullanıcının yazdığı metindir; HTML'e kaçışlanarak girer
    html = f"""<!doctype html><html lang="tr"><body style="font-family:system-ui,Arial,sans-serif;color:#0F172A;line-height:1.5">
<p>{html_kacis.escape(selam)}</p>
<p>CodeGuard hesabın için şifre sıfırlama isteği aldık. Yeni şifreni belirlemek için düğmeye bas:</p>
<p><a href="{baglanti}" style="display:inline-block;background:#4F46E5;color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none">Yeni şifre belirle</a></p>
<p style="font-size:13px;color:#475569">Düğme çalışmazsa bu adresi tarayıcına yapıştır:<br>{baglanti}</p>
<p style="font-size:13px;color:#475569">Bağlantı {dakika} dakika geçerli ve yalnızca bir kez kullanılabilir.
Bu isteği sen yapmadıysan bu e-postayı yok sayabilirsin; şifren değişmez.</p>
<p>CodeGuard</p></body></html>"""
    posta.gonder(eposta, "CodeGuard: şifre sıfırlama", metin, html)
