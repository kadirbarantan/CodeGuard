# CodeGuard JS/TS sandbox imajı (K5). Python imajının (sandbox/python) karşılığı.
#
# Kurmak için (backend klasöründe):
#     docker build -t codeguard-sandbox-js:1 sandbox/js
#
# İmaj bir kalıptır: içinde yalnızca Node.js ve test araçları (Jest, Babel) vardır. Kullanıcının kodu imaja girmez;
# her çalıştırmada bu imajdan geçici bir kapsayıcı açılır ve kod ona dışarıdan, salt okunur bağlanır.
# Güvenlik kuralları (ağ kapalı, CPU/bellek/süre sınırı, salt okunur dosya sistemi) kapsayıcı
# başlatılırken app/motor/sandbox.py tarafından uygulanır.

# TABAN yalnızca bulut testinde değiştirildi; normalde resmi Node imajı kullanılır (22: uzun süreli destek).
ARG TABAN=node:22-slim
FROM ${TABAN}

# Test araçları (sürümler araclar/package-lock.json'da sabit). Kurulum betikleri çalıştırılmaz.
COPY araclar/package.json araclar/package-lock.json /opt/codeguard/
RUN cd /opt/codeguard \
    && npm ci --ignore-scripts --no-audit --no-fund --no-update-notifier \
    && npm cache clean --force

# Bağlama noktaları. 1000 numaralı kullanıcı root değildir; yalnızca kendi klasörlerine yazabilir.
RUN mkdir -p /kaynak /proje /cikti /bagimliliklar /home/sandbox/.npm \
    && chown -R 1000:1000 /cikti /bagimliliklar /home/sandbox

COPY calistir.js junit-raporcu.js /opt/codeguard/

ENV HOME=/home/sandbox \
    NPM_CONFIG_UPDATE_NOTIFIER=false \
    NPM_CONFIG_FUND=false \
    NPM_CONFIG_AUDIT=false

USER 1000:1000
WORKDIR /proje
ENTRYPOINT ["node", "/opt/codeguard/calistir.js"]
CMD ["test"]
