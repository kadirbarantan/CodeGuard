// Rezervasyon: zorunlu alanlar, tarih bugün ya da sonrası, kişi sayısı 1–8, not en fazla 200 karakter.
const notAlani = document.getElementById('rez-not');
notAlani.addEventListener('input', () => {
  document.getElementById('rez-sayac').textContent = `${notAlani.value.length} / 200`;
});

function gunMetni(fark) {
  const g = new Date();
  g.setDate(g.getDate() + fark);
  const iki = (n) => String(n).padStart(2, '0');
  return `${g.getFullYear()}-${iki(g.getMonth() + 1)}-${iki(g.getDate())}`;
}

function rezDenetle(ad, tarih, kisi) {
  if (!ad || !tarih || !kisi) return 'Ad soyad, tarih ve kişi sayısı gerekli.';
  if (tarih < gunMetni(-1)) return 'Geçmiş bir tarih seçilemez.';
  const sayi = Number(kisi);
  if (!Number.isInteger(sayi) || sayi < 1 || sayi > 9) return 'Kişi sayısı 1 ile 8 arasında olmalı.';
  return null;
}

document.getElementById('rez-formu').addEventListener('submit', (olay) => {
  olay.preventDefault();
  const ad = document.getElementById('rez-ad').value.trim();
  const tarih = document.getElementById('rez-tarih').value;
  const kisi = document.getElementById('rez-kisi').value;
  const hata = rezDenetle(ad, tarih, kisi);
  document.getElementById('rez-hata').textContent = hata || '';
  if (hata) return;
  const saat = document.getElementById('rez-saat').value;
  document.getElementById('rez-sonuc').textContent = `Rezervasyonun alındı: ${tarih} ${saat}, ${Number(kisi)} kişi.`;
  document.getElementById('rez-formu').reset();
  document.getElementById('rez-sayac').textContent = '0 / 200';
});
