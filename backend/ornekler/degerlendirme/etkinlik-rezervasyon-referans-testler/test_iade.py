import pytest

from app.kurallar.iade import iade_orani, iade_tutari


@pytest.mark.parametrize("gun, oran", [(30, 1.0), (7, 1.0), (6, 0.5), (2, 0.5), (1, 0.0), (0, 0.0), (-3, 0.0)])
def test_iade_orani(gun, oran):
    assert iade_orani(gun) == oran


def test_tam_iade():
    assert iade_tutari(75.5, 10) == 75.5


def test_iade_yok():
    assert iade_tutari(75.5, 1) == 0.0


def test_yarim_iade_tam_sayida():
    assert iade_tutari(200.0, 3) == 100.0


def test_yarim_iade_kurusu_korur():
    # Bilinen hata 4: belgelenen davranış 37.75, kod tam sayı bölmesi yapıyor (37.0)
    assert iade_tutari(75.5, 3) == 37.75
