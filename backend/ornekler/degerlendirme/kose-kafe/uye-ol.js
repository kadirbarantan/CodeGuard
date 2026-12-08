// Üye olma: zorunlu alanlar, e-posta biçimi, şifre en az 8 karakter, şifreler aynı, e-posta daha önce kullanılmamış.
function uyeDenetle(ad, eposta, sifre, sifre2) {
  if (!ad || !eposta || !sifre || !sifre2) return 'Tüm zorunlu alanları doldur.';
  if (!epostaGecerliMi(eposta)) return 'Geçerli bir e-posta adresi yaz.';
  if (sifre.length < 8) return 'Şifre en az 8 karakter olmalı.';
  if (sifre !== sifre2) return 'Şifreler aynı değil.';
  if (kullanicilar().some((k) => k.eposta === eposta)) return 'Bu e-posta ile zaten bir hesap var.';
  return null;
}

document.getElementById('uye-formu').addEventListener('submit', (olay) => {
  olay.preventDefault();
  const ad = document.getElementById('uye-ad').value.trim();
  const eposta = document.getElementById('uye-eposta').value.trim().toLowerCase();
  const sifre = document.getElementById('uye-sifre').value;
  const sifre2 = document.getElementById('uye-sifre2').value;
  const hata = uyeDenetle(ad, eposta, sifre, sifre2);
  if (hata) {
    document.getElementById('uye-hata').textContent = hata;
    return;
  }
  yaz(DEPO.kullanicilar, [...kullanicilar(), { ad, eposta, sifre }]);
  oturumAc(eposta);
  window.location.href = 'menu.html';
});
