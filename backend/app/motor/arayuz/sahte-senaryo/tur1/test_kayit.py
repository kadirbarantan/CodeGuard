import re

from playwright.sync_api import expect

from conftest import kayit_ol


def test_kayit_olunca_gorevlere_gidilir(page):
    """Akış: Kayıt olma"""
    kayit_ol(page)
    page.wait_for_url("**/gorevler.html")
    expect(page.get_by_role("heading", name="Görevlerim")).to_be_visible()


def test_bos_ad_reddedilir(page):
    """Akış: Kayıt olma"""
    kayit_ol(page, ad="  ")
    expect(page.get_by_role("alert")).to_have_text("Ad soyad boş olamaz.")


def test_sifreler_eslesmeli(page):
    """Akış: Kayıt olma"""
    page.goto("/kayit.html")
    page.get_by_label("Ad soyad").fill("Ayşe")
    page.get_by_label("E-posta").fill("ayse@ornek.com")
    page.get_by_label("Şifre", exact=True).fill("gizli1234")
    page.get_by_label("Şifre (tekrar)").fill("gizli12345")
    page.get_by_role("button", name="Hesap oluştur").click()
    expect(page.get_by_role("alert")).to_have_text("Şifreler eşleşmiyor.")


def test_kisa_sifre_reddedilir(page):
    """Akış: Kayıt olma

    Şifre ipucu "En az 8 karakter olmalı." diyor; 7 karakterlik şifre kabul edilmemeli.
    """
    kayit_ol(page, sifre="gizli12")
    expect(page.get_by_role("alert")).not_to_have_text("")
    expect(page).to_have_url(re.compile(r"/kayit\.html$"))


def test_ayni_eposta_ikinci_kez_kayit_olamaz(page):
    """Akış: Kayıt olma"""
    kayit_ol(page)
    page.wait_for_url("**/gorevler.html")
    kayit_ol(page)
    expect(page.get_by_role("alert")).to_have_text("Bu e-posta zaten kayıtlı.")
