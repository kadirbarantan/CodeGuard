"""Sandbox çalıştırıcısı: Doğrulayıcı'nın testleri çalıştırdığı yer (K5, K6, K9; belge 18 adım 7).

Kullanıcının kodu bu makinede hiç çalışmaz. Her çalıştırmada seçilen dilin imajından (`codeguard-sandbox-python`,
`codeguard-sandbox-js`, `codeguard-sandbox-csharp`, `codeguard-sandbox-php`) geçici bir kapsayıcı açılır, iş bitince
silinir. İmajların içindeki betikler: sandbox/python/calistir.py, sandbox/js/calistir.js, sandbox/csharp/calistirici
ve sandbox/php/calistir.php. Dile özgü
olanlar (imaj, bağımlılık dosyası, paket önbelleği, bağlama düzeni) `DILLER`'dedir; kurallar ve çıktı sözleşmesi
her dilde aynıdır.

İki aşama:
1. Kurulum (projenin bağımlılıkları için bir kez): paketler bir Docker hacmine kurulur. Ağ yalnızca bu
   aşamada açıktır; paketlerin kendi kurulum kodu çalışmaz (Python: yalnızca hazır paket/wheel; JS: npm
   --ignore-scripts; C#: csproj yalnızca okunur, paketler sade bir projeyle indirilir; PHP: composer
   --no-scripts --no-plugins).
2. Test (her tur): ağ kapalı; CPU, bellek, süreç sayısı ve süre sınırlı; kök dosya sistemi, kaynak kod
   ve testler salt okunur; root olmayan kullanıcı; Linux yetkileri (capabilities) kapalı.
   C#'ta test aşaması iki kapsayıcıdır: önce derleme (kullanıcının projesinin kopyası ve testler derlenir), sonra
   test. Test kapsayıcısı yalnızca o turun derleme çıktısını görür (`_csharp_test`).

Sonuç: Standardizasyon Katmanı'nın (app/analiz/standart.py) ürettiği kısa özet ve ham dosyaların yeri.
Birim ajanının Doğrulayıcısı (Faz 4, app/motor/birim) `Oturum` ile kurulumu bir kez yapar, testleri her turda çalıştırır.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
import uuid
from dataclasses import dataclass, replace
from pathlib import Path

import docker
from docker.errors import DockerException, ImageNotFound, NotFound
from docker.types import Mount

from app.analiz.standart import ozetle
from app.calistirma.yukleme import HARIC

KULLANICI = "1000:1000"
GUNLUK_SONU = 4000  # sonuca eklenen günlüğün en fazla karakteri


@dataclass(frozen=True)
class Dil:
    """Bir dilin sandbox ayarları. Paket önbelleği hacmi çalıştırmalar arasında paylaşılır (K5)."""

    ad: str
    imaj: str
    klasor: str  # imajın tarifi (backend klasörüne göre)
    bagimlilik_dosyalari: tuple[str, ...]  # biri varsa kurulum aşaması çalışır
    onbellek_hacmi: str | None  # None: paylaşılan önbellek yok
    onbellek_yolu: str | None  # kapsayıcıda paket yöneticisinin önbellek klasörü
    her_zaman_kurulum: bool = False  # bağımlılık dosyası olmasa da kurulum aşaması çalışır


DILLER = {
    "python": Dil("python", "codeguard-sandbox-python:1", "sandbox/python", ("requirements.txt", "pyproject.toml"),
                  "codeguard-pip-onbellek", "/home/sandbox/.cache/pip"),
    # JS/TS: testler projenin içindeymiş gibi bağlanır (/proje/tests), node_modules /proje/node_modules'tadır
    "js": Dil("js", "codeguard-sandbox-js:2", "sandbox/js", ("package.json",),
              "codeguard-npm-onbellek", "/home/sandbox/.npm"),
    # C#: kurulum projeyi hacme kopyalar ve NuGet paketlerini indirir; her çalıştırmada gerekir. Paylaşılan paket
    # önbelleği yok: kurulumda kullanıcının MSBuild kodu çalışmasa da başka bir çalıştırmanın paketlerine
    # dokunabilecek bir yol bırakılmasın (test araçları imajın içinde, ağsız okunur).
    "csharp": Dil("csharp", "codeguard-sandbox-csharp:2", "sandbox/csharp", (), None, None, her_zaman_kurulum=True),
    # PHP: Python'daki düzen (/kaynak, /testler, /bagimliliklar); Composer betikleri ve eklentileri çalışmaz
    "php": Dil("php", "codeguard-sandbox-php:1", "sandbox/php", ("composer.json",),
               "codeguard-composer-onbellek", "/home/sandbox/.composer-cache"),
}
IMAJ = DILLER["python"].imaj  # eski adlar (Python)
IMAJ_KLASORU = DILLER["python"].klasor
PIP_ONBELLEK_HACMI = DILLER["python"].onbellek_hacmi


@dataclass
class Sinirlar:
    """Kapsayıcı sınırları (K5). Varsayılanlar birim testleri içindir."""

    test_sure_sn: int = 60  # test aşamasının tamamı
    kurulum_sure_sn: int = 300  # bağımlılık kurulumu (ilk seferde indirme sürer)
    test_basina_sn: int = 10  # tek bir test (pytest-timeout)
    bellek: str = "512m"
    cpu: float = 1.0
    surec_sayisi: int = 256
    derleme_sure_sn: int = 180  # derlenen diller (C#): derleme aşaması (testlerden önce, her tur)
    derleme_bellek: str = "1g"  # derleyici (MSBuild + Roslyn) test aşamasından fazla bellek ister


class SandboxHatasi(Exception):
    """Testin hiç başlayamadığı durumlar: Docker kapalı, imaj yok, klasör yok."""


def _istemci() -> docker.DockerClient:
    try:
        istemci = docker.from_env()
        istemci.ping()
    except DockerException as hata:
        raise SandboxHatasi("Docker'a bağlanılamadı. Docker Desktop açık mı?") from hata
    return istemci


def dil_ayari(dil: str) -> Dil:
    if dil not in DILLER:
        raise SandboxHatasi(f"Bu dil için sandbox yok: {dil} (var olanlar: {', '.join(DILLER)}).")
    return DILLER[dil]


def _imaj_kontrol(istemci: docker.DockerClient, imaj: str, klasor: str = IMAJ_KLASORU) -> None:
    try:
        istemci.images.get(imaj)
    except ImageNotFound as hata:
        raise SandboxHatasi(
            f"{imaj} imajı yok. backend klasöründe bir kez şunu çalıştır: docker build -t {imaj} {klasor}"
        ) from hata


def hazirlik_denetle(imaj: str | None = None, dil: str = "python") -> None:
    """Docker çalışıyor ve dilin sandbox imajı var mı? Yoksa kullanıcıya gösterilecek mesajla SandboxHatasi.
    Site test başlatırken bunu çağırır; böylece eksik kurulum test başlamadan söylenir.
    Docker'ın beklenmedik hataları da (Windows'ta named pipe hataları gibi DockerException olmayanlar)
    SandboxHatasi'na çevrilir: yakalanmasa POST /runs 500 döner ve site gerçek nedeni gösteremez."""
    istemci = None
    ayar = dil_ayari(dil)
    try:
        istemci = _istemci()
        _imaj_kontrol(istemci, imaj or ayar.imaj, ayar.klasor)
    except SandboxHatasi:
        raise
    except Exception as hata:  # noqa: BLE001
        raise SandboxHatasi(
            f"Docker yanıt vermedi ({type(hata).__name__}). Docker Desktop açık ve 'Engine running' durumunda mı?"
        ) from hata
    finally:
        if istemci is not None:
            istemci.close()  # her denetimde açılan bağlantı kapansın (Windows'ta named pipe tutulmasın)


def _bagla(klasor: Path, hedef: str, salt_okunur: bool = True) -> Mount:
    return Mount(target=hedef, source=str(klasor), type="bind", read_only=salt_okunur)


def _hacim(ad: str, hedef: str, salt_okunur: bool = False) -> Mount:
    return Mount(target=hedef, source=ad, type="volume", read_only=salt_okunur)


def _kapsayici_calistir(istemci, imaj, kip, *, mounts, ag, sure_sn, sinirlar, ortam=None) -> dict:
    """Bir kapsayıcıyı K5 kurallarıyla çalıştırır, süre dolarsa durdurur, her durumda siler."""
    kapsayici = istemci.containers.create(
        imaj,
        command=[kip],
        mounts=mounts,
        network_mode=ag,
        environment=ortam or {},
        user=KULLANICI,
        read_only=True,  # kök dosya sistemi salt okunur
        tmpfs={"/tmp": "rw,noexec,nosuid,size=64m"},
        mem_limit=sinirlar.bellek,
        memswap_limit=sinirlar.bellek,  # takas alanı yok
        nano_cpus=int(sinirlar.cpu * 1_000_000_000),
        pids_limit=sinirlar.surec_sayisi,  # sonsuz süreç açma (fork bombası) engellenir
        cap_drop=["ALL"],
        security_opt=["no-new-privileges"],
        labels={"codeguard": "sandbox"},
    )
    baslangic = time.monotonic()
    zaman_asimi = False
    try:
        kapsayici.start()
        # Süreyi yoklayarak bekle: Windows'ta (named pipe) okuma zaman aşımına güvenmemek için
        while True:
            kapsayici.reload()
            if kapsayici.status in ("exited", "dead"):
                break
            if time.monotonic() - baslangic > sure_sn:
                zaman_asimi = True
                try:
                    kapsayici.kill()
                except DockerException:
                    pass  # tam o anda kendiliğinden bitmiş olabilir
                kapsayici.reload()
                break
            time.sleep(0.25)
        durum = kapsayici.attrs.get("State", {})
        gunluk = kapsayici.logs(stdout=True, stderr=True).decode("utf-8", "replace")
        return {
            "cikis_kodu": None if zaman_asimi else durum.get("ExitCode"),
            "zaman_asimi": zaman_asimi,
            "bellek_asimi": bool(durum.get("OOMKilled")),
            "sure_sn": round(time.monotonic() - baslangic, 2),
            "gunluk_sonu": gunluk[-GUNLUK_SONU:],
        }
    finally:
        try:
            kapsayici.remove(force=True)
        except DockerException:
            pass


def bagimlilik_dosyasi_var(kaynak: Path, dil: str = "python") -> bool:
    if dil_ayari(dil).her_zaman_kurulum:
        return True
    return any((Path(kaynak) / ad).is_file() for ad in dil_ayari(dil).bagimlilik_dosyalari)


def _proje_gorunumu(kaynak: Path) -> Path:
    """JS/TS testi için projenin kopyası: tests/ ve node_modules/ boş bağlama noktasıdır (K5).

    Testler projenin içindeymiş gibi durmalı (tests/sepet.test.js → require('../src/sepet')). Kaynak klasörü
    salt okunur olduğundan ve bu iki klasör orada olmayabileceğinden kopya kullanılır; kopya da kapsayıcıya
    salt okunur bağlanır. Atlananlar: yüklemede atlanan klasörler (node_modules, .git …), projenin kendi tests/
    klasörü (yerine ajanın testleri bağlanır) ve sembolik bağlantılar. Oturum boyunca bir kez kurulur.
    """
    hedef = Path(tempfile.mkdtemp(prefix="codeguard-proje-")).resolve()
    for kok, klasorler, dosyalar in os.walk(kaynak):
        kok_yolu = Path(kok)
        goreli = kok_yolu.relative_to(kaynak)
        klasorler[:] = [k for k in klasorler if k not in HARIC and not (kok_yolu / k).is_symlink()
                        and not (goreli == Path(".") and k == "tests")]
        (hedef / goreli).mkdir(parents=True, exist_ok=True)
        for ad in dosyalar:
            yol = kok_yolu / ad
            if yol.is_file() and not yol.is_symlink():
                shutil.copyfile(yol, hedef / goreli / ad)
    for bos in ("tests", "node_modules"):
        (hedef / bos).mkdir(exist_ok=True)
    for kok, klasorler, _ in os.walk(hedef):  # kapsayıcıdaki 1000 numaralı kullanıcı okuyabilsin (Linux'ta gerekli)
        for k in klasorler:
            os.chmod(Path(kok) / k, 0o755)
    os.chmod(hedef, 0o755)
    return hedef


def _json_oku(yol: Path) -> dict | None:
    """Kapsayıcının yazdığı küçük JSON dosyası (derleme.json); güvenilir sayılmaz, bozuksa None."""
    try:
        if yol.is_file() and yol.stat().st_size < 1024 * 1024:
            veri = json.loads(yol.read_text(encoding="utf-8"))
            return veri if isinstance(veri, dict) else None
    except (OSError, ValueError):
        pass
    return None


def _cikti_klasoru(cikti: Path | str | None) -> Path:
    # resolve(): Windows'taki kısa yol adlarını (KADIRB~1 gibi) Docker'ın tanıdığı uzun yola çevirir
    klasor = Path(cikti or tempfile.mkdtemp(prefix="codeguard-sandbox-")).resolve()
    klasor.mkdir(parents=True, exist_ok=True)
    os.chmod(klasor, 0o777)  # kapsayıcıdaki 1000 numaralı kullanıcı yazabilsin (Linux'ta gerekli)
    return klasor


class Oturum:
    """Bir çalıştırma boyunca kullanılan sandbox (Faz 4): bağımlılıklar bir kez kurulur, testler her turda yeniden çalışır.

        with Oturum(kaynak) as oturum:
            oturum.kur()                       # kurulum aşaması (bir kez)
            sonuc = oturum.test(test_klasoru)  # test aşaması (her tur)

    Bağımlılıklar çalıştırmaya özel bir Docker hacmindedir; oturum kapanınca hacim silinir.
    dil: "python" (varsayılan), "js" (JS/TS), "csharp" ya da "php". İmaj verilmezse dilin imajı kullanılır.
    """

    def __init__(self, kaynak: Path | str, *, sinirlar: Sinirlar | None = None, imaj: str | None = None,
                 dil: str = "python", kurulum_agi: str = "bridge"):
        self.kaynak = Path(kaynak).resolve()
        if not self.kaynak.is_dir():
            raise SandboxHatasi(f"Kaynak klasörü bulunamadı: {self.kaynak}")
        self.dil = dil_ayari(dil)
        self.sinirlar = sinirlar or Sinirlar()
        self.imaj = imaj or self.dil.imaj
        self.kurulum_agi = kurulum_agi
        self.istemci = _istemci()
        _imaj_kontrol(self.istemci, self.imaj, self.dil.klasor)
        self.hacim = f"codeguard-bagimlilik-{uuid.uuid4().hex[:12]}"
        self.kurulum: dict | None = None
        self._gorunum: Path | None = None  # JS/TS: projenin kopyası (_proje_gorunumu)

    def kur(self) -> dict:
        """Kurulum aşaması: ağ açık, kaynak salt okunur, paketler hacme yazılır. İkinci çağrıda yeniden kurmaz."""
        if self.kurulum is not None:
            return self.kurulum
        if bagimlilik_dosyasi_var(self.kaynak, self.dil.ad):
            mounts = [_bagla(self.kaynak, "/kaynak")]
            if self.dil.ad == "csharp":
                mounts.append(_hacim(self.hacim, "/calisma"))  # projenin kopyası ve paketleri
            else:
                mounts.append(_hacim(self.hacim, "/bagimliliklar"))
            if self.dil.onbellek_hacmi:
                mounts.append(_hacim(self.dil.onbellek_hacmi, self.dil.onbellek_yolu))
            kurulum = _kapsayici_calistir(
                self.istemci, self.imaj, "kurulum",
                mounts=mounts,
                ag=self.kurulum_agi,
                sure_sn=self.sinirlar.kurulum_sure_sn,
                sinirlar=self.sinirlar,
            )
            kurulum["durum"] = "kuruldu" if kurulum["cikis_kodu"] == 0 else "hata"
        else:
            kurulum = {"durum": "gerek_yok"}
        self.kurulum = kurulum
        return kurulum

    def test(self, testler: Path | str, cikti: Path | str | None = None) -> dict:
        """Test aşaması (bir kez): ağ kapalı, her şey salt okunur, yalnızca /cikti ve /tmp yazılabilir.

        Dönen: {"durum", "cikti_klasoru", "test", "ozet"}. "durum": tamam | kurulum_hatasi | derleme_hatasi |
        zaman_asimi | bellek_asimi | calisma_hatasi. "tamam", testlerin çalıştığı anlamına gelir; geçip kalmaları
        "ozet.testler"dedir. derleme_hatasi (C#): kullanıcının kodu derlenmedi; ayrıntı sonuc["derleme"]'dedir.
        Derlenmeyen test dosyaları derleme hatası sayılmaz, "toplama" hatası olarak ozet.testler'de görünür.
        """
        testler = Path(testler).resolve()
        if not testler.is_dir():
            raise SandboxHatasi(f"Test klasörü bulunamadı: {testler}")
        cikti = _cikti_klasoru(cikti)
        sonuc = {"durum": None, "cikti_klasoru": str(cikti), "test": None, "ozet": None}
        if self.kur()["durum"] == "hata":
            # K5: kurulum hatası denemeden düşmez; süreç durur ve kurulum hatası raporlanır
            sonuc["durum"] = "kurulum_hatasi"
            return sonuc
        ortam = {
            "CODEGUARD_TEST_SURE_SN": str(self.sinirlar.test_basina_sn),
            "HOME": "/tmp",  # bazı kütüphaneler ev klasörüne yazmak ister; kök salt okunur
        }
        if self.dil.ad == "csharp":
            return self._csharp_test(testler, cikti, sonuc, ortam)
        if self.dil.ad == "js":
            if self._gorunum is None:
                self._gorunum = _proje_gorunumu(self.kaynak)
            mounts = [
                _bagla(self._gorunum, "/proje"),
                _bagla(testler, "/proje/tests"),
                _bagla(cikti, "/cikti", salt_okunur=False),
            ]
            if self.kurulum.get("durum") == "kuruldu":
                mounts.append(_hacim(self.hacim, "/proje/node_modules", salt_okunur=True))
        else:
            mounts = [
                _bagla(self.kaynak, "/kaynak"),
                _bagla(testler, "/testler"),
                _bagla(cikti, "/cikti", salt_okunur=False),
                _hacim(self.hacim, "/bagimliliklar", salt_okunur=True),
            ]
            if self.dil.ad == "python":
                ortam["PYTHONPATH"] = "/kaynak:/bagimliliklar"
        test = _kapsayici_calistir(
            self.istemci, self.imaj, "test",
            mounts=mounts,
            ag="none",
            sure_sn=self.sinirlar.test_sure_sn,
            sinirlar=self.sinirlar,
            ortam=ortam,
        )
        sonuc["test"] = test
        sonuc["ozet"] = ozetle(cikti, kaynak=self.kaynak)
        if test["zaman_asimi"]:
            sonuc["durum"] = "zaman_asimi"
        elif test["bellek_asimi"]:
            sonuc["durum"] = "bellek_asimi"
        elif test["cikis_kodu"] != 0 or sonuc["ozet"]["testler"] is None:
            sonuc["durum"] = "calisma_hatasi"
        else:
            sonuc["durum"] = "tamam"
        return sonuc

    def _csharp_test(self, testler: Path, cikti: Path, sonuc: dict, ortam: dict) -> dict:
        """C#: derleme kapsayıcısı, sonra test kapsayıcısı; ikisinde de ağ kapalı.

        Derleme kurulumdaki hacimde (/calisma: projenin kopyası, paketler, ara dosyalar) yapılır; testlerin çıktısı
        her turda boş açılan ikinci bir hacme (/derleme) yazılır. Test kapsayıcısında /calisma salt okunurdur
        (coverlet kaynak dosyalarını görmeden ölçmez): testler kullanıcının kodunu ya da sonraki turların
        derlemesini değiştiremez (K6). coverlet ölçüm için dll'leri yerinde değiştirdiğinden /derleme yazılabilir.
        """
        derleme_hacmi = self._derleme_hacmi()
        self._hacim_sil(derleme_hacmi)  # her tur temiz: önceki turun (testlerin dokunabildiği) çıktısı kullanılmaz
        derleme = _kapsayici_calistir(
            self.istemci, self.imaj, "derleme",
            mounts=[
                _hacim(self.hacim, "/calisma"),
                _hacim(derleme_hacmi, "/derleme"),
                _bagla(testler, "/testler"),
                _bagla(cikti, "/cikti", salt_okunur=False),
            ],
            ag="none",
            sure_sn=self.sinirlar.derleme_sure_sn,
            sinirlar=replace(self.sinirlar, bellek=self.sinirlar.derleme_bellek),
            ortam=ortam,
        )
        derleme.update(_json_oku(cikti / "derleme.json") or {})
        sonuc["derleme"] = derleme
        if derleme["zaman_asimi"] or derleme["bellek_asimi"] or derleme["cikis_kodu"] != 0 or derleme.get("durum") != "tamam":
            sonuc["test"] = derleme
            sonuc["ozet"] = ozetle(cikti, kaynak=self.kaynak)
            if derleme["zaman_asimi"]:
                sonuc["durum"] = "zaman_asimi"
            elif derleme["bellek_asimi"]:
                sonuc["durum"] = "bellek_asimi"
            elif derleme.get("durum") == "hata":
                sonuc["durum"] = "derleme_hatasi"
            else:
                sonuc["durum"] = "calisma_hatasi"
            return sonuc
        test = _kapsayici_calistir(
            self.istemci, self.imaj, "test",
            mounts=[
                _hacim(self.hacim, "/calisma", salt_okunur=True),
                _hacim(derleme_hacmi, "/derleme"),
                _bagla(cikti, "/cikti", salt_okunur=False),
            ],
            ag="none",
            sure_sn=self.sinirlar.test_sure_sn,
            sinirlar=self.sinirlar,
            ortam=ortam,
        )
        sonuc["test"] = test
        sonuc["ozet"] = ozetle(cikti, kaynak=self.kaynak)
        if test["zaman_asimi"]:
            sonuc["durum"] = "zaman_asimi"
        elif test["bellek_asimi"]:
            sonuc["durum"] = "bellek_asimi"
        elif test["cikis_kodu"] != 0 or sonuc["ozet"]["testler"] is None:
            sonuc["durum"] = "calisma_hatasi"
        else:
            sonuc["durum"] = "tamam"
        return sonuc

    def _derleme_hacmi(self) -> str:
        return f"{self.hacim}-derleme"

    def _hacim_sil(self, ad: str) -> None:
        try:
            self.istemci.volumes.get(ad).remove(force=True)
        except (NotFound, DockerException):
            pass

    def kapat(self) -> None:
        self._hacim_sil(self.hacim)
        if self.dil.ad == "csharp":
            self._hacim_sil(self._derleme_hacmi())
        if self._gorunum is not None:
            shutil.rmtree(self._gorunum, ignore_errors=True)
            self._gorunum = None

    def __enter__(self) -> "Oturum":
        return self

    def __exit__(self, *_hata) -> None:
        self.kapat()


def calistir(
    kaynak: Path | str,
    testler: Path | str,
    cikti: Path | str | None = None,
    *,
    sinirlar: Sinirlar | None = None,
    imaj: str | None = None,
    dil: str = "python",
    kurulum_agi: str = "bridge",
) -> dict:
    """Projenin bağımlılıklarını kurar, testleri sandbox'ta bir kez çalıştırır ve özetini döndürür.

    kaynak    kullanıcının kodu (ör. YUKLEME_KLASORU/<run_id>/kaynak)
    testler   çalıştırılacak testlerin klasörü
    cikti     ham sonuç dosyalarının yazılacağı klasör; verilmezse geçici bir klasör
    dil       "python", "js" ya da "csharp"

    Dönen "durum": tamam | kurulum_hatasi | zaman_asimi | bellek_asimi | calisma_hatasi.
    Ajan her turda yeniden kurulum yapmamak için `Oturum`'u kullanır.
    """
    if not Path(testler).resolve().is_dir():
        raise SandboxHatasi(f"Test klasörü bulunamadı: {Path(testler).resolve()}")
    with Oturum(kaynak, sinirlar=sinirlar, imaj=imaj, dil=dil, kurulum_agi=kurulum_agi) as oturum:
        cikti = _cikti_klasoru(cikti)
        sonuc = {"durum": None, "cikti_klasoru": str(cikti), "kurulum": oturum.kur(), "test": None, "ozet": None}
        sonuc.update(oturum.test(testler, cikti))
        return sonuc
