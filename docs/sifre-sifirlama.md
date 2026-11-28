# Şifre sıfırlama

Giriş penceresindeki **"Şifremi unuttum"** e-postayla tek kullanımlık bir bağlantı gönderir. Bağlantı açılınca sitede **"Yeni şifre belirle"** ekranı çıkar. Şifre kaydedilince kullanıcı giriş yapmış olur.

## Akış
1. Kullanıcı e-postasını yazar. Site `POST /auth/sifre-sifirla` gönderir ve yanıt her durumda aynıdır: "Bu e-postayla bir hesap varsa bağlantı gönderdik". Böylece bir e-postanın kayıtlı olup olmadığı öğrenilemez.
2. Hesap varsa backend 32 baytlık rastgele bir anahtar üretir. Veritabanına anahtarın kendisi değil, yalnızca SHA-256 özeti yazılır.
3. E-posta yanıttan sonra arka planda gönderilir. Bağlantı: `http://localhost:5173/#sifre-sifirla=<anahtar>`.
   - Anahtar `#` sonrasındadır. Tarayıcı bu kısmı sunucuya ve başka sitelere (Referer) göndermez.
   - Site anahtarı okuyunca adres çubuğundan siler.
4. Yeni şifre ekranı önce bağlantının geçerli olup olmadığını sorar (`/auth/sifre-sifirla/kontrol`) ve hangi hesap için olduğunu maskeli gösterir (`h***@gmail.com`).
5. Yeni şifre kaydedilir (`/auth/sifre-yenile`, en az 8 karakter):
   - bağlantı kullanılmış sayılır;
   - o ana kadar verilmiş bütün oturumlar kapanır (diğer cihazlar, WebSocket dahil);
   - kullanıcı yeni şifreyle giriş yapmış olur.

## Kurallar
- Bağlantı **30 dakika** geçerli (`SIFRE_SIFIRLAMA_DAKIKA`) ve **tek kullanımlıktır**.
- Yeni bir istek, aynı hesabın önceki bağlantılarını iptal eder; yalnızca en son e-posta çalışır.
- Kötüye kullanım sınırı (sunucu belleğinde):
  - aynı e-postaya 15 dakikada en fazla 3 e-posta gider; fazlası sessizce atlanır, yanıt değişmez;
  - aynı IP'den 15 dakikada en fazla 10 istek kabul edilir; fazlası 429 alır.
- Yalnızca GitHub ya da Google ile açılmış (şifresiz) hesaplar da bu yolla şifre belirleyebilir.

## E-posta gönderimi (`backend/.env`)
**Hiçbir şey ayarlamadan denemek:** `SMTP_SUNUCU` boşsa e-posta gönderilmez. E-postanın içeriği, bağlantı dahil, **uvicorn penceresine** yazılır:
```
──────────────────────────────────────
[E-POSTA GÖNDERİLMEDİ: SMTP ayarı yok, içerik aşağıda]
Kime: ...
http://localhost:5173/#sifre-sifirla=...
──────────────────────────────────────
```
Bağlantıyı kopyalayıp tarayıcıda aç.

**Gmail ile gerçek e-posta (ücretsiz, geliştirme için):**
1. Google hesabında **2 Adımlı Doğrulama** açık olmalı.
2. https://myaccount.google.com/apppasswords → bir ad yaz (ör. "CodeGuard") → **Oluştur**. 16 haneli **uygulama şifresi** çıkar. Bu gizlidir; yalnızca `.env`'e yazılır.
3. `backend/.env`:
   ```
   SMTP_SUNUCU=smtp.gmail.com
   SMTP_PORT=587
   SMTP_KULLANICI=adresin@gmail.com
   SMTP_SIFRE=<16 haneli uygulama şifresi, boşluksuz>
   SMTP_GONDEREN=CodeGuard <adresin@gmail.com>
   SMTP_GUVENLIK=starttls
   ```
4. uvicorn'u yeniden başlat (`.env` yalnızca açılışta okunur).

Gmail günde ~500 e-postayla sınırlıdır ve kişisel adresten gider. **Canlıya alırken** bir e-posta servisi seçilir (ör. Brevo, Resend, Amazon SES); hepsi SMTP verir, yalnızca `.env` satırları değişir.

**Gönderim hatası olursa** site yine "gönderdik" der; e-postanın kayıtlı olup olmadığı sezdirilmesin diye. Hata uvicorn penceresine yazılır: `[E-POSTA GÖNDERİLEMEDİ] ...`. Genellikle uygulama şifresi yanlıştır ya da 2 Adımlı Doğrulama kapalıdır.

## Dosyalar
- `backend/app/auth/sifre_sifirlama.py`: uçlar, anahtar üretimi, istek sınırı, e-posta metni.
- `backend/app/posta.py`: SMTP ile gönderim; ayar yoksa konsola yazar.
- `backend/app/auth/oturum.py`: `oturumdaki_kullanici`. Şifre değişmeden önce verilmiş token'ları reddeder (`kullanicilar.sifre_degisme`).
- `backend/alembic/versions/0003_sifre_sifirlama.py`: `sifre_sifirlamalar` tablosu ve `sifre_degisme` sütunu.
- `frontend/src/components/AuthModal.jsx`: "Yeni şifre belirle" ekranı. `frontend/src/App.jsx` bağlantıdaki anahtarı okur.
