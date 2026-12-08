"""Alışveriş sepeti."""
from .urun import Urun


class Sepet:
    """Ürünleri ve adetlerini tutar. Her ürün sepette tek satırdır."""

    def __init__(self):
        self._satirlar: dict[str, tuple[Urun, int]] = {}

    def ekle(self, urun: Urun, adet: int = 1) -> None:
        """Ürünü sepete ekler.

        Adet 1'den küçükse ValueError fırlatır. Ürün sepette zaten varsa adedi artırılır
        (2 defter varken 3 defter eklemek sepette 5 defter bırakır).
        """
        if adet < 1:
            raise ValueError("Adet en az 1 olmalı")
        self._satirlar[urun.ad] = (urun, adet)

    def cikar(self, ad: str, adet: int = 1) -> None:
        """Üründen `adet` kadar çıkarır.

        Ürün sepette yoksa KeyError, sepettekinden fazlası çıkarılmak istenirse ValueError fırlatır.
        Adedi sıfıra inen ürün sepetten tamamen kaldırılır.
        """
        if ad not in self._satirlar:
            raise KeyError(ad)
        urun, mevcut = self._satirlar[ad]
        if adet > mevcut:
            raise ValueError("Sepette o kadar ürün yok")
        self._satirlar[ad] = (urun, mevcut - adet)

    def satirlar(self) -> list[tuple[Urun, int]]:
        """Sepetteki (ürün, adet) çiftleri, eklenme sırasıyla."""
        return list(self._satirlar.values())

    def adet(self, ad: str) -> int:
        """Ürünün sepetteki adedi; ürün yoksa 0."""
        return self._satirlar.get(ad, (None, 0))[1]

    def bos_mu(self) -> bool:
        """Sepette hiç ürün yoksa True."""
        return not self._satirlar

    def ara_toplam(self) -> float:
        """KDV hariç satır toplamlarının toplamı (birim fiyat × adet), yuvarlanmamış."""
        return sum(urun.birim_fiyat * adet for urun, adet in self._satirlar.values())
