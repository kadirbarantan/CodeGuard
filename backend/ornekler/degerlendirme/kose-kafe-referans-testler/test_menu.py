from playwright.sync_api import expect


def fiyatlar(page):
    return [int(m.split()[0]) for m in page.locator("#urunler .fiyat").all_inner_texts()]


def test_menu_yedi_urun(page):
    page.goto("/menu.html")
    expect(page.get_by_role("list", name="Ürünler").get_by_role("listitem")).to_have_count(7)


def test_sepete_ekleme_bilgisi(page):
    page.goto("/menu.html")
    page.get_by_role("button", name="Latte sepete ekle").click()
    page.get_by_role("button", name="Latte sepete ekle").click()
    expect(page.get_by_role("status")).to_have_text("Sepette 2 ürün var.")


def test_fiyat_artan_siralama(page):
    page.goto("/menu.html")
    page.get_by_label("Sırala").select_option(label="Fiyat (artan)")
    f = fiyatlar(page)
    assert f == sorted(f), f


def test_fiyat_azalan_siralama(page):
    page.goto("/menu.html")
    page.get_by_label("Sırala").select_option(label="Fiyat (azalan)")
    f = fiyatlar(page)
    assert f == sorted(f, reverse=True), f


def test_ada_gore_siralama(page):
    page.goto("/menu.html")
    page.get_by_label("Sırala").select_option(label="Ada göre (A–Z)")
    expect(page.locator("#urunler li span:first-child").first).to_have_text("Brownie")
