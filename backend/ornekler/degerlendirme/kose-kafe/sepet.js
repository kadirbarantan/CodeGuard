// Sepet: giriş gerektirir. Adet değiştirme, kupon, teslimat ücreti ve sipariş.
if (!oturumdakiKullanici()) window.location.replace('giris.html');

const liste = document.getElementById('sepet');
const bos = document.getElementById('sepet-bos');
let kupon = null;

function hesapla(sepet) {
  const ara = Object.entries(sepet).reduce((t, [kod, adet]) => t + urunBul(kod).fiyat * adet, 0);
  const indirim = kupon === 'KAHVE10' ? 10 : 0;
  const teslimat = ara === 0 || ara > 200 ? 0 : 25;
  return { ara, indirim, teslimat, toplam: ara - indirim + teslimat };
}

function goster() {
  const sepet = sepetiOku();
  liste.innerHTML = '';
  for (const [kod, adet] of Object.entries(sepet)) {
    const urun = urunBul(kod);
    const li = document.createElement('li');
    li.innerHTML = `<span>${urun.ad}</span>`;
    const azalt = document.createElement('button');
    azalt.type = 'button';
    azalt.className = 'ikincil';
    azalt.textContent = '−';
    azalt.setAttribute('aria-label', `${urun.ad} azalt`);
    azalt.addEventListener('click', () => adetDegistir(kod, -1));
    const sayi = document.createElement('span');
    sayi.textContent = `${adet} adet`;
    const artir = document.createElement('button');
    artir.type = 'button';
    artir.className = 'ikincil';
    artir.textContent = '+';
    artir.setAttribute('aria-label', `${urun.ad} artır`);
    artir.addEventListener('click', () => adetDegistir(kod, 1));
    const tutar = document.createElement('span');
    tutar.className = 'tutar';
    tutar.textContent = tl(urun.fiyat * adet);
    li.append(azalt, sayi, artir, tutar);
    liste.appendChild(li);
  }
  bos.hidden = Object.keys(sepet).length > 0;
  const h = hesapla(sepet);
  document.getElementById('ara-toplam').textContent = tl(h.ara);
  document.getElementById('indirim').textContent = tl(h.indirim);
  document.getElementById('teslimat').textContent = tl(h.teslimat);
  document.getElementById('toplam').textContent = tl(h.toplam);
}

function adetDegistir(kod, fark) {
  const sepet = sepetiOku();
  sepet[kod] = (sepet[kod] || 0) + fark;
  if (sepet[kod] <= 0) delete sepet[kod];
  sepetiYaz(sepet);
  goster();
}

document.getElementById('kupon-formu').addEventListener('submit', (olay) => {
  olay.preventDefault();
  const kod = document.getElementById('kupon').value.trim().toUpperCase();
  const hata = document.getElementById('kupon-hata');
  if (kod !== 'KAHVE10') {
    hata.textContent = 'Geçersiz kupon kodu.';
    return;
  }
  hata.textContent = '';
  kupon = kod;
  goster();
});

document.getElementById('siparis-ver').addEventListener('click', () => {
  const sonuc = document.getElementById('siparis-sonuc');
  const sepet = sepetiOku();
  if (!Object.keys(sepet).length) {
    sonuc.textContent = 'Sepetin boş; sipariş verilemez.';
    return;
  }
  sonuc.textContent = `Siparişin alındı. Toplam: ${tl(hesapla(sepet).toplam)}`;
  sepetiYaz({});
  kupon = null;
  goster();
});

document.getElementById('cikis').addEventListener('click', () => {
  oturumKapat();
  window.location.href = 'index.html';
});

goster();
