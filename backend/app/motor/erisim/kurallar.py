"""Erişilebilirlik raporu için sabit bilgiler: denetlenen WCAG 2.2 AA ölçütleri, engel grupları, axe-core kurallarının
Türkçe başlık / açıklama / önerisi (belge 53). Tabloda olmayan kurallarda axe'ın kendi (İngilizce) metni kullanılır."""

# Denetlenen başarı ölçütleri (frontend mock/erisimReport.js ile aynı liste ve adlar)
OLCUTLER = [
    ("1.1.1", "Metin dışı içerik", "A"), ("1.2.2", "Altyazılar (kayıtlı)", "A"),
    ("1.3.1", "Bilgi ve ilişkiler", "A"), ("1.3.4", "Ekran yönü", "AA"), ("1.4.1", "Rengin kullanımı", "A"),
    ("1.4.3", "Kontrast (asgari)", "AA"), ("1.4.4", "Metni yeniden boyutlandırma", "AA"),
    ("1.4.10", "Yeniden akış", "AA"), ("1.4.11", "Metin dışı kontrast", "AA"), ("1.4.12", "Metin aralığı", "AA"),
    ("2.1.1", "Klavye", "A"), ("2.1.2", "Klavye tuzağı olmaması", "A"), ("2.2.2", "Duraklat, durdur, gizle", "A"),
    ("2.4.1", "Blokları atlama", "A"), ("2.4.2", "Sayfa başlığı", "A"), ("2.4.3", "Odak sırası", "A"),
    ("2.4.4", "Bağlantı amacı (bağlam içinde)", "A"), ("2.4.6", "Başlıklar ve etiketler", "AA"),
    ("2.4.7", "Odak görünürlüğü", "AA"), ("2.5.8", "Hedef boyutu (asgari)", "AA"), ("3.1.1", "Sayfanın dili", "A"),
    ("3.2.2", "Girdi sırasında", "A"), ("3.3.1", "Hatanın belirtilmesi", "A"),
    ("3.3.2", "Etiketler veya talimatlar", "A"), ("3.3.3", "Hata önerisi", "AA"),
    ("3.3.8", "Erişilebilir kimlik doğrulama (asgari)", "AA"), ("4.1.2", "Ad, rol, değer", "A"),
    ("4.1.3", "Durum mesajları", "AA"),
]
OLCUT_ADI = {no: ad for no, ad, _ in OLCUTLER}

# Ölçüt → en çok etkilenen engel grubu (frontend config/testStratejileri.js → ENGEL_GRUPLARI)
GRUP = {
    "1.1.1": "gorme", "1.2.2": "isitme", "1.3.1": "gorme", "1.3.4": "hareket", "1.4.1": "azgorme",
    "1.4.3": "azgorme", "1.4.4": "azgorme", "1.4.10": "azgorme", "1.4.11": "azgorme", "1.4.12": "azgorme",
    "2.1.1": "hareket", "2.1.2": "hareket", "2.2.2": "bilissel", "2.4.1": "hareket", "2.4.2": "gorme",
    "2.4.3": "hareket", "2.4.4": "gorme", "2.4.6": "bilissel", "2.4.7": "hareket", "2.5.8": "hareket",
    "3.1.1": "gorme", "3.2.2": "bilissel", "3.3.1": "bilissel", "3.3.2": "bilissel", "3.3.3": "bilissel",
    "3.3.8": "bilissel", "4.1.2": "gorme", "4.1.3": "gorme",
}

ONEM = {"critical": "kritik", "serious": "ciddi", "moderate": "orta", "minor": "dusuk", None: "orta"}
ONEM_SIRASI = {"kritik": 0, "ciddi": 1, "orta": 2, "dusuk": 3}

# axe-core kuralı → (başlık, açıklama, öneri)
AXE_KURALLARI = {
    "image-alt": ("Görselde alternatif metin yok",
                  "Ekran okuyucu görseli tanıtamıyor; görme engelli kullanıcı görselin ne anlattığını bilemez.",
                  "Görsele içeriğini anlatan bir alt metin ekle (alt=\"…\"); süs amaçlıysa alt=\"\" yaz."),
    "input-image-alt": ("Görsel düğmede alternatif metin yok", "Görsel düğmenin ne yaptığı ekran okuyucuya söylenmiyor.",
                        "input type=\"image\" öğesine düğmenin işini anlatan alt metin ekle."),
    "role-img-alt": ("Görsel rolündeki öğenin adı yok", "role=\"img\" verilmiş öğe ekran okuyucuya adsız okunuyor.",
                     "aria-label ya da aria-labelledby ile kısa bir ad ver."),
    "svg-img-alt": ("SVG görselin adı yok", "role=\"img\" olan SVG ekran okuyucuya adsız okunuyor.",
                    "SVG'ye <title> ya da aria-label ekle."),
    "button-name": ("Düğmenin erişilebilir adı yok",
                    "Düğmede okunabilir metin ya da etiket yok; ekran okuyucu yalnızca \"düğme\" diyor, ne yaptığı anlaşılmıyor.",
                    "Düğmeye görünür bir metin ya da aria-label ekle (ör. aria-label=\"Ara\")."),
    "link-name": ("Bağlantının erişilebilir adı yok", "Bağlantının nereye götürdüğü ekran okuyucuya söylenmiyor.",
                  "Bağlantıya anlamlı bir metin ya da aria-label ekle."),
    "color-contrast": ("Metin kontrastı yetersiz",
                       "Metin ile arka plan arasındaki kontrast WCAG'nin istediği orandan düşük; az gören ve parlak ışıkta "
                       "bakan kullanıcılar metni okumakta zorlanır.",
                       "Metni koyulaştır ya da arka planı değiştir: normal metinde en az 4,5:1, büyük metinde 3:1."),
    "html-has-lang": ("Sayfanın dili belirtilmemiş",
                      "<html> öğesinde lang yok; ekran okuyucu metni yanlış dilin kurallarıyla, anlaşılmaz biçimde okuyabilir.",
                      "<html lang=\"tr\"> yaz."),
    "html-lang-valid": ("Sayfa dili geçersiz", "lang değeri geçerli bir dil kodu değil.", "Geçerli bir kod kullan (ör. lang=\"tr\")."),
    "valid-lang": ("Öğenin dili geçersiz", "lang değeri geçerli bir dil kodu değil.", "Geçerli bir dil kodu kullan."),
    "document-title": ("Sayfa başlığı yok", "Sekmede ve ekran okuyucuda sayfanın adı duyurulmuyor.",
                       "<title> içine sayfayı anlatan bir başlık yaz."),
    "label": ("Form alanının etiketi yok",
              "Alan bir <label> ile bağlanmamış; ekran okuyucu alana gelince ne girileceğini söylemiyor.",
              "<label for=\"alan-id\"> ekle ya da alanı etiketin içine al; görünür etiket yoksa aria-label kullan."),
    "select-name": ("Seçim kutusunun etiketi yok", "Seçim kutusunun ne için olduğu ekran okuyucuya söylenmiyor.",
                    "<label for> ile bağla ya da aria-label ekle."),
    "frame-title": ("Çerçevenin başlığı yok", "iframe'in içeriği ekran okuyucuya tanıtılmıyor.", "iframe'e title ekle."),
    "aria-hidden-focus": ("Gizli öğe klavyeyle odaklanabiliyor",
                          "aria-hidden=\"true\" içinde odaklanabilir öğe var; klavye kullanıcısı görünmeyen bir yere düşüyor.",
                          "Gizli bölümdeki öğeleri tabindex=\"-1\" yap ya da aria-hidden'ı kaldır."),
    "aria-required-attr": ("ARIA rolünün zorunlu özelliği eksik", "Rol eksik bilgiyle okunuyor.", "Rolün istediği aria-* özelliklerini ekle."),
    "aria-valid-attr-value": ("ARIA özelliğinin değeri geçersiz", "Ekran okuyucu yanlış durum bildiriyor.", "aria-* değerini düzelt."),
    "aria-allowed-attr": ("Role uymayan ARIA özelliği", "Öğede rolüne uymayan aria-* özelliği var.", "Uymayan özelliği kaldır."),
    "aria-roles": ("Geçersiz ARIA rolü", "role değeri tanınmıyor.", "Geçerli bir rol kullan ya da kaldır."),
    "list": ("Liste yapısı bozuk", "<ul>/<ol> içinde <li> olmayan öğeler var; ekran okuyucu öğe sayısını yanlış söyler.",
             "Listenin doğrudan çocuklarını <li> yap."),
    "listitem": ("Liste öğesi liste dışında", "<li> bir <ul>/<ol> içinde değil.", "<li>'yi bir listenin içine al."),
    "target-size": ("Tıklama hedefi çok küçük",
                    "Hedef 24×24 px'ten küçük ve yakınında yeterli boşluk yok; el titremesi olan kullanıcı yanlış öğeye basabilir.",
                    "Hedefi en az 24×24 px yap ya da çevresinde boşluk bırak."),
    "nested-interactive": ("İç içe etkileşimli öğe", "Bir düğmenin ya da bağlantının içinde başka bir etkileşimli öğe var.",
                           "Etkileşimli öğeleri ayır."),
    "meta-viewport": ("Yakınlaştırma engellenmiş", "Sayfa yakınlaştırmayı kapatıyor (user-scalable=no ya da maximum-scale).",
                      "viewport ayarından yakınlaştırma sınırını kaldır."),
    "link-in-text-block": ("Bağlantı yalnızca renkle ayırt ediliyor",
                           "Metin içindeki bağlantı çevresindeki metinden yalnızca renkle ayrılıyor.",
                           "Bağlantının altını çiz ya da başka bir görsel işaret ekle."),
    "video-caption": ("Videoda altyazı yok", "Video altyazısız; işitme engelli kullanıcı konuşmaları takip edemez.",
                      "<video> içine <track kind=\"captions\" …> ekle."),
    "duplicate-id-aria": ("ARIA'da kullanılan kimlik tekrar ediyor", "Etiket yanlış öğeye bağlanabilir.", "id değerlerini tekil yap."),
    "autocomplete-valid": ("autocomplete değeri geçersiz", "Tarayıcı ve yardımcı araçlar alanı tanıyamıyor.",
                           "Geçerli bir autocomplete değeri kullan (ör. email, name)."),
    "scrollable-region-focusable": ("Kaydırılan alan klavyeyle kaydırılamıyor",
                                    "Kaydırma çubuğu olan bölüme klavyeyle odaklanılamıyor.",
                                    "Bölüme tabindex=\"0\" ve bir ad ver."),
}


def olcut(etiketler: list[str]) -> str | None:
    """axe etiketlerinden WCAG ölçüt numarası: "wcag143" → "1.4.3", "wcag1410" → "1.4.10"."""
    for e in etiketler:
        if e.startswith("wcag") and e[4:].isdigit() and len(e[4:]) >= 3:
            d = e[4:]
            return f"{d[0]}.{d[1]}.{d[2:]}"
    return None
