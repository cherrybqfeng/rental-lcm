proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $http_cf_connecting_ip;
proxy_set_header X-Forwarded-Proto https;
# 不信任客户端自带的 Access 头由 Cloudflare 覆盖；此处不转发给后端
proxy_set_header Cf-Access-Authenticated-User-Email "";
proxy_read_timeout 60s;
