"""Etkinlik modeli."""
from dataclasses import dataclass


@dataclass
class Etkinlik:
    id: int
    ad: str
    tarih: str
    kapasite: int
    fiyat: float

    def doluluk_orani(self, ayrilan: int) -> float:
        """Ayrılan koltukların kapasiteye oranı, yüzde olarak ve bir ondalık basamağa yuvarlanmış.

        Kapasite 0 ise 0.0 döner.
        """
        if self.kapasite == 0:
            return 0.0
        return round(ayrilan * 100 / self.kapasite, 1)

    def ucretsiz_mi(self) -> bool:
        """Fiyatı 0 olan etkinlik ücretsizdir."""
        return self.fiyat == 0
