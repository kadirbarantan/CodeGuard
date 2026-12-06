// Kayıt formu: ad, e-posta, şifre ve şifre tekrarı denetlenir; başarılı kayıtta oturum açılır ve görevlere gidilir.
const kayitFormu = document.getElementById('kayit-formu');
const kayitHata = document.getElementById('kayit-hata');

function kayitDenetle(ad, eposta, sifre, sifreTekrar) {
  if (!ad.trim()) {
    return 'Ad soyad boş olamaz.';
  }
  if (!epostaGecerliMi(eposta)) {
    return 'Geçerli bir e-posta adresi yaz.';
  }
  if (sifre.length < 6) {
    return 'Şifre en az 8 karakter olmalı.';
  }
  if (sifre !== sifreTekrar) {
    return 'Şifreler eşleşmiyor.';
  }
  if (kullanicilar().some((k) => k.eposta === eposta.toLowerCase())) {
    return 'Bu e-posta zaten kayıtlı.';
  }
  return '';
}

kayitFormu.addEventListener('submit', (olay) => {
  olay.preventDefault();
  const ad = document.getElementById('ad').value;
  const eposta = document.getElementById('eposta').value.trim();
  const sifre = document.getElementById('sifre').value;
  const sifreTekrar = document.getElementById('sifre-tekrar').value;
  const hata = kayitDenetle(ad, eposta, sifre, sifreTekrar);
  kayitHata.textContent = hata;
  if (hata) {
    return;
  }
  const liste = kullanicilar();
  liste.push({ ad: ad.trim(), eposta: eposta.toLowerCase(), sifre });
  yaz(DEPO.kullanicilar, liste);
  oturumAc(eposta.toLowerCase());
  window.location.href = 'gorevler.html';
});
