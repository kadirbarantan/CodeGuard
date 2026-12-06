"""Playwright sandbox'ı: Keşif ve Arayüz testleri bu kapsayıcıda çalışır (K5, K11; belge 33).

İmaj: backend/sandbox/playwright (Python + Playwright + Chromium). Kapsayıcının içindeki betik calistir.py.
Birim sandbox'ından (app/motor/sandbox.py) farkı ağdır: test edilen siteye ulaşmak için kapsayıcının ağı açıktır.
Sınır iki katmanlı:
- tarayıcı yalnızca hedef sitenin adresine (aynı şema + alan adı + port) istek atabilir; diğer istekler
  kapsayıcının içinde durdurulur (sandbox/playwright/codeguard_ui.py);
- kapsayıcının geri kalanı birimdeki gibi: root olmayan kullanıcı, salt okunur kök, yetkiler kapalı,
  bellek / CPU / süreç / süre sınırı; testler salt okunur bağlanır, yalnızca /cikti ve /tmp yazılabilir.

Bilgisayarda çalışan bir site (http://localhost:5173 gibi) kapsayıcıdan host.docker.internal adıyla görülür;
adres otomatik çevrilir.

Koddan başlatma (belge 40): yüklenen koddaki statik site (site=<klasör>) kapsayıcıya /site olarak salt okunur
bağlanır, calistir.py onu kapsayıcının içinde SITE_ADRESI'nde sunar. Bu kipte kapsayıcının ağı tamamen kapalıdır
(network_mode="none"): kullanıcının kodu dışarıya hiçbir istek atamaz.

    harita = kesif("https://ornek.com", cikti)            # Sayfa Haritası
    sonuc = test("https://ornek.com", testler, cikti)    # ajanın testleri
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from docker.errors import DockerException, ImageNotFound
from docker.types import Mount

from app.analiz.standart import junit_oku
from app.motor.sandbox import SandboxHatasi, _istemci

IMAJ = "codeguard-sandbox-playwright:3"  # :2 (02.12): sayfa metni; :3 (06.12): koddan başlatma (statik site)
IMAJ_KLASORU = "sandbox/playwright"
KULLANICI = "1000:1000"
GUNLUK_SONU = 4000
YEREL_ADLAR = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "[::1]"}
KAPSAYICIDAN_BILGISAYAR = "host.docker.internal"
SITE_ADRESI = "http://127.0.0.1:8765/"  # koddan başlatmada sitenin kapsayıcının içindeki adresi (calistir.py)


@dataclass
class Sinirlar:
    """Arayüz kapsayıcısının sınırları (K5). Tarayıcı birim testinden çok bellek ister."""

    kesif_sure_sn: int = 180
    test_sure_sn: int = 300  # bir turun bütün testleri
    test_basina_sn: int = 30  # tek bir test
    adim_sure_ms: int = 5000  # tek bir tıklama / bekleme
    derinlik: int = 2  # Keşif: başlangıç sayfasından en fazla kaç bağlantı uzağa gidilir
    en_fazla_sayfa: int = 15
    bellek: str = "1g"
    cpu: float = 1.0
    surec_sayisi: int = 512


def hazirlik_denetle(imaj: str = IMAJ) -> None:
    """Docker çalışıyor ve Playwright imajı var mı? Yoksa kullanıcıya gösterilecek mesajla SandboxHatasi."""
    istemci = None
    try:
        istemci = _istemci()
        istemci.images.get(imaj)
    except ImageNotFound as hata:
        raise SandboxHatasi(
            f"{imaj} imajı yok. backend klasöründe bir kez şunu çalıştır: docker build -t {imaj} {IMAJ_KLASORU}"
        ) from hata
    except SandboxHatasi:
        raise
    except Exception as hata:  # noqa: BLE001 — Windows'ta named pipe hataları DockerException olmayabilir
        raise SandboxHatasi(f"Docker yanıt vermedi ({type(hata).__name__}). Docker Desktop açık mı?") from hata
    finally:
        if istemci is not None:
            istemci.close()


def kapsayici_adresi(url: str, site: bool = False) -> str:
    """Bilgisayardaki siteyi kapsayıcıdan görülecek adrese çevirir: localhost → host.docker.internal.
    site=True (koddan başlatma): site kapsayıcının içinde, adres olduğu gibi kalır."""
    parca = urlsplit(url)
    if not site and (parca.hostname or "").lower() in YEREL_ADLAR:
        netloc = KAPSAYICIDAN_BILGISAYAR + (f":{parca.port}" if parca.port else "")
        return urlunsplit((parca.scheme, netloc, parca.path or "/", parca.query, ""))
    return urlunsplit((parca.scheme, parca.netloc, parca.path or "/", parca.query, ""))


def _cikti_klasoru(cikti: Path | str | None) -> Path:
    klasor = Path(cikti or tempfile.mkdtemp(prefix="codeguard-arayuz-")).resolve()
    klasor.mkdir(parents=True, exist_ok=True)
    os.chmod(klasor, 0o777)  # kapsayıcıdaki 1000 numaralı kullanıcı yazabilsin
    return klasor


def _calistir(kip: str, url: str, cikti: Path, *, testler: Path | None, sinirlar: Sinirlar, imaj: str,
              durdu_mu=None, ortam: dict | None = None, site: Path | None = None) -> dict:
    """Bir kapsayıcıyı K5 kurallarıyla çalıştırır; süre dolar ya da Durdur'a basılırsa durdurur, her durumda siler.
    site: koddan başlatmada statik sitenin klasörü (salt okunur /site, ağ kapalı)."""
    istemci = _istemci()
    mounts = [Mount(target="/cikti", source=str(cikti), type="bind", read_only=False)]
    if testler is not None:
        mounts.append(Mount(target="/testler", source=str(testler), type="bind", read_only=True))
    if site is not None:
        mounts.append(Mount(target="/site", source=str(Path(site).resolve()), type="bind", read_only=True))
        ag = {"network_mode": "none"}
        hedef = {"CODEGUARD_SITE_KLASORU": "/site"}
    else:
        ag = {"network_mode": "bridge",
              "extra_hosts": {KAPSAYICIDAN_BILGISAYAR: "host-gateway"}}  # Linux'ta da bilgisayardaki siteye ulaşılsın
        hedef = {"CODEGUARD_HEDEF_URL": kapsayici_adresi(url)}
    sure_sn = sinirlar.kesif_sure_sn if kip == "kesif" else sinirlar.test_sure_sn
    try:
        kapsayici = istemci.containers.create(
            imaj,
            command=[kip],
            mounts=mounts,
            **ag,
            environment={
                **hedef,
                "CODEGUARD_DERINLIK": str(sinirlar.derinlik),
                "CODEGUARD_EN_FAZLA_SAYFA": str(sinirlar.en_fazla_sayfa),
                "CODEGUARD_TEST_SURE_SN": str(sinirlar.test_basina_sn),
                "CODEGUARD_ADIM_SURE_MS": str(sinirlar.adim_sure_ms),
                "HOME": "/tmp",
                **(ortam or {}),
            },
            user=KULLANICI,
            read_only=True,
            tmpfs={"/tmp": "rw,nosuid,size=256m"},  # Chromium profili ve geçici dosyalar
            shm_size="256m",  # Chromium /dev/shm kullanır; Docker'ın varsayılan 64 MB'ı yetmez
            mem_limit=sinirlar.bellek,
            memswap_limit=sinirlar.bellek,
            nano_cpus=int(sinirlar.cpu * 1_000_000_000),
            pids_limit=sinirlar.surec_sayisi,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges"],
            labels={"codeguard": "sandbox-arayuz"},
        )
    except ImageNotFound as hata:
        raise SandboxHatasi(
            f"{imaj} imajı yok. backend klasöründe bir kez şunu çalıştır: docker build -t {imaj} {IMAJ_KLASORU}"
        ) from hata
    baslangic = time.monotonic()
    zaman_asimi = durduruldu = False
    try:
        kapsayici.start()
        while True:
            kapsayici.reload()
            if kapsayici.status in ("exited", "dead"):
                break
            gecen = time.monotonic() - baslangic
            if gecen > sure_sn or (durdu_mu and durdu_mu()):
                zaman_asimi, durduruldu = gecen > sure_sn, not gecen > sure_sn
                try:
                    kapsayici.kill()
                except DockerException:
                    pass
                kapsayici.reload()
                break
            time.sleep(0.25)
        durum = kapsayici.attrs.get("State", {})
        gunluk = kapsayici.logs(stdout=True, stderr=True).decode("utf-8", "replace")
        return {
            "cikis_kodu": None if (zaman_asimi or durduruldu) else durum.get("ExitCode"),
            "zaman_asimi": zaman_asimi,
            "durduruldu": durduruldu,
            "bellek_asimi": bool(durum.get("OOMKilled")),
            "sure_sn": round(time.monotonic() - baslangic, 2),
            "gunluk_sonu": gunluk[-GUNLUK_SONU:],
        }
    finally:
        try:
            kapsayici.remove(force=True)
        except DockerException:
            pass
        istemci.close()


def _durum(kapsayici: dict, dosya_var: bool) -> str:
    if kapsayici["durduruldu"]:
        return "durduruldu"
    if kapsayici["zaman_asimi"]:
        return "zaman_asimi"
    if kapsayici["bellek_asimi"]:
        return "bellek_asimi"
    if kapsayici["cikis_kodu"] != 0 or not dosya_var:
        return "calisma_hatasi"
    return "tamam"


def _jsonl(yol: Path) -> list[dict]:
    if not yol.is_file():
        return []
    satirlar = []
    for satir in yol.read_text(encoding="utf-8").splitlines():
        try:
            satirlar.append(json.loads(satir))
        except json.JSONDecodeError:
            continue
    return satirlar


def kesif(url: str, cikti: Path | str | None = None, *, sinirlar: Sinirlar | None = None, imaj: str = IMAJ,
          durdu_mu=None, site: Path | None = None) -> dict:
    """Siteyi gezer ve Sayfa Haritası'nı çıkarır (forma dokunmaz). Dönen: {"durum", "harita", "kapsayici"}.
    durum: tamam | zaman_asimi | bellek_asimi | calisma_hatasi | durduruldu."""
    cikti = _cikti_klasoru(cikti)
    kapsayici = _calistir("kesif", url, cikti, testler=None, sinirlar=sinirlar or Sinirlar(), imaj=imaj,
                          durdu_mu=durdu_mu, site=site)
    dosya = cikti / "sayfa_haritasi.json"
    harita = json.loads(dosya.read_text(encoding="utf-8")) if dosya.is_file() else None
    if harita:
        harita["hedef"] = url  # kapsayıcının gördüğü adres (host.docker.internal) yerine kullanıcının yazdığı
    return {"durum": _durum(kapsayici, harita is not None), "harita": harita, "kapsayici": kapsayici,
            "cikti_klasoru": str(cikti)}


def test(url: str, testler: Path | str, cikti: Path | str | None = None, *, sinirlar: Sinirlar | None = None,
         imaj: str = IMAJ, durdu_mu=None, secili: list[str] | None = None, site: Path | None = None) -> dict:
    """Ajanın Playwright testlerini çalıştırır. Dönen:
    {"durum", "testler" (JUnit özeti), "hatalar", "etkilesimler", "gorunen", "olaylar", "kapsayici"}.
    secili: yalnızca bu adlardaki test fonksiyonları çalışır (ortam hatasında yeniden deneme; pytest -k)."""
    testler = Path(testler).resolve()
    if not testler.is_dir():
        raise SandboxHatasi(f"Test klasörü bulunamadı: {testler}")
    cikti = _cikti_klasoru(cikti)
    ortam = None
    if secili:
        adlar = sorted({a for a in secili if a.replace("_", "").isalnum()})
        ortam = {"PYTEST_ADDOPTS": '-k "' + " or ".join(adlar) + '"'} if adlar else None
    kapsayici = _calistir("test", url, cikti, testler=testler, sinirlar=sinirlar or Sinirlar(), imaj=imaj,
                          durdu_mu=durdu_mu, ortam=ortam, site=site)
    junit = junit_oku(cikti / "junit.xml")
    return {
        "durum": _durum(kapsayici, junit is not None),
        "testler": junit,
        "hatalar": _jsonl(cikti / "hatalar.jsonl"),
        "etkilesimler": _jsonl(cikti / "etkilesim.jsonl"),
        "gorunen": _jsonl(cikti / "gorunen.jsonl"),
        "olaylar": _jsonl(cikti / "test_olaylari.jsonl"),
        "kapsayici": kapsayici,
        "cikti_klasoru": str(cikti),
    }
