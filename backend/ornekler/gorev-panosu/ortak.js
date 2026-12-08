// Ortak yardımcılar: kullanıcılar, oturum ve görevler tarayıcının yerel deposunda (localStorage) tutulur.
const DEPO = {
  kullanicilar: 'gp_kullanicilar',
  oturum: 'gp_oturum',
};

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

function kullanicilar() {
  return oku(DEPO.kullanicilar, []);
}

function oturumdakiKullanici() {
  return oku(DEPO.oturum, null);
}

function oturumAc(eposta) {
  yaz(DEPO.oturum, eposta);
}

function oturumKapat() {
  localStorage.removeItem(DEPO.oturum);
}

function epostaGecerliMi(eposta) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(eposta);
}
