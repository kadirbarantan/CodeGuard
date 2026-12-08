# etkinlik-rezervasyon

FastAPI ile yazılmış küçük bir etkinlik ve koltuk rezervasyonu servisi. Etkinlikler ve rezervasyonlar bellekte tutulur (`app/db.py`).

- `app/etkinlikler.py`: etkinlik uçları (oluşturma, listeleme, okuma)
- `app/rezervasyonlar.py`: rezervasyon uçları (koltuk ayırma, iptal)
- `app/kurallar/`: koltuk ve iade kuralları
- `app/models/`: etkinlik modeli
- `app/utils/`: tarih işlemleri

Çalıştırmak için:

```
pip install -r requirements.txt
uvicorn app.main:app --reload
```
