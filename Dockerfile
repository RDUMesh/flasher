FROM nginx:alpine
COPY site/ /usr/share/nginx/html/

# The experimental alias has no file extension. Only serve it when generated.
RUN sed -i '/^server {/a\    location = /.well-known/webmcp { root /usr/share/nginx/html; default_type application/json; add_header Cache-Control "no-cache";  }' /etc/nginx/conf.d/default.conf
RUN sed -i '/^server {/a\    location ~ ^/(agents/|llms\\.txt$) { root /usr/share/nginx/html; index index.html; add_header Cache-Control "no-cache"; }' /etc/nginx/conf.d/default.conf
