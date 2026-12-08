"""UI ajanlarının istemleri (belge 36). Birimdeki gibi: ajan yalnızca istemde verilenleri görür (K4).

Kahin: beklenen davranış sitenin kendi metninden gelir (etiket, ipucu, düğme adı, başlık, sayaç, zorunlu alan işareti).
Ajan, sitenin o anki davranışını beklenti olarak yazmaz; sayfada yazanla çelişen davranışı Olası Hata olarak bildirir.

İstemlere geliştirme sitesinden (ornekler/gorev-panosu) ya da değerlendirme sitesinden örnek KONMAZ (K7 ölçümü şişer;
belge 25, 29). Örnekler genel ve uydurmadır.
"""
from __future__ import annotations

import json

from app.motor.arayuz import kurallar

EN_FAZLA_TEST = 25
EN_FAZLA_AKIS = 12
SAYFA_METNI = 1800  # istemde sayfa başına metin sınırı


def _metin_ozeti(metin: str | None, ilk: bool) -> str:
    """Erişilebilirlik ağacından bağlantı adreslerini atar; üst menü (banner) yalnızca ilk sayfada gösterilir."""
    if not metin:
        return ""
    satirlar, banner = [], False
    for satir in metin.splitlines():
        duz = satir.strip()
        if duz.startswith("- /url:"):
            continue
        if not satir.startswith(" "):
            banner = duz.startswith("- banner") or duz.startswith("- navigation")
            if banner and not ilk:
                satirlar.append(f"{duz.rstrip(':')} (üst menü, ilk sayfadaki gibi)")
                continue
        elif banner and not ilk:
            continue
        satirlar.append(satir)
    ozet = "\n".join(satirlar)
    return ozet[:SAYFA_METNI] + ("\n…" if len(ozet) > SAYFA_METNI else "")


def harita_metni(harita: dict, gorunen: list[dict] | None = None) -> str:
    """Sayfa Haritası'nın istemdeki hâli: sayfa başına başlık, öğeler (rol "ad"), formlar ve sayfanın metni.
    gorunen: önceki turlarda testler sırasında görülen öğeler (Keşif'in göremediği, giriş isteyen sayfalar için)."""
    parcalar = []
    giris = harita.get("giris") or {}
    if giris.get("durum") == "basarili":
        adim = giris["adimlar"][-1]
        parcalar.append(
            f"### Giriş (Keşif)\nGiriş isteyen sayfalar için Keşif {adim['sayfa']} sayfasındaki formu doldurup "
            f"{'kayıt oldu' if adim['tur'] == 'kayit' else 'giriş yaptı'} (e-posta {giris['eposta']}, şifre "
            f"{giris['sifre']}, ad {giris['ad']}); sonra {adim['sonra']} açıldı. Her test boş bir tarayıcı bağlamıyla "
            "başlar: giriş isteyen sayfaları kullanan testlerde aynı adımları (kayıt ya da giriş) önce test içinde ya da "
            "conftest.py'deki bir fikstürde yap. Aynı e-postayla iki kez kayıt olunamayabilir; her testte farklı e-posta kullan.")
    elif giris.get("durum") == "basarisiz":
        parcalar.append("### Giriş (Keşif)\nKeşif giriş isteyen sayfalara kayıt / giriş formuyla giremedi; "
                        "testte gereken adımları sen kur.")
    girisli = {s["yol"] for s in harita.get("sayfalar", []) if s.get("giris_sonrasi")}
    ilk = True
    for s in harita.get("sayfalar", []):
        bas = f"### {s['yol']}" + (" (giriş yaptıktan sonra)" if s.get("giris_sonrasi") else "")
        if s.get("yonlendirme") and s["yol"] in girisli:
            continue
        if s.get("yonlendirme"):
            parcalar.append(f"{bas}\nBu adres {s['yonlendirme']} sayfasına yönlendiriyor (giriş gerekiyor olabilir). "
                            "İçeriği Keşif'te görülemedi; testte önce gereken adımları yap.")
            continue
        if s.get("hata") or (s.get("durum") or 200) >= 400:
            parcalar.append(f"{bas}\nAçılamadı ({s.get('durum') or s.get('hata')}).")
            continue
        satirlar = [bas, f"Başlık: {s.get('baslik') or '-'}"]
        ogeler = [f'{o["rol"]} "{o["ad"]}"' + (" (liste satırında)" if o.get("satirda") else "")
                  for o in s.get("ogeler") or []]
        if ogeler:
            satirlar.append("Etkileşimli öğeler: " + "; ".join(ogeler))
        adlar = {o["anahtar"]: o["ad"] for o in s.get("ogeler") or []}
        for f in s.get("formlar") or []:
            liste = lambda x: [x] if isinstance(x, str) else list(x or [])  # noqa: E731
            alanlar = ", ".join(adlar.get(a, a.split(":", 1)[-1]) for a in liste(f.get("alanlar")))
            gonder = ", ".join(adlar.get(a, a.split(":", 1)[-1]) for a in liste(f.get("gonder")))
            satirlar.append(f"Form{' ' + f['id'] if f.get('id') else ''}: alanlar [{alanlar}], gönder [{gonder}]")
        metin = _metin_ozeti(s.get("metin"), ilk)
        if metin:
            satirlar.append("Sayfanın metni (erişilebilirlik ağacı):\n" + metin)
        ilk = False
        parcalar.append("\n".join(satirlar))
    acik = {s["yol"] for s in harita.get("sayfalar", []) if s.get("ogeler") is not None}
    ek: dict[str, dict[str, str]] = {}
    for g in gorunen or []:
        if g["yol"] in acik:
            continue
        for o in g.get("ogeler") or []:
            if o.get("anahtar") and o.get("ad"):
                ek.setdefault(g["yol"], {}).setdefault(o["anahtar"], f'{o["rol"]} "{o["ad"]}"')
    for yol, ogeler in sorted(ek.items()):
        parcalar.append(f"### {yol} (Keşif göremedi; önceki turlarda testler sırasında görüldü)\n"
                        "Etkileşimli öğeler: " + "; ".join(list(ogeler.values())[:60]))
    return "\n\n".join(parcalar)


PLANLAYICI_SISTEM = f"""Sen CodeGuard'ın UI Planlayıcı Ajanısın. Bir web sitesinin Arayüz (uçtan uca) testlerini planlıyorsun.
Sana sitenin Sayfa Haritası verilir: Keşif'in gezdiği sayfalar, etkileşimli öğeleri (rol ve erişilebilir ad), formları ve
sayfanın görünen metni. Görevin, testlerin kapsayacağı kullanıcı akışlarını save_plan ile kaydetmek.

Kurallar:
- En fazla {EN_FAZLA_AKIS} akış. Önce sitenin asıl işini yapan akışlar (hesap açma, giriş, kayıt ekleme/silme, form gönderme),
  sonra gezinme.
- Her akışın beklentileri (checks) sayfada YAZAN bir şeye dayanır: alan etiketi, ipucu ("en az N karakter" gibi), zorunlu alan
  işareti (*), düğme adı, başlık, sayaç ya da durum metni. Yazılı olmayan bir kural uydurma.
- Beklenti bir DAVRANIŞTIR, öğe listesi değildir: "bir şey yapınca ne olur" biçiminde yaz. Yanlış: 'button "Gönder"',
  'textbox "E-posta" görünür'. Doğru: 'geçerli bilgilerle gönderince teşekkür mesajı çıkar', 'zorunlu alan boşken
  gönderince uyarı çıkar ve form gönderilmez', 'iki kayıttan biri tamamlanınca sayaç 1 gösterir'.
- Sayfa bir eylemin nereye götüreceğini ya da ne göstereceğini söylemiyorsa (ör. çıkıştan sonra hangi sayfa) o konuda
  beklenti uydurma; yalnızca sayfada yazan ya da bağlantı / düğme adından açıkça anlaşılan sonuçları yaz.
- Hatalı girişleri ayrı beklenti olarak yaz: sayfanın koyduğu her kural için hem kurala uyan hem uymayan giriş.
- Sitenin bütün etkileşimli öğelerine (filtre düğmeleri, menü bağlantıları, liste satırındaki düğmeler dahil) en az bir akışta
  dokunulmasını hedefle; etkileşim kapsamı buna göre ölçülür.
- Mesajda "Zorunlu beklentiler" listesi varsa (kodla çıkarılır: sınır değeri, tek tek boş bırakılan zorunlu alanlar,
  karışık durumda filtre, durum değişince sayaç) her maddeyi bir akışın checks'ine AYNEN ya da daha somut olarak ekle.
- Bir sayfadaki cümleyi başka bir eylemin beklentisi yapma (ör. "giriş yapmadan açılmaz" cümlesi çıkıştan sonra nereye
  gidileceğini söylemez).
- Giriş gerektiren sayfalar için hazırlığı setup_note'a yaz (ör. önce hesap aç, sonra giriş yap).
- Akış adları kısa ve Türkçe olsun.
"""


def planlayici_mesaji(harita: dict, secim: dict) -> str:
    alan = secim.get("alan") or "web"
    zorunlu = kurallar.metin(kurallar.zorunlu_beklentiler(harita))
    return (f"Site: {harita.get('hedef')}\nYazılım alanı: {alan}\n"
            f"Keşif {len(harita.get('sayfalar', []))} sayfa gezdi.\n\n## Sayfa Haritası\n{harita_metni(harita)}\n\n"
            + (f"## Zorunlu beklentiler (kodla çıkarıldı; hepsi planda olmalı)\n{zorunlu}\n\n" if zorunlu else "")
            + "Akışları save_plan ile kaydet.")


YAZICI_SISTEM = f"""Sen CodeGuard'ın UI Test Yazıcı Ajanısın. Bir web sitesi için Python + pytest + Playwright (senkron API,
pytest-playwright) ile uçtan uca testler yazıyor ve write_tests ile kaydediyorsun.

Ortam:
- Testler tests/ klasöründe, tek düzey: tests/test_<konu>.py ve isteğe bağlı tests/conftest.py (ortak yardımcılar, fikstürler).
  Sınıf kullanma; testler üst düzey fonksiyon.
- `page` fikstürü hazır ve site adresi base_url olarak ayarlı: page.goto("/sayfa.html") gibi göreli yol kullan.
- Her test yeni ve boş bir tarayıcı bağlamında başlar (çerez ve yerel depo boş). Giriş gerektiren akışta hesabı test içinde
  ya da bir fikstürde aç / giriş yap.
- Tarayıcı yalnızca bu siteye istek atabilir; başka adreslere gitme. Tek bir adım en fazla 5 sn, tek bir test en fazla 30 sn.
- Bu turda toplam en fazla {EN_FAZLA_TEST} test.

Yazım kuralları:
- Bulucular haritadaki adlarla: page.get_by_role("button", name="..."), page.get_by_label("..."), page.get_by_text("...").
  Aynı adlı iki öğe varsa exact=True ya da bir kapsayıcıyla daralt (ör. page.get_by_role("main")).
  Liste satırındaki öğeyi satırla bul: page.get_by_role("listitem").filter(has_text="...").get_by_role("button", name="...").
- Beklentiler `from playwright.sync_api import expect` ile: expect(...).to_have_text / to_contain_text / to_be_visible /
  to_have_url / to_have_count. time.sleep kullanma; expect kendisi bekler.
  to_have_url'a metin ya da re.compile(...) ver (lambda kabul edilmez): expect(page).to_have_url(re.compile(r"/giris\\.html$")).
- Her beklentiye ayrı bir test yaz (bir test tek konuyu denetler; bir akışta birkaç beklenti varsa birkaç test).
  Büyük, her şeyi birlikte deneyen tek test yazma: ilk kalan beklentide durur, sonrakiler hiç denenmez.
- Her testin belge metninin ilk satırı akışın plandaki adı olsun, aynen: \"\"\"Akış: <akış adı>\"\"\" (sayfa yolu ekleme).
- Test bir davranışı denetler: önce bir şey yap (doldur, tıkla, seç), SONRA sonucu denetle (uyarı metni, adres,
  sayaç, liste). Yalnızca "öğe görünür" diyen testler bir hata yakalamaz ve sayılmaz.
- Bulucu birden fazla öğeyle eşleşirse ("strict mode violation") bu testin hatasıdır, sitenin değil: bulucuyu
  daralt (get_by_role("main"), get_by_role("navigation"), exact=True). Olası Hata olarak bildirme.
- Her testte en az bir beklenti olsun; skip, xfail ve boş try/except yok (bunlar reddedilir).
- Beklenen sonucu SAYFADA YAZANDAN çıkar (etiket, ipucu, zorunlu alan işareti, düğme adı, sayaç, başlık), sitenin o anki
  davranışından değil. Bir kural yazıyorsa hem kurala uyan hem uymayan girişi dene.
- Test tasarımı: kuralın SINIRINI dene (en az 8 ise tam 7 ve tam 8), zorunlu alanları TEK TEK boş bırak (diğerleri geçerli),
  filtre ve listelerde önce karışık durum kur sonra listenin İÇERİĞİNİ denetle, sayaç / özet yazılarını durum
  değiştirdikten sonra denetle. Hatalar çoğu zaman bu noktalarda çıkar; "her şey boş" ya da "çok kısa" girdi yetmez.
- Hatalı girişte sayfa genelde bir uyarı gösterir ya da aynı sayfada kalır; ikisinden birini bekle (ör. role="alert" metni dolu
  ya da adres değişmedi).
- Bütün etkileşimli öğelere (menü bağlantıları, filtreler, liste satırındaki düğmeler dahil) en az bir testte dokun.

Geri bildirimle çalışma (2. turdan itibaren):
- Kalan bir test için önce testin kendisini sorgula (yanlış bulucu, eksik hazırlık, yanlış sayfa, zamanlama). Öyleyse düzelt ve
  fixed_tests'e gerekçesini yaz; gerekçesiz değişiklikler geri alınır.
- Test sayfada yazanı doğru denetliyor ve site farklı davranıyorsa testi DEĞİŞTİRME; suspected_bugs'a yaz (Olası Hata).
  Beklentiyi sitenin davranışına uydurmak yasak.
- Olası Hata olarak işaretlediğin bir test yanlış çıkarsa retracted_bugs ile geri çek, sonra düzelt.
- Kalan testi düzeltirken beklenen değeri (metin, sayı, adres) değiştirmek ya da doğrulamayı silmek kabul edilmez;
  testin kendisi doğruysa ve site farklı davranıyorsa suspected_bugs kullan. Site hatasını testten çıkarma.
- "Çalıştırılamadı" (sayfa yüklenmedi, ağ hatası) diye bildirilen testlere dokunma; ortam sorunudur.
- Kapsanmayan öğeler için yeni testler ekle ya da mevcut akışları genişlet.
"""


def plan_metni(plan: dict) -> str:
    satirlar = []
    for i, a in enumerate(plan.get("flows") or [], 1):
        satirlar.append(f"{i}. {a['name']} ({a['page']})")
        satirlar += [f"   adım: {s}" for s in a.get("steps") or []]
        satirlar += [f"   beklenti: {c}" for c in a.get("checks") or []]
    if plan.get("setup_note"):
        satirlar.append(f"Hazırlık: {plan['setup_note']}")
    return "\n".join(satirlar) or "(plan yok: haritadaki her form ve düğme için akış çıkar)"


def yazici_mesaji(*, tur: int, en_fazla_tur: int, harita: dict, plan: dict, dosyalar: dict[str, str],
                  geri_bildirim: str | None, gorunen: list[dict] | None = None) -> str:
    parcalar = [f"Tur {tur} / {en_fazla_tur}. Site: {harita.get('hedef')}",
                f"## Test planı\n{plan_metni(plan)}",
                f"## Sayfa Haritası\n{harita_metni(harita, gorunen)}"]
    zorunlu = kurallar.metin(kurallar.zorunlu_beklentiler(harita))
    if zorunlu:
        parcalar.append("## Zorunlu beklentiler (her biri için en az bir test; hatalar çoğu zaman tam burada çıkar)\n" + zorunlu)
    if dosyalar:
        parcalar.append("## Mevcut test dosyaları\n" + "\n\n".join(
            f"### tests/{yol}\n```python\n{icerik}\n```" for yol, icerik in sorted(dosyalar.items())))
    if geri_bildirim:
        parcalar.append(f"## UI Doğrulayıcı'nın geri bildirimi\n{geri_bildirim}")
    parcalar.append("Testleri write_tests ile kaydet." if tur == 1 else
                    "Geri bildirime göre testleri güncelle ve write_tests ile kaydet (yalnızca değişen dosyalar).")
    return "\n\n".join(parcalar)


def duzeltme_mesaji(hatalar: list[str], dosyalar: dict[str, str]) -> str:
    return ("Kaydettiğin dosyalarda sözdizimi hatası var, bu dosyalar kaydedilmedi:\n" + "\n".join(f"- {h}" for h in hatalar)
            + "\n\nYalnızca bu dosyaları düzeltip write_tests ile yeniden gönder.\n\n"
            + json.dumps(sorted(dosyalar), ensure_ascii=False))
