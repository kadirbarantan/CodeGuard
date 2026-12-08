from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import rezervasyonlar
from app.main import app

istemci = TestClient(app)


@pytest.fixture(autouse=True)
def sabit_bugun(monkeypatch):
    monkeypatch.setattr(rezervasyonlar, "bugun", lambda: date(2030, 6, 1))


def etkinlik_olustur(tarih="15.06.2030", kapasite=10, fiyat=100.0):
    return istemci.post(
        "/etkinlikler", json={"ad": "Konser", "tarih": tarih, "kapasite": kapasite, "fiyat": fiyat}
    ).json()


def rezervasyon_yap(etkinlik_id=1, eposta="ayse@ornek.com", adet=2):
    return istemci.post(
        "/rezervasyonlar", json={"etkinlik_id": etkinlik_id, "eposta": eposta, "adet": adet}
    )


def test_rezervasyon_yapilir():
    etkinlik_olustur(fiyat=120.5)
    yanit = rezervasyon_yap(eposta="  Ayse@Ornek.com ", adet=2)
    assert yanit.status_code == 201
    assert yanit.json() == {
        "id": 1, "etkinlik_id": 1, "eposta": "ayse@ornek.com", "adet": 2, "tutar": 241.0, "iptal": False,
    }


def test_olmayan_etkinlik_404():
    assert rezervasyon_yap(etkinlik_id=5).status_code == 404


def test_gecmis_etkinlik_reddedilir():
    etkinlik_olustur(tarih="31.05.2030")
    assert rezervasyon_yap().status_code == 400


def test_bugunku_etkinlik_icin_rezervasyon_yapilabilir():
    etkinlik_olustur(tarih="01.06.2030")
    assert rezervasyon_yap().status_code == 201


def test_sifir_adet_reddedilir():
    etkinlik_olustur()
    assert rezervasyon_yap(adet=0).status_code == 400


def test_tek_seferde_dortten_fazla_koltuk_reddedilir():
    etkinlik_olustur()
    assert rezervasyon_yap(adet=5).status_code == 409


def test_kisi_basi_sinir_onceki_rezervasyonlari_sayar():
    # Bilinen hata 5: belgelenen davranış 409, kod önceki rezervasyonları saymıyor (201)
    etkinlik_olustur()
    assert rezervasyon_yap(adet=3).status_code == 201
    assert rezervasyon_yap(eposta="AYSE@ornek.com", adet=2).status_code == 409


def test_farkli_kisiler_ayri_sinira_sahip():
    etkinlik_olustur()
    assert rezervasyon_yap(eposta="ayse@ornek.com", adet=4).status_code == 201
    assert rezervasyon_yap(eposta="ali@ornek.com", adet=4).status_code == 201


def test_yer_yoksa_409():
    etkinlik_olustur(kapasite=3)
    assert rezervasyon_yap(adet=4).status_code == 409


def test_bos_koltuk_azalir():
    etkinlik_olustur(kapasite=10)
    rezervasyon_yap(adet=3)
    yanit = istemci.get("/etkinlikler/1").json()
    assert yanit["bos_koltuk"] == 7
    assert yanit["doluluk"] == 30.0


def test_erken_iptalde_tam_iade():
    etkinlik_olustur(tarih="15.06.2030", fiyat=100.0)
    rezervasyon_yap(adet=2)
    yanit = istemci.post("/rezervasyonlar/1/iptal")
    assert yanit.status_code == 200
    assert yanit.json() == {"id": 1, "iade": 200.0}


def test_son_gun_iptalinde_iade_yok():
    etkinlik_olustur(tarih="02.06.2030", fiyat=100.0)
    rezervasyon_yap(adet=1)
    assert istemci.post("/rezervasyonlar/1/iptal").json()["iade"] == 0.0


def test_iki_kez_iptal_409():
    etkinlik_olustur()
    rezervasyon_yap()
    istemci.post("/rezervasyonlar/1/iptal")
    assert istemci.post("/rezervasyonlar/1/iptal").status_code == 409


def test_olmayan_rezervasyon_iptali_404():
    assert istemci.post("/rezervasyonlar/7/iptal").status_code == 404
