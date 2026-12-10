"""Ortam değişkenleri (.env) tek yerden okunur."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "")
GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET", "")
GITHUB_REDIRECT_URI = os.getenv("GITHUB_REDIRECT_URI", "http://localhost:8000/auth/github/callback")
# GitHub App (repo erişimi; belge: docs/github-app.md). OAuth App'ten (yukarısı, yalnızca giriş) ayrıdır.
GITHUB_APP_ID = os.getenv("GITHUB_APP_ID", "")
GITHUB_APP_SLUG = os.getenv("GITHUB_APP_SLUG", "")
GITHUB_APP_CLIENT_ID = os.getenv("GITHUB_APP_CLIENT_ID", "")
GITHUB_APP_CLIENT_SECRET = os.getenv("GITHUB_APP_CLIENT_SECRET", "")
# Özel anahtar (.pem) repo klasörünün DIŞINDA durur; burada yalnızca yolu var
GITHUB_APP_PRIVATE_KEY_PATH = os.getenv("GITHUB_APP_PRIVATE_KEY_PATH", "")
GITHUB_APP_REDIRECT_URI = os.getenv("GITHUB_APP_REDIRECT_URI", "http://localhost:8000/auth/github-app/callback")
# Gerçek GitHub dışında bir sunucuyla denemek için (testlerde sahte GitHub). Normalde boş bırakılır.
GITHUB_API_URL = (os.getenv("GITHUB_API_URL") or "https://api.github.com").rstrip("/")
GITHUB_WEB_URL = (os.getenv("GITHUB_WEB_URL") or "https://github.com").rstrip("/")

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/auth/google/callback")

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")

# Sunum yayını (belge 60): Vercel'deki site gibi CORS'a eklenecek başka site adresleri (virgülle). Boşsa yalnızca FRONTEND_URL.
EK_SITE_ADRESLERI = [a.strip().rstrip("/") for a in os.getenv("EK_SITE_ADRESLERI", "").split(",") if a.strip()]
# Doluysa yalnızca bu e-postalar yeni hesap açabilir (virgülle; büyük / küçük harf ve boşluk önemsiz). Backend
# internete açılınca (tünel) yabancıların hesap açıp test çalıştırmasını önler. Boşsa herkes (yerel geliştirme).
KAYIT_IZINLI_EPOSTALAR = {e.strip().lower() for e in os.getenv("KAYIT_IZINLI_EPOSTALAR", "").split(",") if e.strip()}

# Veritabanı (PostgreSQL). Yerelde docker-compose.yml ile başlatılır; değerler oradakiyle aynı.
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://codeguard:codeguard@127.0.0.1:5432/codeguard")

# Yüklenen kodların saklandığı klasör (her çalıştırma kendi alt klasöründe). GitHub'a gönderilmez (.gitignore).
YUKLEME_KLASORU = Path(os.getenv("YUKLEME_KLASORU") or Path(__file__).resolve().parent.parent / "yuklemeler")

# Sahte motor (geçici): canlı akışta iki adım arası bekleme, saniye. Testlerde 0 yapılabilir.
SAHTE_MOTOR_ADIM_SN = float(os.getenv("SAHTE_MOTOR_ADIM_SN") or "1.3")

# Siteden başlatılan testleri hangi motor çalıştırır (belge 27):
#   sahte  : örnek verilerle akışı ve raporu taklit eder; Docker ve Gemini gerekmez (varsayılan)
#   gercek : birim test ajanı (app/motor); Docker Desktop ve sandbox imajı gerekir. Şimdilik yalnızca Python + Birim.
MOTOR = (os.getenv("MOTOR") or "sahte").strip().lower()
# Gerçek motorun dil modeli: gemini (GEMINI_API_KEY gerekir) | sahte (anahtarsız; yalnızca örnek projeyle,
# ornekler/sahte-ajan/<proje> senaryosundaki önceden yazılmış yanıtlarla)
AJAN_LLM = (os.getenv("AJAN_LLM") or "gemini").strip().lower()
# Sandbox'ta bağımlılık kurulumunun ağı. Normalde boş bırakılır (bridge); yalnızca bulut testinde "host" gerekti.
SANDBOX_KURULUM_AGI = (os.getenv("SANDBOX_KURULUM_AGI") or "bridge").strip()

# E-posta gönderimi (şifre sıfırlama). SMTP_SUNUCU boşsa e-posta gönderilmez, bağlantı uvicorn penceresine yazılır
# (yerelde denemek için). Ayrıntı: docs/sifre-sifirlama.md
SMTP_SUNUCU = os.getenv("SMTP_SUNUCU", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT") or "587")
SMTP_KULLANICI = os.getenv("SMTP_KULLANICI", "").strip()
SMTP_SIFRE = os.getenv("SMTP_SIFRE", "")
# Gönderen adresi; boşsa SMTP_KULLANICI. Ör. "CodeGuard <codeguard@ornek.com>"
SMTP_GONDEREN = os.getenv("SMTP_GONDEREN", "").strip()
# starttls (587) | ssl (465) | yok (yalnızca yerel test sunucusu)
SMTP_GUVENLIK = (os.getenv("SMTP_GUVENLIK") or "starttls").strip().lower()
# Sıfırlama bağlantısının geçerlilik süresi, dakika
SIFRE_SIFIRLAMA_DAKIKA = int(os.getenv("SIFRE_SIFIRLAMA_DAKIKA") or "30")

JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_SURE_GUN = int(os.getenv("JWT_SURE_GUN", "7"))

# Test motoru, birim ajanı (Faz 4; belge 25). Anahtar gizlidir: yalnızca .env'de durur, loglara ve yanıtlara yazılmaz.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
# Ücretsiz katmanda günlük istek kotası geniş olan Flash-Lite geliştirme için; ölçüm için gemini-3.8-flash denenebilir
GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()
# Dakikadaki en fazla model isteği (ücretsiz katman sınırının altında kalmak için)
GEMINI_DAKIKA_ISTEK = int(os.getenv("GEMINI_DAKIKA_ISTEK") or "10")
# Düşünme düzeyi: boş bırakılırsa modelin varsayılanı; low / medium / high
GEMINI_DUSUNME = (os.getenv("GEMINI_DUSUNME") or "").strip().lower()
# Çalıştırma başına token tavanı ve en fazla tur (K6)
AJAN_TOKEN_TAVANI = int(os.getenv("AJAN_TOKEN_TAVANI") or "200000")
AJAN_EN_FAZLA_TUR = int(os.getenv("AJAN_EN_FAZLA_TUR") or "4")

# Yerelde http, canlıda https: çerezin Secure bayrağı buna göre
CANLI = any(u.startswith("https://") for u in (GITHUB_REDIRECT_URI, GOOGLE_REDIRECT_URI, GITHUB_APP_REDIRECT_URI))
