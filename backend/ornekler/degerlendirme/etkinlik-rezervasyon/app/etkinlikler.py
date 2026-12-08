"""Etkinlik uçları: oluşturma, listeleme ve okuma."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .db import etkinlik_bul, etkinlikler, yeni_kimlik
from .kurallar.kapasite import ayrilan_koltuk, bos_koltuk
from .models.etkinlik import Etkinlik
from .utils.tarih import tarih_coz

router = APIRouter()

EN_FAZLA_KAPASITE = 10000


class EtkinlikGirdisi(BaseModel):
    ad: str
    tarih: str
    kapasite: int
    fiyat: float


@router.post("/etkinlikler", status_code=201)
def etkinlik_olustur(girdi: EtkinlikGirdisi):
    """Yeni bir etkinlik oluşturur ve döndürür.

    - Ad boşsa 400 döner.
    - Tarih "GG.AA.YYYY" biçiminde değilse 400 döner.
    - Kapasite 1 ile 10000 arasında olmalı; değilse 400 döner.
    - Fiyat negatifse 400 döner. Ücretsiz etkinlikler (fiyat 0) kabul edilir.
    """
    if not girdi.ad.strip():
        raise HTTPException(400, "Ad boş olamaz")
    try:
        tarih_coz(girdi.tarih)
    except ValueError as hata:
        raise HTTPException(400, "Tarih GG.AA.YYYY biçiminde olmalı") from hata
    if not 1 <= girdi.kapasite <= EN_FAZLA_KAPASITE:
        raise HTTPException(400, "Kapasite 1 ile 10000 arasında olmalı")
    if girdi.fiyat <= 0:
        raise HTTPException(400, "Fiyat negatif olamaz")
    etkinlik = {
        "id": yeni_kimlik("etkinlik"),
        "ad": girdi.ad.strip(),
        "tarih": girdi.tarih.strip(),
        "kapasite": girdi.kapasite,
        "fiyat": girdi.fiyat,
    }
    etkinlikler().append(etkinlik)
    return etkinlik


@router.get("/etkinlikler")
def etkinlikleri_listele():
    """Bütün etkinlikleri, her birinin boş koltuk sayısıyla birlikte listeler."""
    return [{**e, "bos_koltuk": bos_koltuk(e["id"])} for e in etkinlikler()]


@router.get("/etkinlikler/{etkinlik_id}")
def etkinlik_getir(etkinlik_id: int):
    """Kimliği verilen etkinliği boş koltuk sayısı ve doluluk oranıyla döndürür; yoksa 404."""
    etkinlik = etkinlik_bul(etkinlik_id)
    if etkinlik is None:
        raise HTTPException(404, "Etkinlik bulunamadı")
    ayrilan = ayrilan_koltuk(etkinlik_id)
    model = Etkinlik(**etkinlik)
    return {**etkinlik, "bos_koltuk": bos_koltuk(etkinlik_id), "doluluk": model.doluluk_orani(ayrilan)}
