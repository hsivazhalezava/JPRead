# Build from the repo root, like the backend.
FROM node:26-alpine AS build
WORKDIR /app
# Keep the version equal to packageManager in package.json.
RUN npm install -g pnpm@12.16.1
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend ./
RUN pnpm build

FROM nginx:1.30-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
