from playwright.sync_api import expect

from conftest import uye_ol


def test_bos_zorunlu_alan(page):
    uye_ol(page, ad="")
    expect(page.get_by_role("alert")).to_have_text("Tüm zorunlu alanları doldur.")


def test_gecersiz_eposta(page):
    uye_ol(page, eposta="ali-ornek.com")
    expect(page.get_by_role("alert")).to_have_text("Geçerli bir e-posta adresi yaz.")


def test_yedi_karakter_sifre_reddedilir(page):
    uye_ol(page, sifre="gizli12")
    expect(page.get_by_role("alert")).to_have_text("Şifre en az 8 karakter olmalı.")


def test_sekiz_karakter_sifre_kabul(page):
    uye_ol(page, sifre="gizli123")
    page.wait_for_url("**/menu.html")


def test_sifreler_farkli(page):
    uye_ol(page, sifre2="baska1234")
    expect(page.get_by_role("alert")).to_have_text("Şifreler aynı değil.")


def test_ayni_eposta_ikinci_kez(page):
    uye_ol(page)
    page.wait_for_url("**/menu.html")
    uye_ol(page, eposta="ALI@ornek.com", ad="Ali Başka")
    expect(page.get_by_role("alert")).to_have_text("Bu e-posta ile zaten bir hesap var.")
