import re

from playwright.sync_api import expect

from conftest import sepete_ekle


def test_girissiz_sepet_giris_sayfasina_yonlendirir(page):
    page.goto("/sepet.html")
    page.wait_for_url("**/giris.html")


def test_ara_toplam_ve_teslimat_ucreti(girisli):
    sepete_ekle(girisli, "Latte", "Espresso")
    expect(girisli.locator("#ara-toplam")).to_have_text("120 TL")
    expect(girisli.locator("#teslimat")).to_have_text("25 TL")
    expect(girisli.locator("#toplam")).to_have_text("145 TL")


def test_adet_artir_ve_azalt(girisli):
    sepete_ekle(girisli, "Latte")
    girisli.get_by_role("button", name="Latte artır").click()
    expect(girisli.locator("#ara-toplam")).to_have_text("150 TL")
    girisli.get_by_role("button", name="Latte azalt").click()
    girisli.get_by_role("button", name="Latte azalt").click()
    expect(girisli.get_by_role("list", name="Sepetteki ürünler").get_by_role("listitem")).to_have_count(0)
    expect(girisli.locator("#ara-toplam")).to_have_text("0 TL")


def test_gecersiz_kupon(girisli):
    sepete_ekle(girisli, "Latte")
    girisli.get_by_label("Kupon kodu").fill("BEDAVA")
    girisli.get_by_role("button", name="Kuponu uygula").click()
    expect(girisli.get_by_role("alert")).to_have_text("Geçersiz kupon kodu.")


def test_kupon_yuzde_on_indirim(girisli):
    sepete_ekle(girisli, "Latte", "Latte")  # ara toplam 150 TL → %10 = 15 TL
    girisli.get_by_label("Kupon kodu").fill("KAHVE10")
    girisli.get_by_role("button", name="Kuponu uygula").click()
    expect(girisli.locator("#indirim")).to_have_text("15 TL")
    expect(girisli.locator("#toplam")).to_have_text("160 TL")


def test_tam_200_tl_teslimat_ucretsiz(girisli):
    sepete_ekle(girisli, "Cheesecake", "Brownie")  # 110 + 90 = 200 TL
    expect(girisli.locator("#ara-toplam")).to_have_text("200 TL")
    expect(girisli.locator("#teslimat")).to_have_text("0 TL")


def test_200_tl_ustu_teslimat_ucretsiz(girisli):
    sepete_ekle(girisli, "Cheesecake", "Cheesecake")
    expect(girisli.locator("#teslimat")).to_have_text("0 TL")
    expect(girisli.locator("#toplam")).to_have_text("220 TL")


def test_siparis_tamamlama(girisli):
    sepete_ekle(girisli, "Latte", "Espresso")
    girisli.get_by_role("button", name="Siparişi tamamla").click()
    expect(girisli.locator("#siparis-sonuc")).to_have_text("Siparişin alındı. Toplam: 145 TL")
    expect(girisli.get_by_role("list", name="Sepetteki ürünler").get_by_role("listitem")).to_have_count(0)


def test_bos_sepette_siparis_verilemez(girisli):
    girisli.goto("/sepet.html")
    girisli.get_by_role("button", name="Siparişi tamamla").click()
    expect(girisli.locator("#siparis-sonuc")).to_have_text("Sepetin boş; sipariş verilemez.")


def test_cikis_sonrasi_sepet_acilmaz(girisli):
    girisli.goto("/sepet.html")
    girisli.get_by_role("button", name="Çıkış yap").click()
    girisli.wait_for_url(re.compile(r".*/index\.html$"))
    girisli.goto("/sepet.html")
    girisli.wait_for_url("**/giris.html")
