import pytest

from sepet.kdv import kdv_orani, kdv_tutari


@pytest.mark.parametrize("kategori, oran", [("gida", 0.01), ("kitap", 0.10), ("genel", 0.20)])
def test_kdv_oranlari(kategori, oran):
    assert kdv_orani(kategori) == oran


def test_bilinmeyen_kategori_reddedilir():
    # Bilinen hata 4: belgelenen davranış ValueError, kod sessizce %20 kullanıyor
    with pytest.raises(ValueError):
        kdv_orani("elektronik")


def test_kdv_tutari():
    assert kdv_tutari(100.0, "kitap") == pytest.approx(10.0)
