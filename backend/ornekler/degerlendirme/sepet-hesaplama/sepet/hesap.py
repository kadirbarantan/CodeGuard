"""Sipariş özeti: sepet, kupon, KDV ve kargo bir arada."""
from datetime import date

from .kargo import kargo_ucreti
from .kdv import kdv_tutari
from .kupon import indirim_tutari, kupon_bul
from .para import yuvarla
from .sepet import Sepet


def siparis_ozeti(sepet: Sepet, kupon_kodu: str | None = None, bugun: date | None = None) -> dict:
    """Sepetin ödenecek tutarını adım adım hesaplar.

    1. `ara_toplam`: KDV hariç satır toplamı.
    2. `indirim`: kupon varsa KDV hariç ara toplama uygulanır.
    3. `kdv`: satırların KDV'lerinin toplamı, indirim oranında azaltılmış
       (ara toplamın %10'u indirildiyse KDV de %10 azalır).
    4. `kargo`: indirimli tutara (ara_toplam − indirim, KDV hariç) göre belirlenir (kargo.py).
    5. `toplam`: ara_toplam − indirim + kdv + kargo.

    Bütün tutarlar kuruşa yuvarlanır (para.yuvarla). Boş sepette ValueError fırlatır.
    `bugun` verilmezse bugünün tarihi kullanılır.
    """
    if sepet.bos_mu():
        raise ValueError("Sepet boş")
    bugun = bugun or date.today()
    ara_toplam = sepet.ara_toplam()
    indirim = 0.0
    if kupon_kodu:
        indirim = indirim_tutari(kupon_bul(kupon_kodu, bugun), ara_toplam)
    oran = 1 - indirim / ara_toplam if ara_toplam else 1
    kdv = sum(kdv_tutari(urun.birim_fiyat * adet, urun.kategori) for urun, adet in sepet.satirlar()) * oran
    kargo = kargo_ucreti(ara_toplam)
    return {
        "ara_toplam": yuvarla(ara_toplam),
        "indirim": yuvarla(indirim),
        "kdv": yuvarla(kdv),
        "kargo": yuvarla(kargo),
        "toplam": yuvarla(ara_toplam - indirim + kdv + kargo),
    }
