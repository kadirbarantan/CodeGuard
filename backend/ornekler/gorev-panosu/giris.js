// Giriş formu: e-posta (büyük/küçük harf önemsiz) ve şifre kayıtlı bir kullanıcıyla eşleşirse görevlere gidilir.
const girisFormu = document.getElementById('giris-formu');
const girisHata = document.getElementById('giris-hata');

girisFormu.addEventListener('submit', (olay) => {
  olay.preventDefault();
  const eposta = document.getElementById('giris-eposta').value.trim().toLowerCase();
  const sifre = document.getElementById('giris-sifre').value;
  if (!eposta || !sifre) {
    girisHata.textContent = 'E-posta ve şifre gerekli.';
    return;
  }
  const kullanici = kullanicilar().find((k) => k.eposta === eposta && k.sifre === sifre);
  if (!kullanici) {
    girisHata.textContent = 'E-posta ya da şifre hatalı.';
    return;
  }
  oturumAc(kullanici.eposta);
  window.location.href = 'gorevler.html';
});
