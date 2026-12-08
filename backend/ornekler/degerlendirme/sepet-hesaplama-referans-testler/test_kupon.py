from datetime import date

import pytest

from sepet.kupon import indirim_tutari, kupon_bul

BUGUN = date(2030, 6, 1)


def test_kupon_kodu_buyuk_kucuk_harf_duyarsiz():
    assert kupon_bul("  yuzde10 ", BUGUN)["deger"] == 10


def test_gecersiz_kupon():
    with pytest.raises(ValueError):
        kupon_bul("BEDAVA", BUGUN)


def test_son_gun_gecerli():
    assert kupon_bul("YAZ25", date(2030, 8, 31))["deger"] == 25


def test_suresi_dolmus_kupon():
    with pytest.raises(ValueError):
        kupon_bul("YAZ25", date(2030, 9, 1))


def test_yuzde_indirim():
    assert indirim_tutari(kupon_bul("YUZDE10", BUGUN), 300.0) == pytest.approx(30.0)


def test_yuzde_indirim_ust_siniri():
    assert indirim_tutari(kupon_bul("YUZDE10", BUGUN), 2000.0) == 100


def test_en_az_tutarin_altinda_indirim_yok():
    assert indirim_tutari(kupon_bul("SABIT50", BUGUN), 150.0) == 0.0


def test_en_az_tutarin_ustunde_sabit_indirim():
    assert indirim_tutari(kupon_bul("SABIT50", BUGUN), 250.0) == 50


def test_en_az_tutar_dahil():
    # Bilinen hata 5: belgelenen davranış 50, kod tam 200 TL'de indirim vermiyor (0)
    assert indirim_tutari(kupon_bul("SABIT50", BUGUN), 200.0) == 50


def test_indirim_ara_toplami_gecmez():
    kupon = {"tur": "sabit", "deger": 50, "en_az": 0, "en_fazla": None}
    assert indirim_tutari(kupon, 30.0) == 30.0
