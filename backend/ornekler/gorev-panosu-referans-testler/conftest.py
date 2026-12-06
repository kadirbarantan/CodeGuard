"""Referans testlerin ortak yardımcıları. Her test yeni bir tarayıcı bağlamında başlar (yerel depo boş)."""
import pytest


def kayit_ol(page, eposta="ayse@ornek.com", sifre="gizli1234", ad="Ayşe Yılmaz"):
    page.goto("/kayit.html")
    page.get_by_label("Ad soyad").fill(ad)
    page.get_by_label("E-posta").fill(eposta)
    page.get_by_label("Şifre", exact=True).fill(sifre)
    page.get_by_label("Şifre (tekrar)").fill(sifre)
    page.get_by_role("button", name="Hesap oluştur").click()


@pytest.fixture
def girisli(page):
    """Kayıt olmuş ve görevler sayfasına gelmiş kullanıcı."""
    kayit_ol(page)
    page.wait_for_url("**/gorevler.html")
    return page


def gorev_ekle(page, baslik, oncelik="Orta"):
    page.get_by_label("Görev başlığı").fill(baslik)
    page.get_by_label("Öncelik").select_option(label=oncelik)
    page.get_by_role("button", name="Görev ekle").click()
