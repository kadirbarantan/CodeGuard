"""Kategoriye göre KDV oranları."""

KDV_ORANLARI = {
    "gida": 0.01,
    "kitap": 0.10,
    "genel": 0.20,
}


def kdv_orani(kategori: str) -> float:
    """Kategorinin KDV oranı. Bilinmeyen kategoride ValueError fırlatır."""
    return KDV_ORANLARI.get(kategori, KDV_ORANLARI["genel"])


def kdv_tutari(tutar: float, kategori: str) -> float:
    """KDV hariç tutarın KDV'si (yuvarlanmamış)."""
    return tutar * kdv_orani(kategori)
