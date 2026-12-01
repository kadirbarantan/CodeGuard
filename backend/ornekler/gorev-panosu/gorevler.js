// Görevler: ekleme, tamamlama, silme ve filtreleme. Her kullanıcının görevleri ayrı tutulur.
// "N görev kaldı" yazısı yalnızca tamamlanmamış görevleri sayar.
const eposta = oturumdakiKullanici();
if (!eposta) {
  window.location.href = 'giris.html';
}

const gorevAnahtari = `gp_gorevler_${eposta}`;
let filtre = 'tumu';

function gorevler() {
  return oku(gorevAnahtari, []);
}

function kaydet(liste) {
  yaz(gorevAnahtari, liste);
}

function kalanYazisi(liste) {
  const kalan = liste.length;
  return kalan === 0 ? 'Tüm görevler tamamlandı.' : `${kalan} görev kaldı`;
}

function goster(liste) {
  if (filtre === 'aktif') {
    return liste.filter((g) => !g.tamam);
  }
  if (filtre === 'tamamlanan') {
    return liste.filter((g) => !g.tamam);
  }
  return liste;
}

const ONCELIK_ADI = { dusuk: 'Düşük', orta: 'Orta', yuksek: 'Yüksek' };

function ciz() {
  const liste = gorevler();
  const ul = document.getElementById('gorev-listesi');
  ul.innerHTML = '';
  for (const gorev of goster(liste)) {
    const li = document.createElement('li');
    li.className = gorev.tamam ? 'tamam' : '';
    li.innerHTML = `
      <input type="checkbox" aria-label="${gorev.baslik} tamamlandı" ${gorev.tamam ? 'checked' : ''}>
      <span></span>
      <small class="oncelik">${ONCELIK_ADI[gorev.oncelik]}</small>
      <button type="button" class="ikincil" aria-label="${gorev.baslik} görevini sil">Sil</button>`;
    li.querySelector('span').textContent = gorev.baslik;
    li.querySelector('input').addEventListener('change', () => degistir(gorev.id));
    li.querySelector('button').addEventListener('click', () => sil(gorev.id));
    ul.appendChild(li);
  }
  document.getElementById('kalan').textContent = kalanYazisi(liste);
}

function degistir(id) {
  kaydet(gorevler().map((g) => (g.id === id ? { ...g, tamam: !g.tamam } : g)));
  ciz();
}

function sil(id) {
  kaydet(gorevler().filter((g) => g.id !== id));
  ciz();
}

document.getElementById('gorev-formu').addEventListener('submit', (olay) => {
  olay.preventDefault();
  const baslik = document.getElementById('gorev-baslik').value.trim();
  const oncelik = document.getElementById('gorev-oncelik').value;
  const hata = document.getElementById('gorev-hata');
  if (!baslik) {
    hata.textContent = 'Görev başlığı boş olamaz.';
    return;
  }
  hata.textContent = '';
  const liste = gorevler();
  liste.push({ id: Date.now() + Math.random(), baslik, oncelik, tamam: false });
  kaydet(liste);
  document.getElementById('gorev-baslik').value = '';
  ciz();
});

for (const dugme of document.querySelectorAll('[data-filtre]')) {
  dugme.addEventListener('click', () => {
    filtre = dugme.dataset.filtre;
    for (const d of document.querySelectorAll('[data-filtre]')) {
      d.setAttribute('aria-pressed', String(d === dugme));
    }
    ciz();
  });
}

document.getElementById('cikis').addEventListener('click', () => {
  oturumKapat();
  window.location.href = 'index.html';
});

ciz();
