import pytest

from app import db
from app.kurallar.kapasite import ayrilan_koltuk, bos_koltuk, yer_var_mi


def etkinlik_ekle(kapasite=5):
    etkinlik = {"id": db.yeni_kimlik("etkinlik"), "ad": "Konser", "tarih": "15.06.2030",
                "kapasite": kapasite, "fiyat": 100.0}
    db.etkinlikler().append(etkinlik)
    return etkinlik["id"]


def rezervasyon_ekle(etkinlik_id, adet, iptal=False):
    db.rezervasyonlar().append({"id": db.yeni_kimlik("rezervasyon"), "etkinlik_id": etkinlik_id,
                                "eposta": "a@b.com", "adet": adet, "tutar": 0.0, "iptal": iptal})


def test_ayrilan_koltuklar_toplanir():
    eid = etkinlik_ekle()
    rezervasyon_ekle(eid, 2)
    rezervasyon_ekle(eid, 1)
    assert ayrilan_koltuk(eid) == 3


def test_baska_etkinligin_rezervasyonu_sayilmaz():
    eid = etkinlik_ekle()
    diger = etkinlik_ekle()
    rezervasyon_ekle(diger, 4)
    assert ayrilan_koltuk(eid) == 0


def test_iptal_edilen_rezervasyon_sayilmaz():
    # Bilinen hata 2: belgelenen davranış 1, kod iptal edilenleri de sayıyor (3)
    eid = etkinlik_ekle()
    rezervasyon_ekle(eid, 1)
    rezervasyon_ekle(eid, 2, iptal=True)
    assert ayrilan_koltuk(eid) == 1


def test_bos_koltuk_hesaplanir():
    eid = etkinlik_ekle(kapasite=5)
    rezervasyon_ekle(eid, 2)
    assert bos_koltuk(eid) == 3


def test_olmayan_etkinlik_icin_keyerror():
    with pytest.raises(KeyError):
        bos_koltuk(42)


def test_yetersiz_yer():
    eid = etkinlik_ekle(kapasite=2)
    assert yer_var_mi(eid, 3) is False


def test_yeterli_yer():
    eid = etkinlik_ekle(kapasite=5)
    assert yer_var_mi(eid, 1) is True


def test_kalan_koltuklarin_tamami_ayrilabilir():
    # Bilinen hata 3: belgelenen davranış True, kod son koltukları vermiyor (False)
    eid = etkinlik_ekle(kapasite=5)
    rezervasyon_ekle(eid, 3)
    assert yer_var_mi(eid, 2) is True
