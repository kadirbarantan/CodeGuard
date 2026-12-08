import re

from playwright.sync_api import expect

from conftest import gorev_ekle


def test_girissiz_giris_sayfasina_yonlendirir(page):
    page.goto("/gorevler.html")
    page.wait_for_url("**/giris.html")


def test_gorev_eklenir(girisli):
    gorev_ekle(girisli, "Rapor yaz", "Yüksek")
    satir = girisli.locator("#gorev-listesi li")
    expect(satir).to_have_count(1)
    expect(satir).to_contain_text("Rapor yaz")
    expect(satir).to_contain_text("Yüksek")
    expect(girisli.get_by_label("Görev başlığı")).to_have_value("")


def test_bos_baslik_reddedilir(girisli):
    gorev_ekle(girisli, "   ")
    expect(girisli.get_by_role("alert")).to_have_text("Görev başlığı boş olamaz.")
    expect(girisli.locator("#gorev-listesi li")).to_have_count(0)


def test_kalan_sayisi_yalnizca_tamamlanmamislari_sayar(girisli):
    # Bilinen hata 2: "N görev kaldı" tamamlanan görevleri de sayıyor (1 yerine 2)
    gorev_ekle(girisli, "Rapor yaz")
    gorev_ekle(girisli, "Fatura öde")
    girisli.get_by_label("Rapor yaz tamamlandı").check()
    expect(girisli.locator("#kalan")).to_have_text("1 görev kaldı")


def test_tamamlanan_filtresi_yalnizca_tamamlananlari_gosterir(girisli):
    # Bilinen hata 3: "Tamamlanan" filtresi tamamlanmamış görevleri gösteriyor
    gorev_ekle(girisli, "Rapor yaz")
    gorev_ekle(girisli, "Fatura öde")
    girisli.get_by_label("Rapor yaz tamamlandı").check()
    girisli.get_by_role("button", name="Tamamlanan").click()
    satirlar = girisli.locator("#gorev-listesi li")
    expect(satirlar).to_have_count(1)
    expect(satirlar).to_contain_text("Rapor yaz")


def test_aktif_filtresi(girisli):
    gorev_ekle(girisli, "Rapor yaz")
    gorev_ekle(girisli, "Fatura öde")
    girisli.get_by_label("Rapor yaz tamamlandı").check()
    girisli.get_by_role("button", name="Aktif").click()
    satirlar = girisli.locator("#gorev-listesi li")
    expect(satirlar).to_have_count(1)
    expect(satirlar).to_contain_text("Fatura öde")
    expect(girisli.get_by_role("button", name="Aktif")).to_have_attribute("aria-pressed", "true")


def test_gorev_silinir(girisli):
    gorev_ekle(girisli, "Rapor yaz")
    gorev_ekle(girisli, "Fatura öde")
    girisli.get_by_role("button", name="Rapor yaz görevini sil").click()
    expect(girisli.locator("#gorev-listesi li")).to_have_count(1)
    expect(girisli.locator("#gorev-listesi")).not_to_contain_text("Rapor yaz")


def test_hepsi_tamamlaninca(girisli):
    gorev_ekle(girisli, "Rapor yaz")
    girisli.get_by_label("Rapor yaz tamamlandı").check()
    expect(girisli.locator("#gorev-listesi li")).to_have_class(re.compile("tamam"))


def test_cikis_yap(girisli):
    girisli.get_by_role("button", name="Çıkış yap").click()
    girisli.wait_for_url("**/index.html")
    girisli.goto("/gorevler.html")
    girisli.wait_for_url("**/giris.html")
