# sepet-hesaplama

Bir alışveriş sepetinin tutarını hesaplayan saf Python paketi: ürünler, kuponlar, KDV ve kargo.

- `sepet/urun.py`: ürün modeli
- `sepet/sepet.py`: sepet (ekleme, çıkarma, ara toplam)
- `sepet/kupon.py`: indirim kuponları
- `sepet/kdv.py`: kategoriye göre KDV
- `sepet/kargo.py`: kargo ücreti
- `sepet/hesap.py`: sipariş özeti (hepsini bir araya getirir)
- `sepet/para.py`: kuruş yuvarlama

Örnek:

```python
from sepet.sepet import Sepet
from sepet.urun import Urun
from sepet.hesap import siparis_ozeti

s = Sepet()
s.ekle(Urun("Defter", 45.0, "genel"), 2)
print(siparis_ozeti(s, "YUZDE10"))
```
