from playwright.sync_api import expect


def test_ana_sayfadan_kayit(page):
    """Akış: Sayfalar arası gezinme"""
    page.goto("/")
    page.get_by_role("link", name="ücretsiz kayıt ol").click()
    expect(page.get_by_role("heading", name="Kayıt ol")).to_be_visible()


def test_menuden_kayit_ve_giris(page):
    """Akış: Sayfalar arası gezinme"""
    page.goto("/")
    page.get_by_role("navigation").get_by_role("link", name="Kayıt ol").click()
    expect(page.get_by_role("heading", name="Kayıt ol")).to_be_visible()
    page.get_by_role("navigation").get_by_role("link", name="Giriş yap").click()
    expect(page.get_by_role("heading", name="Giriş yap")).to_be_visible()


def test_ana_sayfadan_iletisim(page):
    """Akış: Sayfalar arası gezinme"""
    page.goto("/")
    page.get_by_role("navigation").get_by_role("link", name="İletişim").click()
    expect(page.get_by_role("heading", name="İletişim")).to_be_visible()


def test_girissiz_gorevlerim_girise_yonlendirir(page):
    """Akış: Sayfalar arası gezinme"""
    page.goto("/")
    page.get_by_role("navigation").get_by_role("link", name="Görevlerim").click()
    expect(page.get_by_role("heading", name="Giriş yap")).to_be_visible()


def test_logo_ana_sayfaya_doner(page):
    """Akış: Sayfalar arası gezinme"""
    page.goto("/kayit.html")
    page.get_by_role("link", name="Görev Panosu").click()
    expect(page.get_by_role("heading", name="Görevlerini tek yerde topla")).to_be_visible()
