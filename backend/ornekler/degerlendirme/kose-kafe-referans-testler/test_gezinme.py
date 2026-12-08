import re

import pytest
from playwright.sync_api import expect


@pytest.mark.parametrize("ad, adres", [("Menü", "menu.html"), ("Rezervasyon", "rezervasyon.html"),
                                       ("Giriş yap", "giris.html"), ("Üye ol", "uye-ol.html")])
def test_ana_menu_baglantilari(page, ad, adres):
    page.goto("/")
    page.get_by_role("navigation", name="Ana menü").get_by_role("link", name=ad, exact=True).click()
    expect(page).to_have_url(re.compile(rf".*/{re.escape(adres)}$"))
    expect(page.get_by_role("heading", level=1)).to_be_visible()
