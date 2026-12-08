"""Koltuk kuralları: ayrılan koltuklar, boş koltuklar ve yer kontrolü."""
from ..db import etkinlik_bul, rezervasyonlar


def ayrilan_koltuk(etkinlik_id: int) -> int:
    """Etkinlik için ayrılmış koltuk sayısı.

    Yalnızca iptal edilmemiş rezervasyonlar sayılır; iptal edilen koltuklar yeniden satışa açıktır.
    """
    return sum(r["adet"] for r in rezervasyonlar() if r["etkinlik_id"] == etkinlik_id)


def bos_koltuk(etkinlik_id: int) -> int:
    """Etkinlikte kalan boş koltuk sayısı. Etkinlik yoksa KeyError fırlatır."""
    etkinlik = etkinlik_bul(etkinlik_id)
    if etkinlik is None:
        raise KeyError(etkinlik_id)
    return etkinlik["kapasite"] - ayrilan_koltuk(etkinlik_id)


def yer_var_mi(etkinlik_id: int, adet: int) -> bool:
    """İstenen adet kadar boş koltuk varsa True.

    Kalan koltukların tamamı istenebilir: 2 boş koltuk varken 2 koltuk istemek geçerlidir.
    """
    return adet < bos_koltuk(etkinlik_id)
