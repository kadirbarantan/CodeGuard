from playwright.sync_api import expect

from conftest import kayit_ol


def giris_yap(page, eposta, sifre):
    page.goto("/giris.html")
    page.get_by_label("E-posta").fill(eposta)
    page.get_by_label("Şifre").fill(sifre)
    page.get_by_role("button", name="Giriş yap").click()


def test_bos_alanlar_reddedilir(page):
    """Akış: Giriş yapma"""
    giris_yap(page, "", "")
    expect(page.get_by_role("alert")).to_have_text("E-posta ve şifre gerekli.")


def test_yanlis_sifre_reddedilir(page):
    """Akış: Giriş yapma"""
    kayit_ol(page)
    page.wait_for_url("**/gorevler.html")
    giris_yap(page, "ayse@ornek.com", "yanlis1234")
    expect(page.get_by_role("alert")).to_have_text("E-posta ya da şifre hatalı.")


def test_cikis_yapip_yeniden_giris(page):
    """Akış: Giriş yapma"""
    kayit_ol(page)
    page.wait_for_url("**/gorevler.html")
    page.get_by_role("button", name="Çıkış yap").click()
    page.wait_for_url("**/index.html")
    giris_yap(page, "ayse@ornek.com", "gizli1234")
    expect(page.get_by_role("heading", name="Görevlerim")).to_be_visible()
