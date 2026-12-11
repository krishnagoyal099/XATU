# XATU frontend — stage 1 builds the Vite bundle, stage 2 serves it with
# nginx and reverse-proxies /api to the backend service.

FROM node:20-alpine AS build

WORKDIR /app

# Lockfile is optional at this stage; npm ci falls back to npm install.
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund || npm install --no-audit --no-fund

COPY frontend/ ./
# Runs tsc -b && vite build — a type error fails the image build.
RUN npm run build

FROM nginx:1.27-alpine

COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
