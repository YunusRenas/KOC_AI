# KOÇ AI backend imajı. Derleme bağlamı deponun kökü olmalı (sunucuda /srv/kocai/kod):
#   docker build -f backend/Dockerfile .
# Tabanı bookworm'a sabitliyoruz: PGDG deposu aşağıda "bookworm-pgdg" olarak eklenir.
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# PostgreSQL 17 istemci araçları (pg_restore, pg_dump, psql): yükleme ve yedek bunlara dayanır.
# Sunucu postgres:17 olduğundan istemci de 17 olmalı (Debian'ın kendi sürümü eski kalır).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg tzdata \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc https://www.postgresql.org/media/keys/ACCC4CF8.asc \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt bookworm-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-17 \
    && apt-get purge -y --auto-remove curl gnupg \
    && rm -rf /var/lib/apt/lists/*

# Root olmayan kullanıcı. UID, /srv/kocai/veri'yi sahiplenen ana makine kullanıcısıyla (ubuntu = 1000)
# aynı olmalı ki bağlanan klasöre yazabilsin: compose KOC_UID ile geçirir.
ARG KOC_UID=1000
RUN useradd --uid ${KOC_UID} --create-home --shell /usr/sbin/nologin koc \
    && install -d -o koc -g koc /app /veri /modeller

WORKDIR /app

COPY backend/requirements.txt backend/requirements-dl.txt ./
# torch yalnız CPU sürümü (aarch64 sunucuda GPU yok); sürümler requirements-dl.txt ile aynı kalır.
# --extra-index-url KULLANILMADI: PyPI ile aynı sürüm numarası iki dizinde de bulunursa pip hangisini seçeceğini
# garanti etmez (PyPI'daki tekerlek CUDA'lı olabilir). Bu yüzden torch tek başına CPU dizininden kurulur,
# transformers ve geri kalanı PyPI'dan gelir.
RUN pip install -r requirements.txt \
    && pip install --index-url https://download.pytorch.org/whl/cpu $(grep -E '^torch==' requirements-dl.txt) \
    && pip install $(grep -E '^transformers==' requirements-dl.txt)

COPY --chown=koc:koc backend/ .

USER koc
EXPOSE 8000

# Tek worker, reload yok: süreç içi brifing zamanlayıcısı bir kez çalışmalı.
# Vekil bayrakları (--forwarded-allow-ips) imajda değil compose.sunucu.yml'de verilir.
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
