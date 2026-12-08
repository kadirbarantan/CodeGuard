from playwright.sync_api import expect


def doldur(page, ad="Ayşe", eposta="ayse@ornek.com", mesaj="Merhaba"):
    page.goto("/iletisim.html")
    page.get_by_label("Ad *").fill(ad)
    page.get_by_label("E-posta *").fill(eposta)
    page.get_by_label("Konu").select_option(label="Öneri")
    page.get_by_label("Mesaj *").fill(mesaj)
    page.get_by_role("button", name="Gönder").click()


def test_mesaj_gonderilir(page):
    """Akış: İletişim formu gönderme"""
    doldur(page)
    expect(page.get_by_role("status")).to_have_text("Teşekkürler, mesajın alındı.")


def test_bos_ad_reddedilir(page):
    """Akış: İletişim formu gönderme"""
    doldur(page, ad="")
    expect(page.get_by_role("alert")).to_have_text("Ad boş olamaz.")


def test_bos_mesaj_reddedilir(page):
    """Akış: İletişim formu gönderme

    "Mesaj *" yıldızlı (zorunlu) alan; boş mesaj gönderilmemeli.
    """
    doldur(page, mesaj="")
    expect(page.get_by_role("alert")).not_to_have_text("")
    expect(page.get_by_role("status")).to_have_text("")


def test_karakter_sayaci(page):
    """Akış: İletişim formu gönderme"""
    page.goto("/iletisim.html")
    page.get_by_label("Mesaj *").fill("Merhaba")
    expect(page.get_by_text("/ 500")).to_have_text("7 / 500")
