"""İptal edilen rezervasyonların iade kuralları."""

TAM_IADE_GUN = 7
YARIM_IADE_GUN = 2


def iade_orani(gun_kala: int) -> float:
    """Etkinliğe kalan gün sayısına göre iade oranı.

    - 7 gün ve daha fazla: 1.0 (tam iade)
    - 2 ile 6 gün arası: 0.5 (yarım iade)
    - 2 günden az: 0.0 (iade yok)
    """
    if gun_kala >= TAM_IADE_GUN:
        return 1.0
    if gun_kala >= YARIM_IADE_GUN:
        return 0.5
    return 0.0


def iade_tutari(odenen: float, gun_kala: int) -> float:
    """Ödenen tutar ve kalan güne göre iade edilecek tutar, kuruşa (2 basamak) yuvarlanmış.

    Örnek: 75.50 TL ödenmiş ve etkinliğe 3 gün kalmışsa iade 37.75 TL'dir.
    """
    oran = iade_orani(gun_kala)
    if oran == 1.0:
        return round(odenen, 2)
    if oran == 0.5:
        return round(odenen // 2, 2)
    return 0.0
