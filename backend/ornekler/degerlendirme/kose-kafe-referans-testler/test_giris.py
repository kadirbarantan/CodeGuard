from playwright.sync_api import expect

from conftest import uye_ol


def giris_yap(page, eposta, sifre):
    page.goto("/giris.html")
    page.get_by_label("E-posta").fill(eposta)
    page.get_by_label("Şifre").fill(sifre)
    page.get_by_role("button", name="Giriş yap").click()


def test_bos_alanlar(page):
    giris_yap(page, "", "")
    expect(page.get_by_role("alert")).to_have_text("E-posta ve şifre gerekli.")


def test_yanlis_sifre(page):
    uye_ol(page)
    page.wait_for_url("**/menu.html")
    giris_yap(page, "ali@ornek.com", "yanlis1234")
    expect(page.get_by_role("alert")).to_have_text("E-posta ya da şifre hatalı.")


def test_buyuk_harfli_eposta_ile_giris(page):
    uye_ol(page)
    page.wait_for_url("**/menu.html")
    page.evaluate("localStorage.removeItem('kk_oturum')")
    giris_yap(page, "ALI@Ornek.com", "gizli1234")
    page.wait_for_url("**/sepet.html")
