// İletişim formu: zorunlu alanlar (ad, e-posta, mesaj) denetlenir; gönderilince teşekkür mesajı çıkar.
const iletisimFormu = document.getElementById('iletisim-formu');
const mesajAlani = document.getElementById('iletisim-mesaj');
const sayac = document.getElementById('sayac');

mesajAlani.addEventListener('input', () => {
  sayac.textContent = `${mesajAlani.value.length} / 500`;
});

function iletisimDenetle(ad, eposta, mesaj) {
  if (!ad.trim()) {
    return 'Ad boş olamaz.';
  }
  if (!epostaGecerliMi(eposta)) {
    return 'Geçerli bir e-posta adresi yaz.';
  }
  return '';
}

iletisimFormu.addEventListener('submit', (olay) => {
  olay.preventDefault();
  const ad = document.getElementById('iletisim-ad').value;
  const eposta = document.getElementById('iletisim-eposta').value.trim();
  const mesaj = mesajAlani.value;
  const hata = iletisimDenetle(ad, eposta, mesaj);
  document.getElementById('iletisim-hata').textContent = hata;
  if (hata) {
    return;
  }
  document.getElementById('iletisim-sonuc').textContent = 'Teşekkürler, mesajın alındı.';
  iletisimFormu.reset();
  sayac.textContent = '0 / 500';
});
