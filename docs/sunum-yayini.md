# Sunum yayını: Vercel'deki site + bu bilgisayardaki backend (Cloudflare Quick Tunnel)

Sunumda https://code-guard-rose.vercel.app gerçek test motoruyla çalışır. Backend (Docker, PostgreSQL, Gemini)
Kadir'in bilgisayarında çalışır; Cloudflare Quick Tunnel ona geçici, herkese açık bir HTTPS adresi verir; Vercel'deki
site bu adrese bağlanır. Hesap ve alan adı gerekmez, ücretsizdir. Karar ve seçenekler: proje belgeleri 30 ve 60.

```
Tarayıcı → Vercel'deki site → (VITE_API_URL) → https://….trycloudflare.com → bu bilgisayar (127.0.0.1:8000)
```

## Bir kez
1. Cloudflare'in tünel programını kur (PowerShell): `winget install --id Cloudflare.cloudflared`.
   Yeni bir PowerShell penceresi aç, `cloudflared --version` ile denetle.
2. `backend/.env`'e (`notepad .env`) iki satır ekle:
   ```
   EK_SITE_ADRESLERI=https://code-guard-rose.vercel.app
   KAYIT_IZINLI_EPOSTALAR=hoca@ornek.edu.tr,kadir@...,humeyra@...
   ```
   - `EK_SITE_ADRESLERI`: Vercel'deki sitenin bu backend'e istek atmasına izin verir (CORS).
   - `KAYIT_IZINLI_EPOSTALAR`: tünel açıkken backend internetten erişilebilir; yalnızca listedeki e-postalar yeni
     hesap açabilir (var olan hesaplar etkilenmez). Hoca / jüri siteyi deneyecekse e-postaları buraya eklenir.

## Her sunumda
1. Docker Desktop açık; `backend` klasöründe `.venv\Scripts\activate`, `docker compose up -d`.
2. Backend: `uvicorn app.main:app --reload-dir app --reload --port 8000` (pencere açık kalır).
3. Yeni bir PowerShell penceresinde tünel: `cloudflared tunnel --url http://127.0.0.1:8000`.
   Çıktıdaki `https://<rastgele-sözcükler>.trycloudflare.com` adresini kopyala (her açılışta değişir).
   Denetle: tarayıcıda `<adres>/saglik` → `{"durum": "ok"}` benzeri bir yanıt.
4. Vercel → proje → Settings → Environment Variables → `VITE_API_URL` = tünel adresi (Production) → Deployments →
   son dağıtım → Redeploy (~1 dk). Vite adresi derlemede gömdüğü için Redeploy şart.
5. https://code-guard-rose.vercel.app → e-posta ve şifreyle giriş → test (örnek proje ya da kod yükleme).

## Sunumdan sonra
- Tüneli kapat (pencerede Ctrl+C). Tünel sunum dışında açık bırakılmaz.
- Vercel'de `VITE_API_URL`'i sil → Redeploy: site örnek verili (mock) hâline döner.

## Sınırlar
- **Vercel'deki sitede GitHub ve Google ile giriş ve GitHub sekmesi çalışmaz** (geri dönüş adresleri `localhost:8000`'e
  kayıtlı, sonuç yalnızca `FRONTEND_URL`'e iletilir). E-posta ve şifreyle giriş kullanılır.
- Quick Tunnel deneme amaçlıdır: çalışma süresi garantisi yok, aynı anda en çok 200 istek. Canlı akış WebSocket'le
  gelir (`wss://`); ilk denemede doğrulanır.
- Hesaplar ve geçmiş testler bu bilgisayarın veritabanındadır.
- Gemini: ücretsiz katmanda gönderilen kod Google ürünlerini geliştirmek için kullanılabilir; sunumda yalnızca örnek
  ya da açık kaynak kod kullanılır (ücretli anahtarda bu sorun yok).
- Bilgisayar uykuya geçerse tünel kopar: sunum boyunca güç ayarlarında uyku kapalı olsun.

## Sorun çıkarsa
- Site "Sunucuya ulaşılamadı" diyorsa: tünel penceresi açık mı, `<adres>/saglik` açılıyor mu, Vercel'deki adres
  güncel mi (tünel yeniden açıldıysa adres değişmiştir → `VITE_API_URL` + Redeploy).
- Tarayıcı konsolunda CORS hatası: `.env`'deki `EK_SITE_ADRESLERI` sitenin adresiyle birebir aynı mı (sonunda `/`
  olmadan), uvicorn yeniden başlatıldı mı.
- Kayıtta "yalnızca davetli e-postalarla" mesajı: e-postayı `KAYIT_IZINLI_EPOSTALAR`'a ekle, uvicorn'u yeniden başlat.
- Yedek: `localhost` üzerinden canlı demo (backend + `npm run dev`) ve önceden alınmış ekran kaydı.
