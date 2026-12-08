from app.models.etkinlik import Etkinlik


def etkinlik(kapasite=3, fiyat=100.0):
    return Etkinlik(id=1, ad="Konser", tarih="15.06.2030", kapasite=kapasite, fiyat=fiyat)


def test_doluluk_bir_basamaga_yuvarlanir():
    assert etkinlik(kapasite=3).doluluk_orani(1) == 33.3


def test_sifir_kapasitede_doluluk_sifir():
    assert etkinlik(kapasite=0).doluluk_orani(0) == 0.0


def test_ucretsiz_mi():
    assert etkinlik(fiyat=0).ucretsiz_mi() is True
    assert etkinlik(fiyat=10).ucretsiz_mi() is False
