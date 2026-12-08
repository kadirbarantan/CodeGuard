# kose-kafe referans testleri

pytest + Playwright (senkron). 37 test; sitede bilinen 5 hata yüzünden tam 5'i kalır (her hata için bir test):
`test_menu.py::test_fiyat_artan_siralama`, `test_sepet.py::test_kupon_yuzde_on_indirim`, `test_sepet.py::test_tam_200_tl_teslimat_ucretsiz`, `test_rezervasyon.py::test_dokuz_kisi_reddedilir`, `test_rezervasyon.py::test_dunun_tarihi_reddedilir`. Hatalar düzeltilince 37'si de geçer.

Çalıştırmak için (site `python -m http.server 8080 --directory kose-kafe` ile açıkken, bu klasörde):

```
python -m pytest --base-url http://localhost:8080
```
