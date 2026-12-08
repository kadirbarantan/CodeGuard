from fastapi.testclient import TestClient

from app.main import app

istemci = TestClient(app)


def etkinlik_olustur(ad="Konser", tarih="15.06.2030", kapasite=100, fiyat=250.0):
    return istemci.post(
        "/etkinlikler", json={"ad": ad, "tarih": tarih, "kapasite": kapasite, "fiyat": fiyat}
    )


def test_etkinlik_olusturulur():
    yanit = etkinlik_olustur(ad="  Konser  ")
    assert yanit.status_code == 201
    assert yanit.json() == {
        "id": 1, "ad": "Konser", "tarih": "15.06.2030", "kapasite": 100, "fiyat": 250.0,
    }


def test_bos_ad_reddedilir():
    assert etkinlik_olustur(ad="   ").status_code == 400


def test_yanlis_bicimli_tarih_reddedilir():
    assert etkinlik_olustur(tarih="2030-06-15").status_code == 400


def test_olmayan_gun_reddedilir():
    assert etkinlik_olustur(tarih="31.02.2030").status_code == 400


def test_sifir_kapasite_reddedilir():
    assert etkinlik_olustur(kapasite=0).status_code == 400


def test_cok_buyuk_kapasite_reddedilir():
    assert etkinlik_olustur(kapasite=10001).status_code == 400


def test_en_buyuk_kapasite_kabul_edilir():
    assert etkinlik_olustur(kapasite=10000).status_code == 201


def test_negatif_fiyat_reddedilir():
    assert etkinlik_olustur(fiyat=-1).status_code == 400


def test_ucretsiz_etkinlik_kabul_edilir():
    # Bilinen hata 1: belgelenen davranış 201, kod fiyat 0'ı da reddediyor (400)
    yanit = etkinlik_olustur(fiyat=0)
    assert yanit.status_code == 201
    assert yanit.json()["fiyat"] == 0


def test_kimlikler_sirayla_verilir():
    assert etkinlik_olustur().json()["id"] == 1
    assert etkinlik_olustur(ad="Tiyatro").json()["id"] == 2


def test_etkinlikler_bos_koltukla_listelenir():
    etkinlik_olustur(kapasite=50)
    liste = istemci.get("/etkinlikler").json()
    assert len(liste) == 1
    assert liste[0]["bos_koltuk"] == 50


def test_olmayan_etkinlik_404():
    assert istemci.get("/etkinlikler/99").status_code == 404


def test_etkinlik_doluluk_oraniyla_doner():
    etkinlik_olustur(kapasite=3)
    yanit = istemci.get("/etkinlikler/1").json()
    assert yanit["bos_koltuk"] == 3
    assert yanit["doluluk"] == 0.0
