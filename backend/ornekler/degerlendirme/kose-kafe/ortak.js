// Ortak yardımcılar: kullanıcılar, oturum ve sepet tarayıcının yerel deposunda (localStorage) tutulur.
const DEPO = { kullanicilar: 'kk_kullanicilar', oturum: 'kk_oturum', sepet: 'kk_sepet' };

const URUNLER = [
  { kod: 'latte', ad: 'Latte', fiyat: 75 },
  { kod: 'espresso', ad: 'Espresso', fiyat: 45 },
  { kod: 'cheesecake', ad: 'Cheesecake', fiyat: 110 },
  { kod: 'turk-kahvesi', ad: 'Türk kahvesi', fiyat: 50 },
  { kod: 'brownie', ad: 'Brownie', fiyat: 90 },
  { kod: 'filtre', ad: 'Filtre kahve', fiyat: 60 },
  { kod: 'kruvasan', ad: 'Kruvasan', fiyat: 65 },
];

function oku(anahtar, varsayilan) {
  try {
    const deger = localStorage.getItem(anahtar);
    return deger ? JSON.parse(deger) : varsayilan;
  } catch {
    return varsayilan;
  }
}

function yaz(anahtar, deger) {
  localStorage.setItem(anahtar, JSON.stringify(deger));
}

const kullanicilar = () => oku(DEPO.kullanicilar, []);
const oturumdakiKullanici = () => oku(DEPO.oturum, null);
const oturumAc = (eposta) => yaz(DEPO.oturum, eposta);
const oturumKapat = () => localStorage.removeItem(DEPO.oturum);
const sepetiOku = () => oku(DEPO.sepet, {});
const sepetiYaz = (sepet) => yaz(DEPO.sepet, sepet);
const urunBul = (kod) => URUNLER.find((u) => u.kod === kod);
const tl = (sayi) => `${sayi} TL`;

function epostaGecerliMi(eposta) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(eposta);
}
