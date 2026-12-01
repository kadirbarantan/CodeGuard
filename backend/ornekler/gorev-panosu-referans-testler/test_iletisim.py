from playwright.sync_api import expect


def doldur(page, ad="Ayşe", eposta="ayse@ornek.com", mesaj="Merhaba"):
    page.goto("/iletisim.html")
    page.get_by_label("Ad *").fill(ad)
    page.get_by_label("E-posta *").fill(eposta)
    page.get_by_label("Konu").select_option(label="Öneri")
    page.get_by_label("Mesaj *").fill(mesaj)
    page.get_by_role("button", name="Gönder").click()


def test_mesaj_gonderilir(page):
    doldur(page)
    expect(page.get_by_role("status")).to_have_text("Teşekkürler, mesajın alındı.")
    expect(page.get_by_label("Mesaj *")).to_have_value("")


def test_bos_ad_reddedilir(page):
    doldur(page, ad="")
    expect(page.get_by_role("alert")).to_have_text("Ad boş olamaz.")


def test_gecersiz_eposta_reddedilir(page):
    doldur(page, eposta="ayse")
    expect(page.get_by_role("alert")).to_have_text("Geçerli bir e-posta adresi yaz.")


def test_karakter_sayaci(page):
    page.goto("/iletisim.html")
    page.get_by_label("Mesaj *").fill("Merhaba")
    expect(page.locator("#sayac")).to_have_text("7 / 500")


def test_bos_mesaj_reddedilir(page):
    # Bilinen hata 5: "Mesaj *" zorunlu, ama boş mesaj gönderiliyor ve teşekkür yazısı çıkıyor
    doldur(page, mesaj="")
    expect(page.get_by_role("alert")).not_to_have_text("")
    expect(page.get_by_role("status")).to_have_text("")
