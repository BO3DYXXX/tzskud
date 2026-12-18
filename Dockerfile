FROM python:3.12-slim AS libredwg-builder

ARG LIBREDWG_VERSION=0.15

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    xz-utils \
    gcc \
    make \
    libc6-dev \
    pkg-config \
    libpcre2-dev \
    && rm -rf /var/lib/apt/lists/*

RUN (curl -fsSL "https://github.com/LibreDWG/libredwg/releases/download/${LIBREDWG_VERSION}/libredwg-${LIBREDWG_VERSION}.tar.xz" -o /tmp/libredwg.tar.xz \
        || curl -fsSL "https://ftp.gnu.org/gnu/libredwg/libredwg-${LIBREDWG_VERSION}.tar.xz" -o /tmp/libredwg.tar.xz) \
    && tar -xf /tmp/libredwg.tar.xz -C /tmp \
    && cd "/tmp/libredwg-${LIBREDWG_VERSION}" \
    && CFLAGS="-O1 -g0" ./configure --prefix=/usr/local --disable-bindings \
    && make -j"$(nproc)" -C src \
    && make -j"$(nproc)" -C programs \
    && make -C src install-strip \
    && make -C programs install-strip \
    && ldconfig \
    && rm -rf /tmp/libredwg.tar.xz "/tmp/libredwg-${LIBREDWG_VERSION}" \
    && /usr/local/bin/dwg2dxf --version \
    && /usr/local/bin/dxf2dwg --version


FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ_STUDIO_DATA_DIR=/app/data

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-liberation \
    fonts-dejavu-core \
    libpcre2-8-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=libredwg-builder /usr/local/lib/libredwg.so* /usr/local/lib/
COPY --from=libredwg-builder /usr/local/bin/dwg2dxf /usr/local/bin/dxf2dwg /usr/local/bin/dwgread /usr/local/bin/dwglayers /usr/local/bin/

RUN ldconfig && dwg2dxf --version && dxf2dwg --version

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN mkdir -p /app/data /app/input

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/cad/status || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
