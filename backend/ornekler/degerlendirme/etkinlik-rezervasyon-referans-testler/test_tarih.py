from datetime import date

import pytest

from app.utils.tarih import gecmis_mi, gun_farki, tarih_coz


def test_tarih_cozulur():
    assert tarih_coz(" 05.03.2030 ") == date(2030, 3, 5)


def test_yanlis_bicim_valueerror():
    with pytest.raises(ValueError):
        tarih_coz("2030/03/05")


def test_gun_farki_negatif_olabilir():
    assert gun_farki(date(2030, 6, 10), date(2030, 6, 1)) == -9


def test_bugun_gecmis_sayilmaz():
    assert gecmis_mi(date(2030, 6, 1), date(2030, 6, 1)) is False
    assert gecmis_mi(date(2030, 5, 31), date(2030, 6, 1)) is True
