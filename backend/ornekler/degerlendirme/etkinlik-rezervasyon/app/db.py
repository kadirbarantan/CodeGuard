"""Bellekte tutulan basit veri deposu (gerçek veritabanı yerine)."""

_ETKINLIKLER: list[dict] = []
_REZERVASYONLAR: list[dict] = []
_SAYAC = {"etkinlik": 0, "rezervasyon": 0}


def etkinlikler() -> list[dict]:
    """Etkinlik listesini döndürür."""
    return _ETKINLIKLER


def rezervasyonlar() -> list[dict]:
    """Rezervasyon listesini döndürür. İptal edilenler de listede kalır (`iptal` alanı True)."""
    return _REZERVASYONLAR


def yeni_kimlik(tur: str) -> int:
    """`tur` ("etkinlik" ya da "rezervasyon") için sıradaki benzersiz kimliği döndürür."""
    _SAYAC[tur] += 1
    return _SAYAC[tur]


def etkinlik_bul(etkinlik_id: int) -> dict | None:
    """Kimliği verilen etkinliği döndürür; yoksa None."""
    return next((e for e in _ETKINLIKLER if e["id"] == etkinlik_id), None)


def temizle() -> None:
    """Bütün kayıtları siler ve kimlik sayaçlarını sıfırlar."""
    _ETKINLIKLER.clear()
    _REZERVASYONLAR.clear()
    _SAYAC["etkinlik"] = 0
    _SAYAC["rezervasyon"] = 0
