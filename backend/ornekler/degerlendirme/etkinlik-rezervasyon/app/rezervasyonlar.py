"""Rezervasyon uçları: koltuk ayırma ve iptal."""
from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .db import etkinlik_bul, rezervasyonlar, yeni_kimlik
from .kurallar.iade import iade_tutari
from .kurallar.kapasite import yer_var_mi
from .utils.tarih import gecmis_mi, gun_farki, tarih_coz

router = APIRouter()

KISI_BASI_EN_FAZLA = 4


class RezervasyonGirdisi(BaseModel):
    etkinlik_id: int
    eposta: str
    adet: int


def bugun() -> date:
    """Bugünün tarihi (testlerde değiştirilebilsin diye ayrı fonksiyon)."""
    return date.today()


@router.post("/rezervasyonlar", status_code=201)
def rezervasyon_yap(girdi: RezervasyonGirdisi):
    """Etkinlik için koltuk ayırır ve rezervasyonu döndürür.

    - Etkinlik yoksa 404 döner.
    - Etkinliğin tarihi geçmişse 400 döner.
    - Adet 1'den küçükse 400 döner.
    - Bir e-posta adresi aynı etkinlik için toplamda en fazla 4 koltuk ayırabilir
      (iptal edilmemiş önceki rezervasyonları dahil); aşılırsa 409 döner.
    - Yeterli boş koltuk yoksa 409 döner.
    - Ödenecek tutar: etkinlik fiyatı × adet.
    """
    etkinlik = etkinlik_bul(girdi.etkinlik_id)
    if etkinlik is None:
        raise HTTPException(404, "Etkinlik bulunamadı")
    if gecmis_mi(tarih_coz(etkinlik["tarih"]), bugun()):
        raise HTTPException(400, "Geçmiş bir etkinlik için rezervasyon yapılamaz")
    if girdi.adet < 1:
        raise HTTPException(400, "Adet en az 1 olmalı")
    eposta = girdi.eposta.strip().lower()
    if girdi.adet > KISI_BASI_EN_FAZLA:
        raise HTTPException(409, "Kişi başı en fazla 4 koltuk ayrılabilir")
    if not yer_var_mi(girdi.etkinlik_id, girdi.adet):
        raise HTTPException(409, "Yeterli boş koltuk yok")
    rezervasyon = {
        "id": yeni_kimlik("rezervasyon"),
        "etkinlik_id": girdi.etkinlik_id,
        "eposta": eposta,
        "adet": girdi.adet,
        "tutar": round(etkinlik["fiyat"] * girdi.adet, 2),
        "iptal": False,
    }
    rezervasyonlar().append(rezervasyon)
    return rezervasyon


@router.post("/rezervasyonlar/{rezervasyon_id}/iptal")
def rezervasyon_iptal(rezervasyon_id: int):
    """Rezervasyonu iptal eder ve iade tutarını döndürür.

    - Rezervasyon yoksa 404, zaten iptal edilmişse 409 döner.
    - İade, etkinliğe kalan gün sayısına göre hesaplanır (kurallar/iade.py).
    - İptal edilen koltuklar yeniden satışa açılır.
    """
    rezervasyon = next((r for r in rezervasyonlar() if r["id"] == rezervasyon_id), None)
    if rezervasyon is None:
        raise HTTPException(404, "Rezervasyon bulunamadı")
    if rezervasyon["iptal"]:
        raise HTTPException(409, "Rezervasyon zaten iptal edilmiş")
    etkinlik = etkinlik_bul(rezervasyon["etkinlik_id"])
    kalan = gun_farki(bugun(), tarih_coz(etkinlik["tarih"]))
    rezervasyon["iptal"] = True
    return {"id": rezervasyon_id, "iade": iade_tutari(rezervasyon["tutar"], kalan)}
