FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
# 构建前先跑前端测试与类型检查，不通过则构建失败
RUN npx vitest run && npx vue-tsc --noEmit && npx vite build

FROM nginx:1.27-alpine
# nginx 镜像启动时会对 /etc/nginx/templates/*.template 做环境变量代入并生成 conf.d/default.conf
ENV REQUIRE_ACCESS=1
COPY default.conf.template /etc/nginx/templates/default.conf.template
COPY proxy.inc /etc/nginx/conf.d/proxy.inc
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1/healthz-web || exit 1
