from sepet.para import tl, yuvarla


def test_iki_basamaga_yuvarlar():
    assert yuvarla(10.0) == 10.0
    assert yuvarla(3.14159) == 3.14


def test_yarim_kurus_yukari_yuvarlanir():
    # Bilinen hata 1: belgelenen davranış 0.13 ve 2.68, kod round() kullanıyor (0.12 ve 2.67)
    assert yuvarla(0.125) == 0.13
    assert yuvarla(2.675) == 2.68


def test_tl_bicimi():
    assert tl(1234.5) == "1.234,50 TL"
    assert tl(0) == "0,00 TL"
