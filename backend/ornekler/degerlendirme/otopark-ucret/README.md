# otopark-ucret

Bir otoparkın araç giriş-çıkışlarını tutan ve park ücretini hesaplayan küçük bir JavaScript (Node.js, CommonJS) kütüphanesi.

- `src/plaka.js`: plaka doğrulama ve biçimlendirme
- `src/sure.js`: süre hesapları
- `src/tarife.js`: araç türüne göre ücret tarifesi
- `src/abonelik.js`: abonelik indirimleri
- `src/Otopark.js`: otopark (giriş, çıkış, boş yer)
- `src/index.js`: dışa açılan her şey

```
npm install
npm test
```

Örnek:

```js
const { Otopark } = require('./src');

const otopark = new Otopark(50);
otopark.girisYap('34 ABC 123', '2030-06-01T09:00:00');
console.log(otopark.cikisYap('34 ABC 123', '2030-06-01T11:20:00')); // { plaka, dakika, ucret }
```
