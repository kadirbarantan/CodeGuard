"""Kargo ücreti."""

UCRETSIZ_KARGO_ESIGI = 500.0
KARGO_UCRETI = 39.90


def kargo_ucreti(tutar: float) -> float:
    """`tutar` 500 TL ve üzeriyse kargo ücretsizdir (0.0); değilse 39.90 TL."""
    if tutar >= UCRETSIZ_KARGO_ESIGI:
        return 0.0
    return KARGO_UCRETI
