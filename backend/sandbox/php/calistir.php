<?php
/**
 * CodeGuard PHP sandbox'ı: kapsayıcının İÇİNDE çalışan betik (K5). Python'daki calistir.py'nin karşılığı.
 *
 * Backend (app/motor/sandbox.py) kapsayıcıyı şu klasörlerle başlatır:
 *
 *     /kaynak         kullanıcının kodu (salt okunur)
 *     /testler        çalıştırılacak testler (salt okunur)
 *     /bagimliliklar  projenin Composer bağımlılıkları (kurulumda yazılır, testte salt okunur)
 *     /cikti          sonuç dosyaları (yazılabilir)
 *
 * Kipler:
 *
 *     kurulum   composer.json'daki bağımlılıkları /bagimliliklar/vendor'a kurar. Ağ yalnızca bu aşamada açıktır.
 *               Composer betikleri ve eklentileri çalışmaz (--no-scripts --no-plugins; JS'teki --ignore-scripts).
 *               Kullanıcının autoload ayarı kurulmaz: projenin sınıflarını bootstrap.php kendisi bulur.
 *     test      /testler'deki *Test.php dosyalarını PHPUnit ile çalıştırır, satır kapsamasını (pcov) ölçer.
 *               Önce her test dosyası ayrı bir süreçte yüklenip denenir: yüklenemeyen (sözdizimi hatası,
 *               olmayan bir sınıftan türeme) dosya dışarıda bırakılır ve "collection failure" olarak raporlanır;
 *               diğer testler yine çalışır (pytest'teki gibi).
 *
 * "test" kipinin /cikti'ya yazdıkları (diğer dillerle aynı):
 *     junit.xml     test sonuçları. PHPUnit'in JUnit'i sadeleştirilir: her vaka <failure message="…"> ya da
 *                   <skipped/>; ileti PHPUnit'in açıklamasıdır ("Failed asserting that …") ya da istisnanın türü ve
 *                   iletisidir ("InvalidArgumentException: …"). Sınıf adı noktalı tam addır (Ad\Alani\DepoTest).
 *     kapsama.xml   Cobertura; dosya başına tek kayıt, yollar proje köküne göre. Dal kapsaması yok (pcov satır ölçer).
 *     durum.json    adımların çıkış kodları ve süreleri
 */

$KAYNAK = getenv('CODEGUARD_KAYNAK') ?: '/kaynak';
$TESTLER = getenv('CODEGUARD_TESTLER') ?: '/testler';
$CIKTI = getenv('CODEGUARD_CIKTI') ?: '/cikti';
$BAGIMLILIKLAR = getenv('CODEGUARD_BAGIMLILIKLAR') ?: '/bagimliliklar';
$GECICI = getenv('CODEGUARD_GECICI') ?: '/tmp';
$ARACLAR = '/opt/codeguard';
$PHPUNIT = getenv('CODEGUARD_PHPUNIT') ?: "$ARACLAR/araclar/vendor/bin/phpunit";
$BOOTSTRAP = getenv('CODEGUARD_BOOTSTRAP') ?: "$ARACLAR/bootstrap.php";
$TEST_BASINA_SN = (int) (getenv('CODEGUARD_TEST_SURE_SN') ?: 10);
const KAPSAMA_DISI = ['vendor', 'tests', 'test', 'node_modules'];

function yaz(string $metin): void
{
    fwrite(STDOUT, $metin . "\n");
}

/** Komutu çalıştırır; [çıkış kodu, çıktı (stdout + stderr)]. */
function komut(array $argumanlar, array $ortam = [], ?string $klasor = null, bool $goster = false): array
{
    $surec = proc_open($argumanlar, [1 => ['pipe', 'w'], 2 => ['redirect', 1]], $borular, $klasor,
        $ortam ? array_merge(getenv(), $ortam) : null);
    if (!is_resource($surec)) {
        return [127, 'komut başlatılamadı: ' . $argumanlar[0]];
    }
    $cikti = '';
    while (!feof($borular[1])) {
        $parca = fread($borular[1], 8192);
        if ($parca === false) {
            break;
        }
        $cikti .= $parca;
        if ($goster) {
            fwrite(STDOUT, $parca);
        }
    }
    fclose($borular[1]);
    return [proc_close($surec), $cikti];
}

// ── kurulum ─────────────────────────────────────────────────────────────────

function kurulum(): int
{
    global $KAYNAK, $BAGIMLILIKLAR;
    $dosya = "$KAYNAK/composer.json";
    if (!is_file($dosya)) {
        yaz('Kurulum gerekmiyor: composer.json yok.');
        return 0;
    }
    $json = json_decode((string) file_get_contents($dosya), true);
    if (!is_array($json)) {
        yaz('composer.json okunamadı: ' . json_last_error_msg());
        return 1;
    }
    $paketler = array_filter((array) ($json['require'] ?? []),
        fn($ad) => is_string($ad) && $ad !== 'php' && !str_starts_with($ad, 'ext-') && !str_starts_with($ad, 'lib-'),
        ARRAY_FILTER_USE_KEY);
    if (!$paketler) {
        yaz('Kurulum gerekmiyor: composer.json\'da dış paket yok.');
        return 0;
    }
    // Sade bir composer.json: yalnızca paketler ve depolar. Betikler, eklenti ayarları, autoload (projenin kendi
    // dosyaları; bootstrap.php bulur) ve config (vendor-dir, bin-dir …) alınmaz.
    $sade = ['name' => 'codeguard/kullanici-projesi', 'require' => (object) $paketler];
    foreach (['repositories', 'minimum-stability', 'prefer-stable'] as $alan) {
        if (isset($json[$alan])) {
            $sade[$alan] = $json[$alan];
        }
    }
    $sade['config'] = ['allow-plugins' => false, 'process-timeout' => 240];
    $proje = "$BAGIMLILIKLAR/proje";
    @mkdir($proje, 0755, true);
    file_put_contents("$proje/composer.json", json_encode($sade, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES));
    if (is_file("$KAYNAK/composer.lock")) {
        copy("$KAYNAK/composer.lock", "$proje/composer.lock"); // sürümler kilitteki gibi (içerik özeti uymazsa uyarı)
    }
    yaz('Bağımlılıklar kuruluyor (composer.json: ' . implode(', ', array_keys($paketler)) . ')...');
    [$kod] = komut(
        ['composer', 'install', '--no-dev', '--no-scripts', '--no-plugins', '--no-interaction', '--no-progress',
         '--prefer-dist', '--ignore-platform-req=ext-*', "--working-dir=$proje"],
        ['COMPOSER_VENDOR_DIR' => "$BAGIMLILIKLAR/vendor"], null, true);
    return $kod;
}

// ── test ────────────────────────────────────────────────────────────────────

function phpunit_ana_surum(): int
{
    global $PHPUNIT;
    [, $cikti] = komut(['php', $PHPUNIT, '--version']);
    return preg_match('/PHPUnit (\d+)\./', $cikti, $m) ? (int) $m[1] : 11;
}

/** Test dosyasını ayrı bir süreçte yükler; yüklenemiyorsa hata metni (sözdizimi, olmayan sınıf …). */
function yukleme_hatasi(string $dosya): ?string
{
    global $PHPUNIT, $BOOTSTRAP;
    [$kod, $cikti] = komut(['php', '-d', 'log_errors=0', '-d', 'display_errors=stderr', '-l', $dosya]);
    if ($kod !== 0) {
        return trim(preg_replace('/^Errors parsing.*$/m', '', $cikti));
    }
    $autoload = getenv('CODEGUARD_PHPUNIT_AUTOLOAD') ?: dirname($PHPUNIT, 2) . '/autoload.php';
    $deneme = sprintf(
        'if (is_file(%s)) { require %s; } require %s; require %s; echo "CODEGUARD_TAMAM";',
        var_export($autoload, true), var_export($autoload, true), var_export($BOOTSTRAP, true), var_export($dosya, true));
    [$kod, $cikti] = komut(['php', '-d', 'display_errors=stderr', '-d', 'log_errors=0', '-d', 'html_errors=0', '-r', $deneme]);
    if ($kod === 0 && str_contains($cikti, 'CODEGUARD_TAMAM')) {
        return null;
    }
    $satirlar = array_values(array_filter(array_map('trim', explode("\n", $cikti)),
        fn($s) => $s !== '' && !str_starts_with($s, 'Stack trace') && !str_starts_with($s, '#') && !str_starts_with($s, 'thrown in')));
    return $satirlar ? implode("\n", array_slice($satirlar, 0, 3)) : "yüklenemedi (çıkış kodu $kod)";
}

function phpunit_ayari(array $dosyalar, int $surum, string $yol): void
{
    global $KAYNAK, $BOOTSTRAP, $TEST_BASINA_SN;
    $x = new XMLWriter();
    $x->openUri($yol);
    $x->setIndent(true);
    $x->startDocument('1.0', 'UTF-8');
    $x->startElement('phpunit');
    $x->writeAttribute('bootstrap', $BOOTSTRAP);
    $x->writeAttribute('cacheResult', 'false');
    $x->writeAttribute('colors', 'false');
    $x->writeAttribute('defaultTimeLimit', (string) $TEST_BASINA_SN);
    $x->writeAttribute('enforceTimeLimit', 'true');
    $x->writeAttribute('beStrictAboutOutputDuringTests', 'false');
    $x->startElement('testsuites');
    $x->startElement('testsuite');
    $x->writeAttribute('name', 'codeguard');
    foreach ($dosyalar as $d) {
        $x->writeElement('file', $d);
    }
    $x->endElement();
    $x->endElement();
    // Kapsamaya giren kaynak: projenin .php dosyaları; bağımlılıklar ve kullanıcının kendi testleri hariç
    $x->startElement($surum >= 10 ? 'source' : 'coverage');
    $x->startElement('include');
    $x->startElement('directory');
    $x->writeAttribute('suffix', '.php');
    $x->text($KAYNAK);
    $x->endElement();
    $x->endElement();
    $haric = array_filter(KAPSAMA_DISI, fn($k) => is_dir("$KAYNAK/$k"));
    if ($haric) {
        $x->startElement('exclude');
        foreach ($haric as $k) {
            $x->writeElement('directory', "$KAYNAK/$k");
        }
        $x->endElement();
    }
    $x->endElement();
    $x->endElement();
    $x->endDocument();
    $x->flush();
}

/** PHPUnit'in JUnit'ini sadeleştirir (başlıktaki biçim); yüklenemeyen dosyaları "collection failure" ekler. */
function junit_duzenle(?string $ham, array $yuklenemeyen, string $hedef): void
{
    global $TESTLER, $TEST_BASINA_SN;
    $cikti = new DOMDocument('1.0', 'UTF-8');
    $cikti->formatOutput = true;
    $kok = $cikti->appendChild($cikti->createElement('testsuites'));
    $suite = $kok->appendChild($cikti->createElement('testsuite'));
    $suite->setAttribute('name', 'phpunit');
    $sayac = ['tests' => 0, 'failures' => 0, 'errors' => 0, 'skipped' => 0];
    if ($ham !== null && is_file($ham)) {
        $belge = new DOMDocument();
        if (@$belge->load($ham)) {
            foreach ($belge->getElementsByTagName('testcase') as $vaka) {
                $sinif = $vaka->getAttribute('class') ?: str_replace('.', '\\', $vaka->getAttribute('classname'));
                $yeni = $cikti->createElement('testcase');
                $yeni->setAttribute('classname', str_replace('\\', '.', $sinif));
                $yeni->setAttribute('name', $vaka->getAttribute('name'));
                $yeni->setAttribute('time', $vaka->getAttribute('time') ?: '0');
                $sayac['tests']++;
                foreach (['failure', 'error', 'skipped'] as $etiket) {
                    $alt = $vaka->getElementsByTagName($etiket)->item(0);
                    if ($alt === null) {
                        continue;
                    }
                    if ($etiket === 'skipped') {
                        $yeni->appendChild($cikti->createElement('skipped'));
                        $sayac['skipped']++;
                    } else {
                        $ileti = hata_iletisi($alt->getAttribute('type'), $alt->textContent);
                        $f = $cikti->createElement('failure');
                        $f->setAttribute('message', $ileti);
                        $f->appendChild($cikti->createTextNode(trim($alt->textContent)));
                        $yeni->appendChild($f);
                        $sayac['failures']++;
                    }
                    break;
                }
                // Süre sınırına takılan test PHPUnit 10+'da yalnızca "riskli" sayılır (JUnit'te geçmiş görünür): kaldı
                if (!$yeni->hasChildNodes() && (float) $vaka->getAttribute('time') >= $TEST_BASINA_SN - 0.05) {
                    $ileti = "Zaman aşımı: test $TEST_BASINA_SN sn içinde bitmedi ve durduruldu (sonsuz döngü ya da kilitlenme olabilir).";
                    $f = $cikti->createElement('failure');
                    $f->setAttribute('message', $ileti);
                    $f->appendChild($cikti->createTextNode($ileti));
                    $yeni->appendChild($f);
                    $sayac['failures']++;
                }
                $suite->appendChild($yeni);
            }
        }
    }
    foreach ($yuklenemeyen as $dosya => $hata) {
        // pytest'in toplama hatasıyla aynı biçim: standart.py "collection failure"ı tanır; sınıf adı dosyanın adı
        $yeni = $cikti->createElement('testcase');
        $yeni->setAttribute('classname', substr($dosya, strlen($TESTLER) + 1));
        $yeni->setAttribute('name', 'yukleme');
        $yeni->setAttribute('time', '0');
        $e = $cikti->createElement('error');
        $e->setAttribute('message', 'collection failure');
        $e->appendChild($cikti->createTextNode($hata));
        $yeni->appendChild($e);
        $suite->appendChild($yeni);
        $sayac['tests']++;
        $sayac['errors']++;
    }
    foreach ($sayac as $ad => $deger) {
        $suite->setAttribute($ad, (string) $deger);
    }
    $cikti->save($hedef);
}

/**
 * Kısa ileti: PHPUnit'in beklenti iletisi ("Failed asserting that 4 is identical to 5.") ya da istisnanın türü ve
 * iletisi ("InvalidArgumentException: Adet pozitif olmalı."). PHPUnit metninin ilk satırı testin adıdır.
 */
function hata_iletisi(string $tur, string $metin): string
{
    $satirlar = array_values(array_filter(array_map('rtrim', explode("\n", trim($metin))), fn($s) => trim($s) !== ''));
    if ($satirlar && preg_match('/^[\w\\\\]+::\w+/', $satirlar[0])) {
        array_shift($satirlar); // "Ad\DepoTest::testX" (ya da "… with data set #0")
    }
    $ileti = '';
    foreach ($satirlar as $s) {
        if (preg_match('#^/.+:\d+$#', trim($s))) {
            break; // yığın (dosya:satır) başladı
        }
        $ileti .= ($ileti === '' ? '' : "\n") . $s;
    }
    $kisa = $tur !== '' ? substr($tur, strrpos('\\' . $tur, '\\')) : '';
    $beklenti = in_array($kisa, ['ExpectationFailedException', 'AssertionFailedError', 'AssertionError', ''], true)
        || str_starts_with($ileti, 'Failed asserting');
    if (!$beklenti && !str_starts_with($ileti, $kisa . ':')) {
        $ileti = "$kisa: $ileti";
    }
    return mb_substr(trim($ileti), 0, 1500);
}

/** Cobertura'yı sadeleştirir: dosya başına tek kayıt, yollar proje köküne göre (sınıf ya da fonksiyon başına değil). */
function kapsama_duzenle(string $ham, string $hedef): bool
{
    global $KAYNAK;
    $belge = new DOMDocument();
    if (!is_file($ham) || !@$belge->load($ham)) {
        return false;
    }
    $kaynaklar = [];
    foreach ($belge->getElementsByTagName('source') as $s) {
        $kaynaklar[] = rtrim(trim($s->textContent), '/');
    }
    $dosyalar = []; // göreli yol => [satır => hits]
    foreach ($belge->getElementsByTagName('class') as $sinif) {
        $ad = $sinif->getAttribute('filename');
        $tam = str_starts_with($ad, '/') ? $ad : null;
        if ($tam === null) {
            foreach ($kaynaklar ?: [$KAYNAK] as $k) {
                if (is_file("$k/$ad")) {
                    $tam = "$k/$ad";
                    break;
                }
            }
        }
        $tam = $tam !== null ? (realpath($tam) ?: $tam) : null;
        $kok = rtrim(realpath($KAYNAK) ?: $KAYNAK, '/');
        if ($tam === null || !str_starts_with($tam, "$kok/")) {
            continue;
        }
        $goreli = substr($tam, strlen($kok) + 1);
        if (in_array(explode('/', $goreli)[0], KAPSAMA_DISI, true)) {
            continue;
        }
        foreach ($sinif->getElementsByTagName('line') as $satir) {
            $no = (int) $satir->getAttribute('number');
            $dosyalar[$goreli][$no] = max($dosyalar[$goreli][$no] ?? 0, (int) $satir->getAttribute('hits'));
        }
    }
    ksort($dosyalar);
    $cikti = new DOMDocument('1.0', 'UTF-8');
    $cikti->formatOutput = true;
    $kokE = $cikti->appendChild($cikti->createElement('coverage'));
    $kaynakE = $kokE->appendChild($cikti->createElement('sources'));
    $kaynakE->appendChild($cikti->createElement('source', $KAYNAK));
    $paket = $kokE->appendChild($cikti->createElement('packages'))->appendChild($cikti->createElement('package'));
    $paket->setAttribute('name', 'proje');
    $siniflar = $paket->appendChild($cikti->createElement('classes'));
    $kapsanan = $toplam = 0;
    foreach ($dosyalar as $yol => $satirlar) {
        ksort($satirlar);
        $k = count(array_filter($satirlar));
        $sinif = $siniflar->appendChild($cikti->createElement('class'));
        $sinif->setAttribute('name', $yol);
        $sinif->setAttribute('filename', $yol);
        $sinif->setAttribute('line-rate', $satirlar ? (string) round($k / count($satirlar), 4) : '1');
        $sinif->setAttribute('branch-rate', '0');
        $satirE = $sinif->appendChild($cikti->createElement('lines'));
        foreach ($satirlar as $no => $hits) {
            $l = $satirE->appendChild($cikti->createElement('line'));
            $l->setAttribute('number', (string) $no);
            $l->setAttribute('hits', (string) $hits);
            $l->setAttribute('branch', 'false');
        }
        $kapsanan += $k;
        $toplam += count($satirlar);
    }
    $kokE->setAttribute('line-rate', $toplam ? (string) round($kapsanan / $toplam, 4) : '1');
    $kokE->setAttribute('branch-rate', '0');
    $kokE->setAttribute('lines-covered', (string) $kapsanan);
    $kokE->setAttribute('lines-valid', (string) $toplam);
    $kokE->setAttribute('branches-covered', '0');
    $kokE->setAttribute('branches-valid', '0'); // pcov dal ölçmez: standart.py dal oranını "yok" sayar
    $cikti->save($hedef);
    return true;
}

function test(): int
{
    global $KAYNAK, $TESTLER, $CIKTI, $GECICI, $PHPUNIT;
    $durum = [];
    $baslangic = microtime(true);
    $dosyalar = glob("$TESTLER/*Test.php") ?: [];
    sort($dosyalar);
    $yuklenemeyen = [];
    foreach ($dosyalar as $d) {
        if (($hata = yukleme_hatasi($d)) !== null) {
            $yuklenemeyen[$d] = $hata;
        }
    }
    $calisacak = array_values(array_diff($dosyalar, array_keys($yuklenemeyen)));
    $durum['yukleme_sure_sn'] = round(microtime(true) - $baslangic, 2);
    $durum['yuklenemeyen'] = array_map(fn($d) => substr($d, strlen($TESTLER) + 1), array_keys($yuklenemeyen));

    $ham_junit = $ham_kapsama = null;
    if ($calisacak) {
        $surum = phpunit_ana_surum();
        $ayar = "$GECICI/codeguard-phpunit.xml";
        phpunit_ayari($calisacak, $surum, $ayar);
        $ham_junit = "$GECICI/junit-ham.xml";
        $ham_kapsama = "$GECICI/kapsama-ham.xml";
        $baslangic = microtime(true);
        [$kod] = komut([
            'php', '-d', 'pcov.enabled=1', '-d', "pcov.directory=$KAYNAK", '-d', 'memory_limit=256M',
            '-d', 'display_errors=stderr',
            $PHPUNIT, '--configuration', $ayar, '--log-junit', $ham_junit, '--coverage-cobertura', $ham_kapsama,
            '--colors=never', ...($surum >= 10 ? ['--no-progress'] : []),
        ], ['XDEBUG_MODE' => 'off'], $GECICI, true);
        $durum['phpunit_surum'] = $surum;
        $durum['phpunit_cikis_kodu'] = $kod;
        $durum['phpunit_sure_sn'] = round(microtime(true) - $baslangic, 2);
    }
    junit_duzenle($ham_junit, $yuklenemeyen, "$CIKTI/junit.xml");
    $durum['kapsama_var'] = $ham_kapsama !== null && kapsama_duzenle($ham_kapsama, "$CIKTI/kapsama.xml");
    file_put_contents("$CIKTI/durum.json", json_encode($durum, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE));
    // Testlerin geçip kalması burada hata sayılmaz; sonucu backend junit.xml'den okur
    return 0;
}

$kip = $argv[1] ?? '';
if ($kip === 'kurulum') {
    exit(kurulum());
}
if ($kip === 'test') {
    exit(test());
}
fwrite(STDERR, "Kullanım: calistir.php kurulum | test\n");
exit(2);
