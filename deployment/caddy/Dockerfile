FROM caddy:2.11.9-builder AS builder

RUN xcaddy build \
	--with github.com/caddy-dns/route53@v1.6.3

FROM caddy:2.11.9-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0

COPY --from=builder /usr/bin/caddy /usr/bin/caddy

# Caddy uses its Go HTTP stack; curl/libcurl are not required by this runtime.
RUN apk upgrade --no-cache libssl3 libcrypto3 zlib musl musl-utils busybox busybox-binsh ssl_client \
	&& apk del --no-network curl libcurl

COPY front /srv/front
COPY deployment/caddy/Caddyfile /etc/caddy/Caddyfile
