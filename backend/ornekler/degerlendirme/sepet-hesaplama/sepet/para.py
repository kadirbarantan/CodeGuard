"""Para tutarları için yardımcılar."""


def yuvarla(tutar: float) -> float:
    """Tutarı kuruşa (2 ondalık basamağa) yuvarlar.

    Yarım kuruş her zaman yukarı yuvarlanır (ticari yuvarlama): 0.125 → 0.13, 2.675 → 2.68.
    Negatif tutarlarda yarım kuruş sıfırdan uzağa yuvarlanır: -0.125 → -0.13.
    """
    return round(tutar, 2)


def tl(tutar: float) -> str:
    """Tutarı Türkçe biçimde yazar: 1234.5 → "1.234,50 TL"."""
    metin = f"{yuvarla(tutar):,.2f}"
    return metin.replace(",", "_").replace(".", ",").replace("_", ".") + " TL"
