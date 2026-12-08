import pytest

from sepet.sepet import Sepet
from sepet.urun import Urun

DEFTER = Urun("Defter", 45.0)
KALEM = Urun("Kalem", 12.5)


def test_yeni_sepet_bos():
    assert Sepet().bos_mu() is True


def test_urun_eklenir():
    sepet = Sepet()
    sepet.ekle(DEFTER, 2)
    assert sepet.adet("Defter") == 2
    assert sepet.bos_mu() is False


def test_sifir_adet_reddedilir():
    with pytest.raises(ValueError):
        Sepet().ekle(DEFTER, 0)


def test_ayni_urun_eklenince_adet_artar():
    # Bilinen hata 2: belgelenen davranış 5, kod adedin üzerine yazıyor (3)
    sepet = Sepet()
    sepet.ekle(DEFTER, 2)
    sepet.ekle(DEFTER, 3)
    assert sepet.adet("Defter") == 5
    assert len(sepet.satirlar()) == 1


def test_satirlar_eklenme_sirasinda():
    sepet = Sepet()
    sepet.ekle(KALEM)
    sepet.ekle(DEFTER)
    assert [u.ad for u, _ in sepet.satirlar()] == ["Kalem", "Defter"]


def test_olmayan_urunun_adedi_sifir():
    assert Sepet().adet("Silgi") == 0


def test_ara_toplam():
    sepet = Sepet()
    sepet.ekle(DEFTER, 2)
    sepet.ekle(KALEM, 4)
    assert sepet.ara_toplam() == 140.0


def test_urun_cikarilir():
    sepet = Sepet()
    sepet.ekle(KALEM, 4)
    sepet.cikar("Kalem", 1)
    assert sepet.adet("Kalem") == 3


def test_olmayan_urun_cikarilamaz():
    with pytest.raises(KeyError):
        Sepet().cikar("Kalem")


def test_fazlasi_cikarilamaz():
    sepet = Sepet()
    sepet.ekle(KALEM, 2)
    with pytest.raises(ValueError):
        sepet.cikar("Kalem", 3)


def test_adedi_sifirlanan_urun_kaldirilir():
    # Bilinen hata 3: belgelenen davranış satır kalkar, kod 0 adetli satırı bırakıyor
    sepet = Sepet()
    sepet.ekle(KALEM, 2)
    sepet.cikar("Kalem", 2)
    assert sepet.bos_mu() is True
    assert sepet.satirlar() == []
