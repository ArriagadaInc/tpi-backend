FROM python:3.12.14-alpine3.24@sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Keep the Python 3.12.14/Alpine 3.24 base pinned while remediating the
# vulnerable Alpine runtime packages reported by ECR (libuuid, zlib CVE-2026-85091;
# openssl, krb5, musl and busybox HIGH findings of 2026-12-03; sqlite HIGH findings of
# 2026-12-09, CVE-2026-119373, -119374 and -119379, fixed in SQLite 3.54.0).
# Alpine only keeps the current version of each package in its index, so an exact pin
# stops resolving when the branch moves on (zlib 1.3.2-r1 became 1.4-r0 on 2026-11-06;
# CVE-2026-85091 affects zlib up to 1.3.2, so 1.4-r0 is outside the affected range).
# krb5-libs 1.22.3-r0 became 1.22.4-r0 on 2026-12-15 and 1.22.5-r0 on 2026-12-19 and the old pin stopped resolving.
# sqlite-libs 3.54.1-r0 became 3.54.1-r1 on 2026-12-16 and 3.54.1-r2 on 2026-12-30, same upstream version.
# busybox 1.37.0-r32 became 1.37.0-r35 on 2026-12-16 and 1.37.0-r35 on 2026-12-17, same upstream version.
# musl/musl-utils 1.2.6-r3 became 1.2.6-r5 on 2026-12-30, same upstream version.
RUN apk add --no-cache libuuid=2.42.3-r1 zlib=1.4-r0 \
    libcrypto3=3.5.10-r0 libssl3=3.5.10-r0 krb5-libs=1.22.5-r0 \
    musl=1.2.6-r5 musl-utils=1.2.6-r5 \
    busybox=1.37.0-r35 busybox-binsh=1.37.0-r35 ssl_client=1.37.0-r35 \
    sqlite-libs=3.54.1-r2

# Bundle CA publico de Amazon RDS (us-east-2) para DATABASE_SSLMODE=verify-full en
# produccion. Solo certificados X.509 publicos, sin claves privadas; se copia como
# root a /etc/ssl/certs con permisos 0444 (solo lectura global). No agrega ni
# modifica paquetes apk (el contrato de paquetes Alpine de CI queda intacto).
COPY --chmod=0444 deployment/aws/certs/rds-us-east-2-bundle.crt /etc/ssl/certs/rds-us-east-2-bundle.crt

RUN adduser -S -D -h /home/appuser -s /sbin/nologin appuser

COPY --chown=appuser:appuser pyproject.toml README.md ./
COPY --chown=appuser:appuser requirements/runtime.lock ./requirements/runtime.lock

# Keep the locked runtime dependencies cacheable across application-only changes.
RUN pip install --no-cache-dir --requirement requirements/runtime.lock

COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser scripts ./scripts

RUN pip install --no-cache-dir --no-deps .

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD ["python", "-m", "scripts.healthcheck_runtime"]

USER appuser

CMD ["uvicorn", "app.web.main:app", "--host", "0.0.0.0", "--port", "8501"]
