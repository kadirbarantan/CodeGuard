"""Referans testlerin ortak yardımcıları. Her test yeni bir tarayıcı bağlamında başlar (yerel depo boş)."""
import datetime as dt

import pytest


def uye_ol(page, eposta="ali@ornek.com", sifre="gizli1234", ad="Ali Demir", sifre2=None):
    page.goto("/uye-ol.html")
    page.get_by_label("Ad soyad *").fill(ad)
    page.get_by_label("E-posta *").fill(eposta)
    page.get_by_label("Şifre *").fill(sifre)
    page.get_by_label("Şifre (tekrar) *").fill(sifre if sifre2 is None else sifre2)
    page.get_by_role("button", name="Üye ol").click()


@pytest.fixture
def girisli(page):
    """Üye olmuş (oturumu açık) ve menüye gelmiş kullanıcı."""
    uye_ol(page)
    page.wait_for_url("**/menu.html")
    return page


def sepete_ekle(page, *urunler):
    page.goto("/menu.html")
    for urun in urunler:
        page.get_by_role("button", name=f"{urun} sepete ekle").click()
    page.goto("/sepet.html")


def gun(fark):
    return (dt.date.today() + dt.timedelta(days=fark)).isoformat()
