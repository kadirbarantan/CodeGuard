"""İçgörü Ajanı (K9'daki ortak düğüm; belge 28): kodu yorumlar ve testlerin ulaşamadığı yerleri açıklar.

Birim testi bittikten sonra tek bir model isteği (`save_commentary` aracı):
- Kod Yorumu: proje özeti, dosya ve birim açıklamaları, risk gerekçeleri. Güvenlik açığı ya da veri kaybı gibi ciddi
  bir sorun görürse birimin riskini yükseltebilir (K21).
- İçgörüler: testlerin ulaşamadığı her yer için nedeni ve hangi girdinin oraya ulaşacağı.

Girdi: Kod Haritası, satır numaralı kaynak (sınıra kadar), Doğrulayıcı'nın kapsanmayanlar listesi ve Olası Hatalar.
Model istenen biçimde yanıt vermezse ya da istek başarısız olursa çağıran taraf Kod Haritası'ndaki deterministik
içerikle devam eder (app/motor/rapor.py); test sonucu hiçbir durumda bu adıma bağlı değildir.
"""
from __future__ import annotations

from pathlib import Path

from app.analiz.kod_haritasi import harita_metni
from app.motor.birim import istemler
from app.motor.birim.graf import birim_coz
from app.motor.llm import Arac, LLMIstemcisi

AJAN = "İçgörü Ajanı"
KAYNAK_SINIRI = 40_000
EN_FAZLA_BIRIM = 60
EN_FAZLA_ICGORU = 80

YORUM_ARACI = Arac(
    ad="save_commentary",
    aciklama="Kod Yorumu'nu (proje, dosya ve birim açıklamaları) ve testlerin ulaşamadığı yerlerin açıklamasını kaydeder.",
    parametreler={
        "type": "object",
        "properties": {
            "project_summary": {"type": "string", "description": "Proje ne yapıyor, ana parçaları neler. En fazla 3 cümle, Türkçe."},
            "files": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Dosya yolu, ör. app/posts.py"},
                        "summary": {"type": "string", "description": "Dosyanın görevi, 1 cümle."},
                    },
                    "required": ["path", "summary"],
                },
            },
            "units": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "unit": {"type": "string", "description": "Birim kimliği, haritadaki gibi: app/posts.py::create_post"},
                        "description": {"type": "string", "description": "Birim ne yapıyor, kodun gerçek davranışına göre 1–2 cümle."},
                        "risk_reason": {"type": "string", "description": "Riskin somut nedeni, 1 cümle. Düşük riskte boş bırakılabilir."},
                        "raise_risk": {"type": "boolean", "description": "Güvenlik açığı ya da veri kaybı gibi ciddi bir sorun varsa true."},
                    },
                    "required": ["unit", "description"],
                },
            },
            "insights": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "file": {"type": "string"},
                        "line": {"type": "integer", "description": "Listedeki yerin satırlarından biri"},
                        "text": {"type": "string", "description": "Testler buraya neden ulaşamadı, hangi girdi ulaşır. 1–2 cümle."},
                    },
                    "required": ["file", "line", "text"],
                },
            },
        },
        "required": ["project_summary", "units"],
    },
)

SISTEM = """Sen İçgörü Ajanı'sın: bir yazılım projesinin kodunu Türkçe yorumlar, testlerin ulaşamadığı satırları açıklarsın.

- Yalnızca verilen Kod Haritası'na ve kaynağa dayan; görmediğin bir şeyi uydurma.
- Kısa ve somut yaz: birim açıklaması 1–2 cümle, dosya özeti 1 cümle, proje özeti en fazla 3 cümle. Kod bloğu kullanma.
- Birimin ne yaptığını kodun gerçek davranışına göre anlat. Belge metni (docstring) ile kod çelişiyorsa bunu açıklamada açıkça söyle.
- Risk gerekçesi riskin somut nedenidir: dal ve hata yolu sayısı, dış bağımlılık, paylaşılan durum, eksik girdi denetimi gibi.
  Güvenlik açığı ya da veri kaybı gibi ciddi bir sorun görürsen raise_risk: true yap.
- İçgörü: testlerin ulaşamadığı her yer için testlerin oraya neden ulaşamadığını ve hangi girdiyle bir testin ulaşacağını yaz.
- Sonucu yalnızca save_commentary aracıyla, tek çağrıda gönder."""
SISTEM_JS = SISTEM.replace("Belge metni (docstring)", "Belge metni (JSDoc)")
SISTEM_CS = SISTEM.replace("Belge metni (docstring)", "Belge metni (/// XML belge yorumu)")
SISTEM_PHP = SISTEM.replace("Belge metni (docstring)", "Belge metni (PHPDoc)")


def _satirlar(madde: dict) -> list[int]:
    return list(madde.get("satirlar") or ([madde["satir"]] if madde.get("satir") else []))


def icgoru_mesaji(proje: str, harita: dict, kaynaklar: str, sonuc: dict, birim_idleri: list[str], dosyalar: list[str]) -> str:
    bolumler = [f"Proje: {proje}", "", "## Kod Haritası", harita_metni(harita), "", "## Kaynak (satır numaralı)", kaynaklar or "(verilemedi)"]
    eksikler = sonuc.get("kapsanmayanlar") or []
    if eksikler:
        bolumler += ["", "## Testlerin ulaşamadığı yerler (Doğrulayıcı'nın tespiti)"]
        for e in eksikler:
            dosya = e["birim"].split("::")[0]
            for m in e.get("maddeler", []):
                satirlar = _satirlar(m)
                bolumler.append(f"- {dosya} satır {', '.join(map(str, satirlar))} ({e['birim']}): {m['aciklama']}")
    olasi = sonuc.get("olasi_hatalar") or []
    if olasi:
        bolumler += ["", "## Testlerin bulduğu Olası Hatalar"]
        bolumler += [f"- {o.get('birim')}: {o.get('baslik')}" for o in olasi]
    t = sonuc.get("testler") or {}
    bolumler += [
        "",
        "## Görev",
        f"Testler: {t.get('toplam', 0)} test, {t.get('gecti', 0)} geçti, {t.get('olasi_hata', 0)} Olası Hata. "
        f"Kapsama: test edilebilir kodda satır %{(sonuc.get('kapsama') or {}).get('testEdilebilir', 0)}.",
        "save_commentary ile şunları gönder:",
        "- project_summary;",
        f"- files: şu dosyaların her biri için: {', '.join(dosyalar)};",
        f"- units: şu birimlerin her biri için: {', '.join(birim_idleri)};",
        "- insights: yukarıdaki 'ulaşamadığı yerler' listesindeki her madde için bir tane (file ve line o maddeden)."
        if eksikler else "- insights: boş liste (testlerin ulaşamadığı yer yok).",
    ]
    return "\n".join(bolumler)


def icgoru_yaz(llm: LLMIstemcisi, kok: Path | str, harita: dict, sonuc: dict, proje: str) -> dict | None:
    """Tek istekle Kod Yorumu ve içgörüler. Model aracı çağırmazsa None.

    Döner: {"ozet", "dosyalar": {yol: özet}, "birimler": {id: {aciklama, riskNedeni, riskYukselt}},
            "icgoruler": {"yol:satır": metin}}
    LLM hataları (kota, tavan, durdurma) çağırana geçer; çağıran deterministik içerikle devam eder.
    """
    birimler = {b["id"]: b for b in harita["birimler"]}
    islevler = sorted((b for b in harita["birimler"] if b["tur"] != "sinif" and b.get("hedef")),
                      key=lambda b: -b.get("risk_puani", 0))[:EN_FAZLA_BIRIM]
    birim_idleri = [b["id"] for b in islevler]
    dosyalar = sorted({b["dosya"] for b in islevler})
    kaynaklar, _, _ = istemler.kaynak_paketi(kok, harita, birim_idleri, sinir=KAYNAK_SINIRI)

    sistem = {"js": SISTEM_JS, "csharp": SISTEM_CS, "php": SISTEM_PHP}.get(harita.get("dil"), SISTEM)
    konusma = llm.konusma(AJAN, sistem, [YORUM_ARACI], tur=sonuc.get("tur_sayisi"))
    yanit = konusma.gonder(icgoru_mesaji(proje, harita, kaynaklar, sonuc, birim_idleri, dosyalar), zorunlu=["save_commentary"])
    cagri = next((c for c in yanit.arac_cagrilari if c.ad == "save_commentary"), None)
    if cagri is None:
        return None
    a = cagri.argumanlar

    def metin(deger, en_fazla: int) -> str:
        return " ".join(str(deger or "").split())[:en_fazla]

    yorum = {"ozet": metin(a.get("project_summary"), 700), "dosyalar": {}, "birimler": {}, "icgoruler": {}}
    for oge in a.get("files") or []:
        if isinstance(oge, dict) and (yol := str(oge.get("path", "")).strip()) in dosyalar and (s := metin(oge.get("summary"), 300)):
            yorum["dosyalar"][yol] = s
    for oge in a.get("units") or []:
        if not isinstance(oge, dict):
            continue
        b = birim_coz(birimler, str(oge.get("unit", "")))
        if b is None or b["id"] not in birim_idleri or not (aciklama := metin(oge.get("description"), 450)):
            continue
        yorum["birimler"][b["id"]] = {
            "aciklama": aciklama,
            "riskNedeni": metin(oge.get("risk_reason"), 350) or None,
            "riskYukselt": oge.get("raise_risk") is True,
        }

    # İçgörü yalnızca Doğrulayıcı'nın bulduğu yerlere yazılır; maddedeki bütün satırlara aynı açıklama
    maddeler = []
    for e in sonuc.get("kapsanmayanlar") or []:
        dosya = e["birim"].split("::")[0]
        for m in e.get("maddeler", []):
            if satirlar := _satirlar(m):
                maddeler.append((dosya, satirlar))
    for oge in (a.get("insights") or [])[:EN_FAZLA_ICGORU]:
        if not isinstance(oge, dict) or not isinstance(oge.get("line"), int) or not (yazi := metin(oge.get("text"), 450)):
            continue
        dosya, satir = str(oge.get("file", "")).strip(), oge["line"]
        hedef = next((ss for d, ss in maddeler if d == dosya and satir in ss), None)
        hedef = hedef or next((ss for d, ss in maddeler if d == dosya and min(ss) - 2 <= satir <= max(ss) + 2), None)
        for s in hedef or []:
            yorum["icgoruler"].setdefault(f"{dosya}:{s}", yazi)
    return yorum
