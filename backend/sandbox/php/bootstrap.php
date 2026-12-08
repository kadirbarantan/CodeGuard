<?php
/**
 * CodeGuard PHP sandbox'ı: PHPUnit'in testlerden önce yüklediği dosya (bootstrap).
 *
 * Kullanıcının kodunu testlere açar; kullanıcının composer.json'una ya da kendi autoload ayarına güvenmeden:
 * 1. Projenin bağımlılıkları (kurulumda /bagimliliklar/vendor'a kurulduysa) Composer'ın yükleyicisiyle.
 * 2. Projenin sınıfları (class, interface, trait, enum) /kaynak taranarak çıkarılan bir sınıf haritasıyla:
 *    PSR-4 olsun olmasın, composer.json olsun olmasın çalışır.
 * 3. Yalnızca fonksiyon tanımlayan dosyalar (üst düzeyde çalışan kod yoksa) ve composer.json'daki
 *    autoload.files önceden yüklenir: düz fonksiyonlar sınıf gibi otomatik yüklenemez.
 * Üst düzeyde çalışan kodu olan dosyalar (index.php gibi giriş noktaları) önceden yüklenmez.
 */

$kaynak = getenv('CODEGUARD_KAYNAK') ?: '/kaynak';
$bagimliliklar = getenv('CODEGUARD_BAGIMLILIKLAR') ?: '/bagimliliklar';

if (is_file("$bagimliliklar/vendor/autoload.php")) {
    require_once "$bagimliliklar/vendor/autoload.php";
}

/** Taranmayan klasörler: bağımlılıklar, testler, sürüm denetimi ve önbellekler. */
const CODEGUARD_HARIC = ['vendor', 'tests', 'test', 'node_modules', '.git', 'cache', 'storage', 'var'];

function codeguard_php_dosyalari(string $kok): array
{
    $dosyalar = [];
    $yineleyici = new RecursiveIteratorIterator(
        new RecursiveCallbackFilterIterator(
            new RecursiveDirectoryIterator($kok, FilesystemIterator::SKIP_DOTS),
            function (SplFileInfo $dosya) {
                if ($dosya->isDir()) {
                    return !in_array(strtolower($dosya->getFilename()), CODEGUARD_HARIC, true)
                        && !str_starts_with($dosya->getFilename(), '.');
                }
                return strtolower($dosya->getExtension()) === 'php' && !$dosya->isLink();
            }
        )
    );
    foreach ($yineleyici as $dosya) {
        $dosyalar[] = $dosya->getPathname();
    }
    sort($dosyalar);
    return $dosyalar;
}

/**
 * Bir dosyanın üst düzey tanımları: ['siniflar' => [tam ad...], 'fonksiyon' => bool, 'calisan_kod' => bool].
 * Üst düzey: süslü parantez derinliği 0 (ad alanı bloğunun içi de üst düzey sayılır).
 */
function codeguard_tanimlar(string $yol): array
{
    $sonuc = ['siniflar' => [], 'fonksiyon' => false, 'calisan_kod' => false];
    $kod = @file_get_contents($yol);
    if ($kod === false) {
        return $sonuc;
    }
    try {
        $belirtecler = token_get_all($kod, TOKEN_PARSE);
    } catch (Throwable) {
        return $sonuc; // sözdizimi hatalı dosya: yüklenmez
    }
    $ad_alani = '';
    $derinlik = 0;
    $ad_alani_bloklari = []; // ad alanı bloğu açan süslü parantezlerin derinlikleri
    $sayi = count($belirtecler);
    $calisan = [T_VARIABLE, T_ECHO, T_PRINT, T_IF, T_FOR, T_FOREACH, T_WHILE, T_DO, T_SWITCH, T_EXIT, T_RETURN,
                T_NEW, T_INCLUDE, T_INCLUDE_ONCE, T_REQUIRE, T_REQUIRE_ONCE, T_EVAL, T_STATIC, T_UNSET, T_TRY, T_THROW];
    for ($i = 0; $i < $sayi; $i++) {
        $b = $belirtecler[$i];
        if (is_string($b)) {
            if ($b === '{') {
                $derinlik++;
            } elseif ($b === '}') {
                if (end($ad_alani_bloklari) === $derinlik) {
                    array_pop($ad_alani_bloklari);
                }
                $derinlik--;
            }
            continue;
        }
        [$tur, $metin] = $b;
        if ($tur === T_CURLY_OPEN || $tur === T_DOLLAR_OPEN_CURLY_BRACES) {
            $derinlik++;
            continue;
        }
        $ust_duzey = $derinlik === 0 || ($ad_alani_bloklari && end($ad_alani_bloklari) === $derinlik);
        if ($tur === T_NAMESPACE && $ust_duzey) {
            $ad = '';
            for ($j = $i + 1; $j < $sayi; $j++) {
                $x = $belirtecler[$j];
                if (is_array($x) && in_array($x[0], [T_NAME_QUALIFIED, T_STRING, T_NAME_FULLY_QUALIFIED], true)) {
                    $ad .= $x[1];
                } elseif ($x === '{') {
                    $ad_alani_bloklari[] = $derinlik + 1;
                    break;
                } elseif ($x === ';') {
                    break;
                }
            }
            $ad_alani = trim($ad, '\\');
            continue;
        }
        if (!$ust_duzey) {
            continue;
        }
        if (in_array($tur, [T_CLASS, T_INTERFACE, T_TRAIT, T_ENUM], true)) {
            // "Foo::class" ve "new class" sınıf bildirimi değildir
            $onceki = $i - 1;
            while ($onceki >= 0 && is_array($belirtecler[$onceki]) && $belirtecler[$onceki][0] === T_WHITESPACE) {
                $onceki--;
            }
            if ($onceki >= 0 && (is_array($belirtecler[$onceki])
                    && in_array($belirtecler[$onceki][0], [T_DOUBLE_COLON, T_NEW], true))) {
                continue;
            }
            for ($j = $i + 1; $j < $sayi; $j++) {
                if (is_array($belirtecler[$j]) && $belirtecler[$j][0] === T_STRING) {
                    $sonuc['siniflar'][] = ($ad_alani !== '' ? "$ad_alani\\" : '') . $belirtecler[$j][1];
                    break;
                }
                if (is_string($belirtecler[$j])) {
                    break;
                }
            }
        } elseif ($tur === T_FUNCTION) {
            $sonuc['fonksiyon'] = true;
        } elseif (in_array($tur, $calisan, true)
            || ($tur === T_INLINE_HTML && trim($metin) !== '')
            || ($tur === T_STRING && ($belirtecler[$i + 1] ?? null) === '(')) {
            $sonuc['calisan_kod'] = true;
        }
    }
    return $sonuc;
}

$codeguard_sinif_haritasi = [];
$codeguard_fonksiyon_dosyalari = [];
if (is_dir($kaynak)) {
    foreach (codeguard_php_dosyalari($kaynak) as $yol) {
        $t = codeguard_tanimlar($yol);
        foreach ($t['siniflar'] as $sinif) {
            $codeguard_sinif_haritasi[strtolower($sinif)] ??= $yol;
        }
        if ($t['fonksiyon'] && !$t['calisan_kod'] && !$t['siniflar']) {
            $codeguard_fonksiyon_dosyalari[] = $yol;
        }
    }
}

spl_autoload_register(function (string $sinif) use ($codeguard_sinif_haritasi) {
    $yol = $codeguard_sinif_haritasi[strtolower(ltrim($sinif, '\\'))] ?? null;
    if ($yol !== null) {
        require_once $yol;
    }
});

// composer.json'daki autoload.files (yardımcı fonksiyon dosyaları) ve yalnızca fonksiyon tanımlayan dosyalar
$composer = is_file("$kaynak/composer.json") ? json_decode((string) file_get_contents("$kaynak/composer.json"), true) : null;
foreach ((array) ($composer['autoload']['files'] ?? []) as $dosya) {
    if (is_string($dosya) && is_file("$kaynak/$dosya") && !str_contains($dosya, '..')) {
        require_once "$kaynak/$dosya";
    }
}
foreach ($codeguard_fonksiyon_dosyalari as $yol) {
    require_once $yol;
}
unset($kaynak, $bagimliliklar, $composer, $codeguard_fonksiyon_dosyalari);
