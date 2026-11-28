import { useEffect, useRef, useState } from 'react'
import { X, MailCheck, TriangleAlert } from 'lucide-react'
import {
  login,
  register,
  forgotPassword,
  sifreBaglantisiKontrol,
  sifreYenile,
  githubIleGiris,
  googleIleGiris,
} from '../services/api'
import ProfileForm from './ProfileForm'
import GitHubButonu, { Ayirici } from './GitHubButonu'
import GoogleButonu from './GoogleButonu'

const EPOSTA_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const ODAK_SECICI =
  'a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])'

const BASLIK = {
  giris: 'Giriş Yap',
  kayit: 'Kayıt Ol',
  sifre: 'Şifremi Unuttum',
  sifreGonderildi: 'E-postanı kontrol et',
  yeniSifre: 'Yeni şifre belirle',
  profil: 'Profilini tamamla',
}

// Alanın altında kırmızı hata metni gösteren girdi
function Alan({ id, label, type = 'text', value, onChange, hata, autoComplete }) {
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-text-2">
        {label}
      </label>
      <input
        id={id}
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        autoComplete={autoComplete}
        aria-invalid={hata ? 'true' : 'false'}
        aria-describedby={hata ? id + '-hata' : undefined}
        className={
          'min-h-10 w-full rounded-lg border bg-surface px-3 text-sm text-text outline-none focus:border-accent ' +
          (hata ? 'border-bad' : 'border-border-strong')
        }
      />
      {hata && (
        <p id={id + '-hata'} role="alert" className="mt-1 text-sm text-bad-text">
          {hata}
        </p>
      )}
    </div>
  )
}

// Giriş / kayıt / şifre sıfırlama modalı.
// view: 'giris' | 'kayit' | 'sifre' | 'sifreGonderildi' | 'yeniSifre' | 'profil'
// 'profil': ilk girişte profil tamamlama ya da "Profilim" (kullanici prop'u ile)
// 'yeniSifre': e-postadaki bağlantıyla açılır (sifirlamaAnahtari, App.jsx adresten okur)
export default function AuthModal({
  view,
  pendingStart,
  kullanici,
  sifirlamaAnahtari,
  onViewChange,
  onClose,
  onSuccess,
  onProfilKaydet,
}) {
  const [ad, setAd] = useState('')
  const [eposta, setEposta] = useState('')
  const [sifre, setSifre] = useState('')
  const [sifreTekrar, setSifreTekrar] = useState('')
  // Yeni şifre ekranı: bağlantının ait olduğu hesap (maskeli) ya da bağlantı hatası
  const [baglanti, setBaglanti] = useState({ durum: 'kontrol', eposta: '', hata: '' })
  const [hatalar, setHatalar] = useState({})
  const [bekliyor, setBekliyor] = useState(false)
  const [githubBekliyor, setGithubBekliyor] = useState(false)
  const [googleBekliyor, setGoogleBekliyor] = useState(false)
  // Bir giriş yolu beklerken diğerleri pasif
  const mesgul = bekliyor || githubBekliyor || googleBekliyor
  const kutuRef = useRef(null)

  // Görünüm değişince hataları temizle, ilk input'a odaklan
  useEffect(() => {
    setHatalar({})
    const ilk = kutuRef.current?.querySelector('input')
    if (ilk) ilk.focus()
    else kutuRef.current?.querySelector('button')?.focus()
  }, [view])

  // Yeni şifre ekranı açılınca bağlantı hâlâ geçerli mi?
  useEffect(() => {
    if (view !== 'yeniSifre') return
    let iptal = false
    setBaglanti({ durum: 'kontrol', eposta: '', hata: '' })
    sifreBaglantisiKontrol(sifirlamaAnahtari)
      .then((r) => !iptal && setBaglanti({ durum: 'gecerli', eposta: r.eposta, hata: '' }))
      .catch((e) => !iptal && setBaglanti({ durum: 'gecersiz', eposta: '', hata: e?.message || 'Bağlantı geçersiz.' }))
    return () => {
      iptal = true
    }
  }, [view, sifirlamaAnahtari])

  // ESC kapatır; Tab odağı modal içinde tutar
  useEffect(() => {
    function tus(e) {
      if (e.key === 'Escape') {
        onClose()
        return
      }
      if (e.key !== 'Tab' || !kutuRef.current) return
      const liste = [...kutuRef.current.querySelectorAll(ODAK_SECICI)]
      if (liste.length === 0) return
      const ilk = liste[0]
      const son = liste[liste.length - 1]
      const aktif = document.activeElement
      if (!kutuRef.current.contains(aktif)) {
        e.preventDefault()
        ilk.focus()
      } else if (e.shiftKey && aktif === ilk) {
        e.preventDefault()
        son.focus()
      } else if (!e.shiftKey && aktif === son) {
        e.preventDefault()
        ilk.focus()
      }
    }
    document.addEventListener('keydown', tus)
    return () => document.removeEventListener('keydown', tus)
  }, [onClose])

  function dogrula() {
    const h = {}
    if (view === 'yeniSifre') {
      if (!sifre) h.sifre = 'Yeni şifre boş bırakılamaz.'
      else if (sifre.length < 8) h.sifre = 'Şifre en az 8 karakter olmalı.'
      if (sifre && sifreTekrar !== sifre) h.sifreTekrar = 'Şifreler aynı değil.'
      return h
    }
    if (view === 'kayit' && !ad.trim()) h.ad = 'Ad Soyad boş bırakılamaz.'
    if (!eposta.trim()) h.eposta = 'E-posta boş bırakılamaz.'
    else if (!EPOSTA_RE.test(eposta.trim())) h.eposta = 'Geçerli bir e-posta adresi gir.'
    if (view !== 'sifre') {
      if (!sifre) h.sifre = 'Şifre boş bırakılamaz.'
      else if (sifre.length < 8) h.sifre = 'Şifre en az 8 karakter olmalı.'
    }
    return h
  }

  async function gonder(e) {
    e.preventDefault()
    if (mesgul) return
    const h = dogrula()
    setHatalar(h)
    if (Object.keys(h).length > 0) return
    setBekliyor(true)
    try {
      const mail = eposta.trim()
      if (view === 'yeniSifre') onSuccess(await sifreYenile(sifirlamaAnahtari, sifre))
      else if (view === 'giris') onSuccess(await login(mail, sifre))
      else if (view === 'kayit') onSuccess(await register(ad.trim(), mail, sifre))
      else {
        await forgotPassword(mail)
        setBekliyor(false)
        onViewChange('sifreGonderildi')
      }
    } catch (err) {
      // Gerçek backend'in mesajı (ör. "E-posta ya da şifre hatalı.") gösterilir
      setHatalar({ genel: err?.message || 'Bir hata oluştu. Lütfen tekrar dene.' })
      setBekliyor(false)
    }
  }

  // GitHub ile giriş/kayıt: hesap yoksa backend oluşturur, sonrası e-postayla girişle aynı (onSuccess)
  async function githubIle() {
    if (mesgul) return
    setHatalar({})
    setGithubBekliyor(true)
    try {
      onSuccess(await githubIleGiris())
    } catch (err) {
      setHatalar({ github: err?.message || 'GitHub ile giriş yapılamadı. Lütfen tekrar dene.' })
      setGithubBekliyor(false)
    }
  }

  // Google ile giriş/kayıt: aynı doğrulanmış e-postayla açılmış hesap varsa backend ona bağlar
  async function googleIle() {
    if (mesgul) return
    setHatalar({})
    setGoogleBekliyor(true)
    try {
      onSuccess(await googleIleGiris())
    } catch (err) {
      setHatalar({ google: err?.message || 'Google ile giriş yapılamadı. Lütfen tekrar dene.' })
      setGoogleBekliyor(false)
    }
  }

  const linkSinif = 'font-medium text-ai-text hover:underline'

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-overlay p-4"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div
        ref={kutuRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="auth-baslik"
        className="relative max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-3xl shadow-kart border border-border bg-surface p-6 shadow-xl"
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Kapat"
          className="absolute right-3 top-3 flex h-10 w-10 items-center justify-center rounded-lg text-muted hover:bg-soft"
        >
          <X size={18} />
        </button>

        <h2 id="auth-baslik" className="mb-4 pr-10 text-xl font-semibold text-text">
          {view === 'profil' && kullanici?.profilTamam ? 'Profilim' : BASLIK[view]}
        </h2>

        {(view === 'giris' || view === 'profil') && pendingStart && (
          <p className="mb-4 rounded-lg border border-ai-border bg-ai-bg px-3 py-2 text-sm text-ai-text">
            {view === 'giris'
              ? 'Testi başlatmak için giriş yapmalısın. Seçimlerin kaybolmaz.'
              : 'Profilini tamamlayınca test otomatik başlayacak.'}
          </p>
        )}

        {view === 'profil' ? (
          <ProfileForm kullanici={kullanici} onKaydet={onProfilKaydet} />
        ) : view === 'sifreGonderildi' ? (
          <div className="space-y-4">
            <p className="flex items-start gap-2 text-sm text-text-2">
              <MailCheck size={18} className="mt-0.5 shrink-0 text-ok-text" />
              <span>
                Bu e-postayla bir hesap varsa şifre sıfırlama bağlantısı gönderdik. Gelen kutunu, gelmediyse gereksiz
                (spam) klasörünü kontrol et. Bağlantı 30 dakika geçerli.
              </span>
            </p>
            <button
              type="button"
              onClick={() => onViewChange('giris')}
              className="min-h-10 w-full rounded-lg bg-accent px-4 text-sm font-medium text-white hover:opacity-90"
            >
              Girişe dön
            </button>
          </div>
        ) : view === 'yeniSifre' ? (
          baglanti.durum === 'gecersiz' ? (
            <div className="space-y-4">
              <p role="alert" className="flex items-start gap-2 text-sm text-bad-text">
                <TriangleAlert size={18} className="mt-0.5 shrink-0" aria-hidden="true" />
                {baglanti.hata}
              </p>
              <button
                type="button"
                onClick={() => onViewChange('sifre')}
                className="min-h-10 w-full rounded-lg bg-accent px-4 text-sm font-medium text-white hover:opacity-90"
              >
                Yeni bağlantı iste
              </button>
            </div>
          ) : (
            <form onSubmit={gonder} noValidate className="space-y-4">
              <p className="text-sm text-text-2" aria-live="polite">
                {baglanti.durum === 'kontrol' ? (
                  'Bağlantı kontrol ediliyor…'
                ) : (
                  <>
                    <span className="font-medium text-text">{baglanti.eposta}</span> hesabı için yeni şifreni belirle.
                    Diğer cihazlardaki oturumların kapanacak.
                  </>
                )}
              </p>
              <Alan
                id="auth-yeni-sifre"
                label="Yeni şifre"
                type="password"
                value={sifre}
                onChange={setSifre}
                hata={hatalar.sifre}
                autoComplete="new-password"
              />
              <Alan
                id="auth-yeni-sifre-tekrar"
                label="Yeni şifre (tekrar)"
                type="password"
                value={sifreTekrar}
                onChange={setSifreTekrar}
                hata={hatalar.sifreTekrar}
                autoComplete="new-password"
              />
              {hatalar.genel && (
                <p role="alert" className="text-sm text-bad-text">
                  {hatalar.genel}
                </p>
              )}
              <button
                type="submit"
                disabled={mesgul || baglanti.durum !== 'gecerli'}
                className="min-h-10 w-full rounded-lg bg-accent px-4 text-sm font-medium text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {bekliyor ? 'Bekleniyor…' : 'Şifreyi kaydet ve giriş yap'}
              </button>
            </form>
          )
        ) : (
          <form onSubmit={gonder} noValidate className="space-y-4">
            {(view === 'giris' || view === 'kayit') && (
              <>
                {/* Geniş ekranda yan yana, dar ekranda alt alta */}
                <div className="grid gap-3 sm:grid-cols-2">
                  <GitHubButonu onClick={githubIle} bekliyor={githubBekliyor} disabled={mesgul} />
                  <GoogleButonu
                    metin={view === 'kayit' ? 'Google ile Kaydol' : 'Google ile Giriş Yap'}
                    onClick={googleIle}
                    bekliyor={googleBekliyor}
                    disabled={mesgul}
                  />
                </div>
                {(hatalar.github || hatalar.google) && (
                  <p role="alert" className="text-sm text-bad-text">
                    {hatalar.github || hatalar.google}
                  </p>
                )}
                <Ayirici />
              </>
            )}
            {view === 'sifre' && (
              <p className="text-sm text-text-2">
                E-posta adresini gir, sana şifre sıfırlama bağlantısı gönderelim.
              </p>
            )}
            {view === 'kayit' && (
              <Alan id="auth-ad" label="Ad Soyad" value={ad} onChange={setAd} hata={hatalar.ad} autoComplete="name" />
            )}
            <Alan
              id="auth-eposta"
              label="E-posta"
              type="email"
              value={eposta}
              onChange={setEposta}
              hata={hatalar.eposta}
              autoComplete="email"
            />
            {view !== 'sifre' && (
              <Alan
                id="auth-sifre"
                label="Şifre"
                type="password"
                value={sifre}
                onChange={setSifre}
                hata={hatalar.sifre}
                autoComplete={view === 'giris' ? 'current-password' : 'new-password'}
              />
            )}
            {hatalar.genel && (
              <p role="alert" className="text-sm text-bad-text">
                {hatalar.genel}
              </p>
            )}
            <button
              type="submit"
              disabled={mesgul}
              className="min-h-10 w-full rounded-lg bg-accent px-4 text-sm font-medium text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {bekliyor
                ? 'Bekleniyor…'
                : view === 'giris'
                  ? 'Giriş Yap'
                  : view === 'kayit'
                    ? 'Kayıt Ol'
                    : 'Bağlantı Gönder'}
            </button>

            <div className="flex flex-col gap-1 text-center text-sm text-text-2">
              {view === 'giris' && (
                <>
                  <button type="button" onClick={() => onViewChange('sifre')} className={linkSinif}>
                    Şifremi unuttum
                  </button>
                  <span>
                    Hesabın yok mu?{' '}
                    <button type="button" onClick={() => onViewChange('kayit')} className={linkSinif}>
                      Kayıt ol
                    </button>
                  </span>
                </>
              )}
              {view === 'kayit' && (
                <span>
                  Zaten hesabın var mı?{' '}
                  <button type="button" onClick={() => onViewChange('giris')} className={linkSinif}>
                    Giriş yap
                  </button>
                </span>
              )}
              {view === 'sifre' && (
                <button type="button" onClick={() => onViewChange('giris')} className={linkSinif}>
                  Girişe dön
                </button>
              )}
            </div>
          </form>
        )}
      </div>
    </div>
  )
}
