from playwright.sync_api import expect

from conftest import gun


def rezervasyon(page, ad="Zeynep Kaya", tarih=None, kisi="2", saat="18:00"):
    page.goto("/rezervasyon.html")
    page.get_by_label("Ad soyad *").fill(ad)
    if tarih is not None:
        page.get_by_label("Tarih *").fill(tarih)
    page.get_by_label("Saat").select_option(saat)
    page.get_by_label("Kişi sayısı *").fill(kisi)
    page.get_by_role("button", name="Rezervasyon yap").click()


def test_bos_zorunlu_alan(page):
    rezervasyon(page, tarih=gun(1), ad="")
    expect(page.get_by_role("alert")).to_have_text("Ad soyad, tarih ve kişi sayısı gerekli.")


def test_tarih_bos(page):
    rezervasyon(page)
    expect(page.get_by_role("alert")).to_have_text("Ad soyad, tarih ve kişi sayısı gerekli.")


def test_dunun_tarihi_reddedilir(page):
    rezervasyon(page, tarih=gun(-1))
    expect(page.get_by_role("alert")).to_have_text("Geçmiş bir tarih seçilemez.")


def test_gecen_hafta_reddedilir(page):
    rezervasyon(page, tarih=gun(-7))
    expect(page.get_by_role("alert")).to_have_text("Geçmiş bir tarih seçilemez.")


def test_bugun_kabul(page):
    rezervasyon(page, tarih=gun(0))
    expect(page.locator("#rez-sonuc")).to_have_text(f"Rezervasyonun alındı: {gun(0)} 18:00, 2 kişi.")


def test_dokuz_kisi_reddedilir(page):
    rezervasyon(page, tarih=gun(1), kisi="9")
    expect(page.get_by_role("alert")).to_have_text("Kişi sayısı 1 ile 8 arasında olmalı.")


def test_sekiz_kisi_kabul(page):
    rezervasyon(page, tarih=gun(1), kisi="8")
    expect(page.locator("#rez-sonuc")).to_contain_text("8 kişi")


def test_sifir_kisi_reddedilir(page):
    rezervasyon(page, tarih=gun(1), kisi="0")
    expect(page.get_by_role("alert")).to_have_text("Kişi sayısı 1 ile 8 arasında olmalı.")


def test_not_sayaci(page):
    page.goto("/rezervasyon.html")
    page.get_by_label("Not").fill("Pencere kenarı")
    expect(page.locator("#rez-sayac")).to_have_text("14 / 200")
