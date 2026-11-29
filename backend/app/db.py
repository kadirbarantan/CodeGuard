"""Veritabanı bağlantısı (SQLAlchemy).

- `Base`: bütün tabloların (app/modeller.py) türediği sınıf.
- `oturum_ac()`: `with oturum_ac() as db:` ile kısa bir veritabanı oturumu açar.
- `get_db`: FastAPI uçlarında `db: Session = Depends(get_db)` olarak kullanılır.

Tablolar uygulama açılırken otomatik oluşturulmaz; Alembic ile kurulur:
    alembic upgrade head
"""
from collections.abc import Iterator

from sqlalchemy import URL, create_engine, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app import ayarlar


def baglanti_adresi(adres: str) -> URL:
    """Adresteki `localhost` yerine `127.0.0.1` kullanılır (29.11, belge 28).
    Windows'ta `localhost` önce IPv6'ya (::1) çözülür. docker-compose.yml veritabanını yalnızca 127.0.0.1:5432'de
    yayınlıyor. ::1:5432'de bağlantıyı kabul edip yanıt vermeyen bir aktarıcı varsa (WSL) yeni bağlantı dakikalarca
    asılı kalıyordu: uvicorn açılışta takılıyor, canlı akışa adım gelmiyor, site "Sunucuya ulaşılamadı" diyordu."""
    url = make_url(adres)
    return url.set(host="127.0.0.1") if url.host == "localhost" else url


# pool_pre_ping: veritabanı yeniden başlatılırsa kopmuş bağlantılar otomatik yenilenir
# connect_timeout: veritabanına 10 sn'de bağlanılamazsa hata verir; istek ya da açılış sonsuza kadar asılı kalmaz
motor = create_engine(baglanti_adresi(ayarlar.DATABASE_URL), pool_pre_ping=True, connect_args={"connect_timeout": 10})
oturum_ac = sessionmaker(motor, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    with oturum_ac() as db:
        yield db
