"""Tarih yardımcıları. Tarihler "GG.AA.YYYY" biçiminde metin olarak gelir."""
from datetime import date, datetime


def tarih_coz(metin: str) -> date:
    """"GG.AA.YYYY" biçimindeki metni tarihe çevirir.

    Başındaki ve sonundaki boşluklar yok sayılır. Biçim yanlışsa ya da böyle bir gün yoksa
    (ör. "31.02.2026") ValueError fırlatır.
    """
    return datetime.strptime(metin.strip(), "%d.%m.%Y").date()


def gun_farki(baslangic: date, bitis: date) -> int:
    """bitis ile baslangic arasındaki gün sayısı. bitis önceyse negatiftir."""
    return (bitis - baslangic).days


def gecmis_mi(tarih: date, bugun: date) -> bool:
    """Tarih bugünden önceyse True. Bugünün tarihi geçmiş sayılmaz."""
    return tarih < bugun
