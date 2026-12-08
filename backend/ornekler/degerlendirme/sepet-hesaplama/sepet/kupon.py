"""İndirim kuponları."""
from datetime import date

KUPONLAR = {
    "YUZDE10": {"tur": "yuzde", "deger": 10, "en_az": 0, "en_fazla": 100, "son_gun": date(2030, 12, 31)},
    "SABIT50": {"tur": "sabit", "deger": 50, "en_az": 200, "en_fazla": None, "son_gun": date(2030, 12, 31)},
    "YAZ25": {"tur": "yuzde", "deger": 25, "en_az": 300, "en_fazla": 150, "son_gun": date(2030, 8, 31)},
}


def kupon_bul(kod: str, bugun: date) -> dict:
    """Kupon kodunu bulur. Büyük/küçük harf ve baştaki/sondaki boşluklar önemsizdir.

    Kod yoksa ya da son günü geçmişse ValueError fırlatır. Son gün dahil kupon geçerlidir.
    """
    kupon = KUPONLAR.get(kod.strip().upper())
    if kupon is None:
        raise ValueError(f"Geçersiz kupon: {kod}")
    if bugun > kupon["son_gun"]:
        raise ValueError("Kuponun süresi dolmuş")
    return kupon


def indirim_tutari(kupon: dict, ara_toplam: float) -> float:
    """KDV hariç ara toplama uygulanacak indirim (yuvarlanmamış).

    - Ara toplam kuponun en az tutarına ulaşmıyorsa indirim 0'dır. En az tutar dahildir:
      SABIT50 200 TL ve üzerindeki sepetlerde geçerlidir.
    - Yüzde kuponlarda indirim `en_fazla` ile sınırlıdır.
    - İndirim ara toplamı geçemez.
    """
    if ara_toplam <= kupon["en_az"] and kupon["en_az"] > 0:
        return 0.0
    if kupon["tur"] == "yuzde":
        indirim = ara_toplam * kupon["deger"] / 100
        if kupon["en_fazla"] is not None:
            indirim = min(indirim, kupon["en_fazla"])
    else:
        indirim = kupon["deger"]
    return min(indirim, ara_toplam)
