// Test konfigürasyonu kartı: girdi (kod ya da URL), alan/dil/tür seçimi ve başlat butonu.
import { Loader2, Play, ShieldCheck, TriangleAlert } from 'lucide-react'
import GirdiSecici, { GirdiSekmeleri } from './GirdiSecici'
import Secici from './Secici'
import TurSecici from './TurSecici'
import StratejiOnizleme, { PlanOzeti } from './StratejiOnizleme'
import {
  ALANLAR,
  GELISTIRILIYOR_NOTU,
  alanAktif,
  arayuzVar,
  arayuzDesteklenir,
  pythonDesteklenir,
  turDuzelt,
  turListesi,
  urlGecerli,
  denetimVar,
} from '../../config/testStratejileri'

// Profil varsayılanından gelen değerin yanında görünen küçük etiket
function ProfilEtiketi() {
  return (
    <span className="ml-2 rounded-full bg-ai-bg px-2 py-0.5 text-xs font-medium text-ai-text">Profilinden</span>
  )
}

const girdiSinifi =
  'min-h-11 w-full rounded-xl border border-border-strong bg-surface px-3 text-sm text-text shadow-sm outline-none focus:border-accent focus:ring-2 focus:ring-ai-border disabled:opacity-50'

// Test alanı seçenekleri: şimdilik yalnızca Web aktif, diğerleri gelecek çalışma
const ALAN_SECENEKLERI = Object.entries(ALANLAR).map(([deger, a]) => ({
  deger,
  ad: deger === 'diger' ? 'Diğer…' : a.ad,
  pasif: !alanAktif(deger),
  rozet: alanAktif(deger) ? null : 'Yakında',
  ipucu: GELISTIRILIYOR_NOTU,
}))

// onGirisYapildi / onKullaniciGuncelle / onGirisAc: GitHub sekmesindeki bağlanma adımları için (App'ten)
// baslatiliyor: başlatma isteği sürüyor; baslatmaHatasi: başlatılamadı ya da test yarıda kaldı (butonun altında kalır)
export default function ConfigCard({
  config,
  onChange,
  user,
  onStart,
  onGirisYapildi,
  onKullaniciGuncelle,
  onGirisAc,
  yanYana = false,
  baslatiliyor = false,
  baslatmaHatasi = '',
}) {
  const alan = config.alan
  const urlModu = config.kaynak === 'url'
  const sadeceBirim = !arayuzDesteklenir(alan)
  const profil = user?.profilTamam ? user : null
  const komutGerek = !urlModu && (arayuzVar(config.tur) || denetimVar(config.tur))
  const g = config.github
  // GitHub: en az bir dosya seçili, bağlam hesaplanmış ve sınır aşılmamış olmalı
  const githubHazir = Boolean(user?.github?.repoErisimi && g?.secilenler?.length && !g.hesaplaniyor && !g.sinirAsildi)
  const turSecili = turListesi(config.tur).length > 0
  const girdiHazir = urlModu ? urlGecerli(config.url) : config.kaynak === 'github' ? githubHazir : Boolean(config.dosya)
  const hazir = turSecili && girdiHazir

  const dilSecenekleri = [
    { deger: 'python', ad: 'Python', pasif: !pythonDesteklenir(alan) },
    { deger: 'csharp', ad: 'C#' },
    { deger: 'js', ad: 'JavaScript / TypeScript' },
    { deger: 'php', ad: 'PHP', rozet: 'Yeni' },
  ]

  // Değişikliği uygula, sonra alan ve girdi kurallarına göre düzelt
  function guncelle(degisim) {
    const c = { ...config, ...degisim }
    if (!alanAktif(c.alan)) c.alan = 'web'
    if (!pythonDesteklenir(c.alan) && c.dil === 'python') c.dil = 'js'
    // Tür listesi: URL'de birim, Oyun/Mobilde birim dışı türler çıkar; hepsi düşerse uygun tek tür seçilir
    c.tur = turDuzelt(c.tur, c.alan, c.kaynak)
    onChange(c)
  }

  // GitHub sekmesi seçimi: ardışık güncellemeler (repo → dal → bağlam) birbirini ezmesin diye fonksiyonel güncelleme
  function githubGuncelle(degisim) {
    onChange((c) => ({ ...c, github: { ...(c.github || {}), ...degisim } }))
  }

  return (
    <section id="test-baslat" className={'scroll-mt-24 ' + (yanYana ? 'relative isolate' : 'mx-auto w-full max-w-7xl px-4 sm:px-6')}>
      {/* Yan yana düzende kartın arkasında yumuşak renkli parıltı */}
      {yanYana && (
        <div aria-hidden="true" className="pointer-events-none absolute -inset-5 -z-10 rounded-[2.75rem] bg-gradient-to-br from-accent/50 via-accent-3/35 to-ok/20 opacity-80 blur-3xl" />
      )}
      <div
        className={
          'rounded-3xl border bg-surface ' +
          (yanYana ? 'border-accent/40 ring-4 ring-accent/10 shadow-vurgu' : 'border-border shadow-kart')
        }
      >
        {/* Pencere başlığı: kart bir geliştirici aracı penceresi gibi; sağda girdi sekmeleri */}
        <div className="flex flex-col gap-3 rounded-t-3xl border-b border-border bg-soft/70 px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div className="flex items-center gap-3">
            <span className="flex items-center gap-1.5" aria-hidden="true">
              <span className="h-3 w-3 rounded-full bg-pencere-1" />
              <span className="h-3 w-3 rounded-full bg-pencere-2" />
              <span className="h-3 w-3 rounded-full bg-pencere-3" />
            </span>
            <span className="h-4 w-px bg-border-strong" aria-hidden="true" />
            <h2 className={yanYana ? 'text-lg font-extrabold text-text' : 'text-base font-bold text-text'}>Ajanı Görevlendir</h2>
          </div>
          <GirdiSekmeleri kaynak={config.kaynak} onKaynak={(kaynak) => guncelle({ kaynak })} />
        </div>

        <div className={'grid gap-6 p-4 sm:p-6 ' + (yanYana ? '' : 'lg:grid-cols-12 lg:p-7')}>
          {/* Sol (ana iş): kod girdisi ve test ayarları tek alanda, altında Başlat */}
          <div className={'min-w-0 space-y-5 ' + (yanYana ? '' : 'lg:col-span-8')}>
            {/* Kart içinde ikinci bir çerçeveli kart yok: girdi ve ayarlar ince bir çizgiyle ayrılır */}
            <div className="space-y-5">
            <GirdiSecici
              kaynak={config.kaynak}
              dosya={config.dosya}
              url={config.url}
              onDosya={(d) => guncelle(d?.ornek ? { dosya: d, dil: d.dil } : { dosya: d })}
              onUrl={(url) => guncelle({ url })}
              github={config.github}
              githubProps={{
                user,
                tur: config.tur,
                onGithub: githubGuncelle,
                onGirisYapildi,
                onKullaniciGuncelle,
                onGirisAc,
              }}
            />

            <div className="space-y-4 border-t border-border pt-5">
              <div className="grid gap-4 sm:grid-cols-2">
                <Secici
                  etiket={<>Test alanı{profil && profil.meslek === alan && <ProfilEtiketi />}</>}
                  deger={alan}
                  secenekler={ALAN_SECENEKLERI}
                  onSec={(a) => guncelle({ alan: a })}
                />
                {urlModu ? (
                  <div>
                    <span className="mb-1 block text-sm font-medium text-text-2">Dil</span>
                    <p className="flex min-h-11 items-center rounded-xl border border-dashed border-border-strong px-3 text-sm text-muted">
                      Canlı site test edileceği için dil seçimi gerekmez
                    </p>
                  </div>
                ) : (
                  <Secici
                    etiket={<>Dil{profil && profil.diller.includes(config.dil) && <ProfilEtiketi />}</>}
                    deger={config.dil}
                    secenekler={dilSecenekleri}
                    onSec={(dil) => guncelle({ dil })}
                  />
                )}
              </div>

              <TurSecici tur={config.tur} kaynak={config.kaynak} sadeceBirim={sadeceBirim} onSec={(tur) => guncelle({ tur })} />

              {alan === 'diger' && (
                <div>
                  <label htmlFor="digerMetin" className="mb-1 block text-sm font-medium text-text-2">Alanını kısaca yaz</label>
                  <input
                    id="digerMetin"
                    type="text"
                    maxLength={100}
                    value={config.digerMetin}
                    onChange={(e) => guncelle({ digerMetin: e.target.value })}
                    className={girdiSinifi}
                  />
                </div>
              )}

              {komutGerek && (
                <div>
                  <label htmlFor="komut" className="mb-1 block text-sm font-medium text-text-2">
                    Başlatma komutu (isteğe bağlı, boş bırakırsan otomatik bulunur)
                  </label>
                  <input
                    id="komut"
                    type="text"
                    placeholder={config.dil === 'php' ? 'php artisan serve' : 'uvicorn main:app'}
                    value={config.baslatmaKomutu}
                    onChange={(e) => guncelle({ baslatmaKomutu: e.target.value })}
                    className={`${girdiSinifi} font-mono`}
                  />
                </div>
              )}
            </div>
            </div>

            {/* Yan yana düzende plan, Başlat'ın hemen üstünde kısa özet olarak */}
            {yanYana && <PlanOzeti config={config} />}

            {/* Başlat: ayarların hemen altında, sabit yerinde */}
            <div>
              <button
                type="button"
                disabled={!hazir}
                aria-busy={baslatiliyor || undefined}
                onClick={() => {
                  if (!baslatiliyor) onStart(config) // istek sürerken ikinci tıklama yeni test açmasın
                }}
                className="flex min-h-13 w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-accent to-accent-2 px-4 py-3.5 text-lg font-bold text-white shadow-kart transition-[filter] hover:brightness-110 disabled:cursor-not-allowed disabled:from-soft disabled:to-soft disabled:text-muted aria-busy:cursor-wait"
              >
                {baslatiliyor ? (
                  <>
                    <Loader2 size={18} className="animate-spin" aria-hidden="true" />
                    Başlatılıyor…
                  </>
                ) : (
                  <>
                    <Play size={18} className="fill-current" aria-hidden="true" />
                    Testi Başlat
                  </>
                )}
              </button>
              {/* Başlatılamadıysa ya da test yarıda kaldıysa nedeni: kullanıcı seçimini değiştirene kadar görünür */}
              {baslatmaHatasi && (
                <p
                  role="alert"
                  className="mt-3 flex items-start gap-2 rounded-lg border border-bad bg-bad-bg px-3 py-2 text-left text-sm text-bad-text"
                >
                  <TriangleAlert size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
                  <span>{baslatmaHatasi}</span>
                </p>
              )}
              {(!hazir || !user) && (
                <p className="mt-2 text-center text-xs text-muted">
                  {/* Önce girdi, sonra test türü istenir */}
                  {!girdiHazir
                    ? urlModu
                      ? 'Başlatmak için sitenin adresini gir.'
                      : config.kaynak === 'github'
                        ? 'Başlatmak için repodan en az bir dosya seç.'
                        : 'Başlatmak için önce kodunu ekle.'
                    : !turSecili
                      ? 'Başlatmak için en az bir test türü seç.'
                      : 'Testi başlatmak için giriş yapman istenecek.'}
                </p>
              )}
              {/* Güven notu: karar anında kodun nasıl korunduğu (ayrıntı ana sayfadaki bölümde) */}
              <p className="mt-2 flex items-center justify-center gap-1.5 text-center text-xs text-muted">
                <ShieldCheck size={13} className="shrink-0 text-ok-text" aria-hidden="true" />
                <span>
                  Kodun dış ağa kapalı bir ortamda test edilir, değiştirilmez.{' '}
                  <a href="#kod-guvenligi" className="font-medium text-ai-text underline-offset-2 hover:underline">
                    Nasıl korunur?
                  </a>
                </span>
              </p>
            </div>
          </div>

          {/* Sağ (ikincil): seçime göre değişen plan önizlemesi; geniş ekranda kaydırırken yanında kalır */}
          {!yanYana && (
            <aside className="min-w-0 lg:col-span-4">
              <div className="lg:sticky lg:top-24">
                <StratejiOnizleme config={config} sade />
              </div>
            </aside>
          )}
        </div>
      </div>
    </section>
  )
}
