"""E-posta gönderimi (şimdilik yalnızca şifre sıfırlama).

- `.env`'de SMTP_SUNUCU doluysa SMTP ile gönderir (Gmail uygulama şifresi, Brevo, Resend … hepsi SMTP verir).
- Boşsa e-posta gönderilmez; içerik uvicorn penceresine yazılır. Yerelde servis kurmadan denemek içindir.

Gönderim, yanıt döndükten sonra arka planda yapılır (BackgroundTasks). Böylece yanıt süresi
e-postanın kayıtlı olup olmadığını sezdirmez ve SMTP yavaşsa site beklemez.
"""
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from app import ayarlar

log = logging.getLogger("codeguard.posta")


def gonder(alici: str, konu: str, metin: str, html: str | None = None) -> bool:
    """True: gönderildi (ya da konsola yazıldı). Hata olursa kaydedilir, istisna fırlatılmaz."""
    if not ayarlar.SMTP_SUNUCU:
        cizgi = "─" * 70
        # print: uvicorn penceresinde her zaman görünsün (log düzeyinden bağımsız)
        print(f"\n{cizgi}\n[E-POSTA GÖNDERİLMEDİ: SMTP ayarı yok, içerik aşağıda]\nKime: {alici}\nKonu: {konu}\n\n{metin}\n{cizgi}\n", flush=True)
        return True

    gonderen = ayarlar.SMTP_GONDEREN or formataddr(("CodeGuard", ayarlar.SMTP_KULLANICI))
    ileti = EmailMessage()
    ileti["From"] = gonderen
    ileti["To"] = alici
    ileti["Subject"] = konu
    ileti["Message-ID"] = make_msgid(domain="codeguard")
    ileti.set_content(metin)
    if html:
        ileti.add_alternative(html, subtype="html")

    try:
        baglam = ssl.create_default_context()
        if ayarlar.SMTP_GUVENLIK == "ssl":
            sunucu = smtplib.SMTP_SSL(ayarlar.SMTP_SUNUCU, ayarlar.SMTP_PORT, timeout=20, context=baglam)
        else:
            sunucu = smtplib.SMTP(ayarlar.SMTP_SUNUCU, ayarlar.SMTP_PORT, timeout=20)
        with sunucu:
            if ayarlar.SMTP_GUVENLIK == "starttls":
                sunucu.starttls(context=baglam)
            if ayarlar.SMTP_KULLANICI:
                sunucu.login(ayarlar.SMTP_KULLANICI, ayarlar.SMTP_SIFRE)
            sunucu.send_message(ileti)
        return True
    except (smtplib.SMTPException, OSError) as h:
        # Alıcı adresi ve hata türü yazılır; şifre ya da bağlantı içeriği yazılmaz
        log.error("E-posta gönderilemedi (%s): %s", alici, type(h).__name__)
        print(f"[E-POSTA GÖNDERİLEMEDİ] {alici}: {type(h).__name__}: {h}", flush=True)
        return False
