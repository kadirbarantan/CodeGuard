// Giriş formu: e-posta (büyük/küçük harf önemsiz) ve şifre kayıtlı bir kullanıcıyla eşleşirse sepete gidilir.
document.getElementById('giris-formu').addEventListener('submit', (olay) => {
  olay.preventDefault();
  const hata = document.getElementById('giris-hata');
  const eposta = document.getElementById('giris-eposta').value.trim().toLowerCase();
  const sifre = document.getElementById('giris-sifre').value;
  if (!eposta || !sifre) {
    hata.textContent = 'E-posta ve şifre gerekli.';
    return;
  }
  const kullanici = kullanicilar().find((k) => k.eposta === eposta && k.sifre === sifre);
  if (!kullanici) {
    hata.textContent = 'E-posta ya da şifre hatalı.';
    return;
  }
  oturumAc(kullanici.eposta);
  window.location.href = 'sepet.html';
});
