import pytest

from sepet.urun import Urun


def test_urun_olusturulur():
    urun = Urun("Defter", 45.0)
    assert urun.kategori == "genel"


def test_bos_ad_reddedilir():
    with pytest.raises(ValueError):
        Urun("  ", 10.0)


def test_negatif_fiyat_reddedilir():
    with pytest.raises(ValueError):
        Urun("Kalem", -1.0)
