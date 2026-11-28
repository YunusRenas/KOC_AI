# Arayüz imajı: derle (node) -> Caddy ile sun. Derleme bağlamı deponun kökü (sunucuda /srv/kocai/kod):
#   docker build -f frontend/Dockerfile .
FROM node:22-bookworm-slim AS derle
WORKDIR /arayuz
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
# Sunucuda eski (v1) arayüz kapalı; API çağrıları aynı kökenli /api/...
ENV VITE_ESKI_ARAYUZ=0
RUN npm run build

FROM caddy:2
COPY --from=derle /arayuz/dist /srv/www
COPY deploy/Caddyfile /etc/caddy/Caddyfile
# ACME_EMAIL verilirse açılışta bu klasöre genel seçenek yazılır (Caddyfile import eder)
RUN mkdir -p /etc/caddy/genel
