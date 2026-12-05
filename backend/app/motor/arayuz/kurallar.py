"""Sayfa Haritası'ndan kodla çıkarılan zorunlu beklentiler (belge 39): test tasarımının bilinen yöntemleri.

Dil modeli her çalıştırmada farklı testler yazar; hatayı ortaya çıkaran girdiye (kuralın sınırı, tek başına boş
bırakılan zorunlu alan, karışık durumdaki liste) denk gelmesi şansa kalır. Bu modül sayfadaki kalıpları bulup
"planda mutlaka olmalı" listesi üretir; UI Planlayıcı ve UI Test Yazıcı'nın istemine eklenir.

Kurallar genel web formu kalıplarıdır, geliştirme sitesine özel değildir (K7):
    sinir     "en az N karakter" / "en fazla N" / "at least N" → N−1 (ve N+1) ile sınır değeri
    zorunlu   adı "*" ile biten her alan → yalnızca o alan boş, diğerleri geçerli
    filtre    basılı (pressed) düğme grubu → karışık durum kurup her filtrede listenin içeriği
    durum     liste + ekleme formu → birkaç kayıt ekleyip durum değiştirince sayaç / özet yazısı
    sayac     "0 / 500" gibi karakter sayacı → yazınca sayının değişmesi
"""
from __future__ import annotations

import re

_SINIR = [
    (re.compile(r"en az (\d+) karakter", re.I), "alt"),
    (re.compile(r"en fazla (\d+) karakter", re.I), "ust"),
    (re.compile(r"at least (\d+) char", re.I), "alt"),
    (re.compile(r"(?:at most|maximum|max\.?) (\d+) char", re.I), "ust"),
    (re.compile(r"minimum (\d+) char", re.I), "alt"),
]
_SAYAC = re.compile(r"\b0\s*/\s*(\d+)\b")
_BASILI = re.compile(r'button "([^"]+)" \[pressed\]')


def _metin(s: dict) -> str:
    return s.get("metin") or ""


def zorunlu_beklentiler(harita: dict) -> list[dict]:
    """[{sayfa, tur, beklenti}] — her sayfa ve kalıp için bir madde."""
    sonuc: list[dict] = []
    gorulen: set = set()

    def ekle(sayfa: str, tur: str, beklenti: str) -> None:
        if (sayfa, beklenti) not in gorulen:
            gorulen.add((sayfa, beklenti))
            sonuc.append({"sayfa": sayfa, "tur": tur, "beklenti": beklenti})

    for s in harita.get("sayfalar", []):
        if s.get("ogeler") is None:
            continue
        yol, metin = s["yol"], _metin(s)
        for kalip, yon in _SINIR:
            for m in kalip.finditer(metin):
                n = int(m.group(1))
                cumle = m.group(0)
                if yon == "alt":
                    ekle(yol, "sinir", f'"{cumle}" kuralı: tam {n - 1} karakterlik değerle (diğer alanlar geçerli) gönderilince '
                                       f"reddedilmeli; tam {n} karakterle kabul edilmeli. Çok kısa bir değer yetmez, sınırın hemen altı denenmeli.")
                else:
                    ekle(yol, "sinir", f'"{cumle}" kuralı: tam {n + 1} karakterle reddedilmeli (ya da yazılamamalı); tam {n} ile kabul edilmeli.')
        zorunlu = [o["ad"] for o in s.get("ogeler") or [] if (o.get("ad") or "").rstrip().endswith("*")
                   and o.get("rol") in ("textbox", "combobox", "spinbutton", "searchbox")]
        for ad in zorunlu:
            digerleri = [z for z in zorunlu if z != ad]
            ekle(yol, "zorunlu", f'Yalnızca "{ad}" boşken (diğer zorunlu alanlar{" " + ", ".join(digerleri) if digerleri else ""} '
                                 "geçerli dolu) gönderilince form gönderilmemeli: başarı mesajı çıkmamalı. Bütün alanları birlikte "
                                 "boş bırakmak yetmez; her zorunlu alan ayrı bir testte tek başına boş bırakılmalı.")
        satirlar = metin.splitlines()
        basili_i = next((i for i, x in enumerate(satirlar) if _BASILI.search(x)), None)
        if basili_i is not None:
            girinti = len(satirlar[basili_i]) - len(satirlar[basili_i].lstrip())
            grup = []
            for x in satirlar[max(0, basili_i - 6):basili_i + 7]:
                m = re.match(r'\s*- button "([^"]+)"', x)
                if m and len(x) - len(x.lstrip()) == girinti:
                    grup.append(m.group(1))
            ekle(yol, "filtre", f"Filtre düğmeleri ({', '.join(grup)}): önce farklı durumlarda kayıtlar oluştur (ör. biri "
                                "tamamlanmış / işaretli iki kayıt), sonra her filtrede listede YALNIZCA uygun kayıtların kaldığını "
                                "(sayısını ve adlarını) denetle. Düğmenin basılı görünmesi yetmez.")
        if re.search(r"^\s*- list\b", metin, re.M) and s.get("formlar"):
            ekle(yol, "durum", "Listeye birkaç kayıt ekle, birinin durumunu değiştir (tamamla / işaretle / sil); sayfadaki sayaç ya "
                               "da özet yazılarının (ör. \"N … kaldı\", \"N kayıt\") yeni duruma uyduğunu denetle. Bu yazılar boş "
                               "listede görünmeyebilir; kayıt eklenince çıkar.")
        for m in _SAYAC.finditer(metin):
            ekle(yol, "sayac", f'Karakter sayacı "{m.group(0)}": metin yazınca sayı yazılan karakter sayısına eşit olmalı '
                               "(ör. 7 karakter → \"7 / ...\").")
    return sonuc


def metin(liste: list[dict]) -> str:
    if not liste:
        return ""
    return "\n".join(f"- [{b['sayfa']}] {b['beklenti']}" for b in liste)
