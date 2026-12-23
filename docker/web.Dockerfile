FROM node:24-slim AS construction
WORKDIR /app
COPY interface/package.json interface/package-lock.json ./
RUN npm ci
COPY interface/ .
RUN npx ng build

FROM caddy:2
COPY docker/Caddyfile /etc/caddy/Caddyfile
COPY --from=construction /app/dist/interface/browser /srv
