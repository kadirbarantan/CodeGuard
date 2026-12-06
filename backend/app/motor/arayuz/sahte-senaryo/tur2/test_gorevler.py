from playwright.sync_api import expect

from conftest import gorev_ekle


def test_gorev_eklenir(girisli):
    """Akış: Görev ekleme ve silme"""
    gorev_ekle(girisli, "Rapor yaz", "Yüksek")
    satir = girisli.get_by_role("listitem").filter(has_text="Rapor yaz")
    expect(satir).to_have_count(1)
    expect(satir).to_contain_text("Yüksek")


def test_bos_baslik_reddedilir(girisli):
    """Akış: Görev ekleme ve silme"""
    gorev_ekle(girisli, "   ")
    expect(girisli.get_by_role("alert")).to_have_text("Görev başlığı boş olamaz.")


def test_gorev_silinir(girisli):
    """Akış: Görev ekleme ve silme"""
    gorev_ekle(girisli, "Rapor yaz")
    gorev_ekle(girisli, "Fatura öde")
    girisli.get_by_role("button", name="Rapor yaz görevini sil").click()
    expect(girisli.get_by_role("main")).not_to_contain_text("Rapor yaz")


def test_kalan_sayisi_tamamlananlari_saymaz(girisli):
    """Akış: Görev tamamlama"""
    gorev_ekle(girisli, "Rapor yaz")
    gorev_ekle(girisli, "Fatura öde")
    girisli.get_by_label("Rapor yaz tamamlandı").check()
    expect(girisli.get_by_text("görev kaldı")).to_have_text("1 görev kaldı")


def test_aktif_filtresi(girisli):
    """Akış: Görevleri filtreleme"""
    gorev_ekle(girisli, "Rapor yaz")
    gorev_ekle(girisli, "Fatura öde")
    girisli.get_by_label("Rapor yaz tamamlandı").check()
    girisli.get_by_role("button", name="Aktif").click()
    expect(girisli.locator("#gorev-listesi li")).to_have_count(1)
    expect(girisli.locator("#gorev-listesi")).to_contain_text("Fatura öde")


def test_tamamlanan_filtresi(girisli):
    """Akış: Görevleri filtreleme"""
    gorev_ekle(girisli, "Rapor yaz")
    gorev_ekle(girisli, "Fatura öde")
    girisli.get_by_label("Rapor yaz tamamlandı").check()
    girisli.get_by_role("button", name="Tamamlanan").click()
    expect(girisli.locator("#gorev-listesi li")).to_have_count(1)
    expect(girisli.locator("#gorev-listesi")).to_contain_text("Rapor yaz")


def test_tumu_filtresi(girisli):
    """Akış: Görevleri filtreleme"""
    gorev_ekle(girisli, "Rapor yaz")
    gorev_ekle(girisli, "Fatura öde")
    girisli.get_by_label("Rapor yaz tamamlandı").check()
    girisli.get_by_role("button", name="Aktif").click()
    girisli.get_by_role("button", name="Tümü").click()
    expect(girisli.locator("#gorev-listesi li")).to_have_count(2)
