# otopark

Bir otoparkın araç giriş-çıkışını ve ücretini hesaplayan küçük bir Node.js kütüphanesi (CommonJS). Veriler bellekte
tutulur; sunucu ya da veritabanı yoktur.

- `src/otopark.js`: `Otopark` sınıfı (kapasite, araç girişi ve çıkışı, ücret)
- `src/tarife.js`: araç türüne göre saatlik ücret ve park ücreti
- `src/abonelik.js`: abonelik indirimleri
- `src/plaka.js`: plaka biçimi ve doğrulaması
- `src/zaman.js`: süre ve gece tarifesi saatleri

```js
const { Otopark } = require('./src/otopark');

const otopark = new Otopark(50);
otopark.aracGir('34 ABC 123', new Date(2026, 11, 1, 9, 0));
otopark.aracCik('34 ABC 123', new Date(2026, 11, 1, 11, 30)); // 120 (3 saat × 40 TL)
```
