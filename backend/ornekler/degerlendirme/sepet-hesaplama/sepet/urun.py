"""Ürün modeli."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Urun:
    """Sepete eklenebilen ürün. `birim_fiyat` KDV hariçtir."""

    ad: str
    birim_fiyat: float
    kategori: str = "genel"

    def __post_init__(self):
        if not self.ad.strip():
            raise ValueError("Ürün adı boş olamaz")
        if self.birim_fiyat < 0:
            raise ValueError("Birim fiyat negatif olamaz")
