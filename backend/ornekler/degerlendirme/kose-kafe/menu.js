// Menü: ürünleri listeler, sıralar ve sepete ekler.
const liste = document.getElementById('urunler');
const siralama = document.getElementById('siralama');
const sepetBilgi = document.getElementById('sepet-bilgi');

function sirali(urunler, tur) {
  const kopya = [...urunler];
  if (tur === 'artan') return kopya.sort((a, b) => String(a.fiyat).localeCompare(String(b.fiyat)));
  if (tur === 'azalan') return kopya.sort((a, b) => b.fiyat - a.fiyat);
  if (tur === 'ad') return kopya.sort((a, b) => a.ad.localeCompare(b.ad, 'tr'));
  return kopya;
}

function sepetBilgisi() {
  const adet = Object.values(sepetiOku()).reduce((t, n) => t + n, 0);
  sepetBilgi.textContent = adet ? `Sepette ${adet} ürün var.` : 'Sepetin boş.';
}

function goster() {
  liste.innerHTML = '';
  for (const urun of sirali(URUNLER, siralama.value)) {
    const li = document.createElement('li');
    li.innerHTML = `<span>${urun.ad}</span><span class="fiyat">${tl(urun.fiyat)}</span>`;
    const dugme = document.createElement('button');
    dugme.type = 'button';
    dugme.textContent = 'Sepete ekle';
    dugme.setAttribute('aria-label', `${urun.ad} sepete ekle`);
    dugme.addEventListener('click', () => {
      const sepet = sepetiOku();
      sepet[urun.kod] = (sepet[urun.kod] || 0) + 1;
      sepetiYaz(sepet);
      sepetBilgisi();
    });
    li.appendChild(dugme);
    liste.appendChild(li);
  }
}

siralama.addEventListener('change', goster);
goster();
sepetBilgisi();
