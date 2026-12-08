# CodeGuard PHP sandbox imajı (K5). Kurulum: backend klasöründe bir kez
#   docker build -t codeguard-sandbox-php:1 sandbox/php
# Araçlar: PHP 8.3, PHPUnit 11 (araclar/composer.json), pcov (satır kapsaması), pcntl (test başına süre sınırı),
# Composer (yalnızca kurulum aşamasında; betikler ve eklentiler çalışmaz).
ARG TABAN=php:8.3-cli
FROM ${TABAN}

RUN apt-get update \
    && apt-get install -y --no-install-recommends unzip \
    && rm -rf /var/lib/apt/lists/* \
    && pecl install pcov \
    && docker-php-ext-enable pcov \
    && docker-php-ext-install pcntl

COPY --from=composer:2 /usr/bin/composer /usr/bin/composer

# Test araçları imaj kurulurken bir kez indirilir; sandbox'ta ağ kapalıyken buradan okunur
COPY araclar/composer.json /opt/codeguard/araclar/composer.json
RUN cd /opt/codeguard/araclar \
    && COMPOSER_HOME=/tmp/composer composer install --no-interaction --no-progress --prefer-dist --no-dev \
    && rm -rf /tmp/composer \
    && chmod -R a+rX /opt/codeguard

COPY calistir.php bootstrap.php /opt/codeguard/

RUN mkdir -p /kaynak /testler /cikti /bagimliliklar /home/sandbox/.composer-cache \
    && chown -R 1000:1000 /cikti /bagimliliklar /home/sandbox

ENV HOME=/home/sandbox \
    COMPOSER_HOME=/tmp/composer \
    COMPOSER_CACHE_DIR=/home/sandbox/.composer-cache \
    COMPOSER_NO_INTERACTION=1 \
    COMPOSER_DISABLE_XDEBUG_WARN=1

USER 1000:1000
WORKDIR /kaynak
ENTRYPOINT ["php", "/opt/codeguard/calistir.php"]
CMD ["test"]
