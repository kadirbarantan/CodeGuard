from datetime import date

import pytest

from sepet.hesap import siparis_ozeti
from sepet.sepet import Sepet
from sepet.urun import Urun

BUGUN = date(2030, 6, 1)


def sepet_yap(*satirlar):
    sepet = Sepet()
    for urun, adet in satirlar:
        sepet.ekle(urun, adet)
    return sepet


def test_bos_sepet_reddedilir():
    with pytest.raises(ValueError):
        siparis_ozeti(Sepet(), bugun=BUGUN)


def test_kuponsuz_ozet():
    sepet = sepet_yap((Urun("Defter", 50.0, "genel"), 2), (Urun("Roman", 100.0, "kitap"), 1))
    assert siparis_ozeti(sepet, bugun=BUGUN) == {
        "ara_toplam": 200.0, "indirim": 0.0, "kdv": 30.0, "kargo": 39.9, "toplam": 269.9,
    }


def test_kupon_kdv_yi_orantili_azaltir():
    sepet = sepet_yap((Urun("Defter", 50.0, "genel"), 4))
    ozet = siparis_ozeti(sepet, "YUZDE10", bugun=BUGUN)
    assert ozet["indirim"] == 20.0
    assert ozet["kdv"] == 36.0
    assert ozet["toplam"] == 255.9


def test_buyuk_sepette_kargo_ucretsiz():
    sepet = sepet_yap((Urun("Pirinç", 100.0, "gida"), 6))
    ozet = siparis_ozeti(sepet, bugun=BUGUN)
    assert ozet["kargo"] == 0.0
    assert ozet["toplam"] == 606.0


def test_kargo_esigi_indirimli_tutara_bakar():
    # Bilinen hata 6: belgelenen davranış 39.90, kod indirim öncesi tutara bakıp kargoyu ücretsiz yapıyor
    sepet = sepet_yap((Urun("Pirinç", 100.0, "gida"), 5))
    ozet = siparis_ozeti(sepet, "SABIT50", bugun=BUGUN)
    assert ozet["indirim"] == 50.0
    assert ozet["kargo"] == 39.9


def test_bugun_verilmezse_bugunun_tarihi():
    sepet = sepet_yap((Urun("Kalem", 10.0, "genel"), 1))
    assert siparis_ozeti(sepet)["ara_toplam"] == 10.0
