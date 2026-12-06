from playwright.sync_api import expect


def test_ana_sayfadan_kayit(page):
    page.goto("/")
    page.get_by_role("link", name="ücretsiz kayıt ol").click()
    expect(page.get_by_role("heading", name="Kayıt ol")).to_be_visible()


def test_ana_sayfadan_giris(page):
    page.goto("/")
    page.get_by_role("navigation").get_by_role("link", name="Giriş yap").click()
    expect(page.get_by_role("heading", name="Giriş yap")).to_be_visible()


def test_ana_sayfadan_iletisim(page):
    # Bilinen hata 4: ana sayfanın menüsündeki "İletişim" bağlantısı iletisim.htm'e gidiyor (404)
    page.goto("/")
    page.get_by_role("link", name="İletişim").click()
    expect(page.get_by_role("heading", name="İletişim")).to_be_visible()


def test_logo_ana_sayfaya_doner(page):
    page.goto("/kayit.html")
    page.get_by_role("link", name="Görev Panosu").click()
    expect(page.get_by_role("heading", name="Görevlerini tek yerde topla")).to_be_visible()
