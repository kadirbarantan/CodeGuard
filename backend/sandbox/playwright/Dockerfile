# CodeGuard Playwright sandbox imajı: Arayüz (E2E) testi için Keşif ve test çalıştırma (K5, K11; belge 33).
#
# Kurmak için (backend klasöründe, bir kez; Chromium indirildiği için birkaç dakika sürer, ~1 GB):
#     docker build -t codeguard-sandbox-playwright:3 sandbox/playwright
#
# Python sandbox'ı gibi bir kalıptır: içinde yalnızca Python, Playwright ve Chromium vardır. Testler ve çıktı
# klasörü kapsayıcıya dışarıdan bağlanır. Güvenlik kuralları (salt okunur kök, root olmayan kullanıcı, yetkiler
# kapalı, bellek/CPU/süre sınırı) app/motor/arayuz/tarayici.py tarafından uygulanır. Python sandbox'ından farkı:
# test edilen siteye ulaşmak için ağ açıktır; tarayıcı yalnızca hedef sitenin adresine istek atabilir
# (diğer adreslere giden istekler codeguard_ui.py'de durdurulur).

# TABAN yalnızca bulut testinde değiştirildi; normalde resmi Python imajı kullanılır.
ARG TABAN=python:3.13-slim
FROM ${TABAN}

ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

COPY araclar.txt /opt/codeguard/araclar.txt
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r /opt/codeguard/araclar.txt \
    && python -m playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /testler /cikti /home/sandbox && chown -R 1000:1000 /cikti /home/sandbox

COPY calistir.py codeguard_ui.py anahtar.js /opt/codeguard/
# :4 (belge 53): erişilebilirlik taraması; giriş noktası baslat.py kipi seçer
COPY baslat.py erisim.py axe.min.js /opt/codeguard/
# :5 (belge 58): kullanılabilirlik ölçümü (ux kipi); :6 (belge 61): erisim.py görme simülasyonu ve anlam verisi
COPY ux.py /opt/codeguard/

ENV HOME=/home/sandbox \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/codeguard

USER 1000:1000
WORKDIR /testler
ENTRYPOINT ["python", "/opt/codeguard/baslat.py"]
CMD ["kesif"]
