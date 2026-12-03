FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci --no-audit --no-fund
COPY . .
ARG VITE_API_URL=/api/v1
ARG VITE_MAP_TILE_URL
ARG VITE_DEFAULT_CENTER
ENV VITE_API_URL=$VITE_API_URL VITE_MAP_TILE_URL=$VITE_MAP_TILE_URL VITE_DEFAULT_CENTER=$VITE_DEFAULT_CENTER
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://localhost/ >/dev/null || exit 1
