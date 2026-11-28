# syntax=docker/dockerfile:1.7
# Root filesystems are produced for TARGETPLATFORM, never emulated at runtime.
FROM alpine:3.22 AS alpine322
RUN apk add --no-cache bash ca-certificates curl iproute2 procps && touch /seed.tar.gz && tar -czf /seed.tar.gz --exclude=./seed.tar.gz --exclude=./proc --exclude=./sys --exclude=./dev -C / .
FROM alpine:3.23 AS alpine323
RUN apk add --no-cache bash ca-certificates curl iproute2 procps && touch /seed.tar.gz && tar -czf /seed.tar.gz --exclude=./seed.tar.gz --exclude=./proc --exclude=./sys --exclude=./dev -C / .
FROM ubuntu:22.04 AS ubuntu2204
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends bash ca-certificates curl iproute2 procps && rm -rf /var/lib/apt/lists/* && touch /seed.tar.gz && tar -czf /seed.tar.gz --exclude=./seed.tar.gz --exclude=./proc --exclude=./sys --exclude=./dev -C / .
FROM ubuntu:24.04 AS ubuntu2404
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends bash ca-certificates curl iproute2 procps && rm -rf /var/lib/apt/lists/* && touch /seed.tar.gz && tar -czf /seed.tar.gz --exclude=./seed.tar.gz --exclude=./proc --exclude=./sys --exclude=./dev -C / .
FROM debian:12-slim AS debian12
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends bash ca-certificates curl iproute2 procps && rm -rf /var/lib/apt/lists/* && touch /seed.tar.gz && tar -czf /seed.tar.gz --exclude=./seed.tar.gz --exclude=./proc --exclude=./sys --exclude=./dev -C / .
FROM debian:13-slim AS debian13
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends bash ca-certificates curl iproute2 procps && rm -rf /var/lib/apt/lists/* && touch /seed.tar.gz && tar -czf /seed.tar.gz --exclude=./seed.tar.gz --exclude=./proc --exclude=./sys --exclude=./dev -C / .

FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS helper
ARG TARGETARCH
WORKDIR /src
COPY go.mod ./
COPY cmd ./cmd
RUN go test ./... && CGO_ENABLED=0 GOOS=linux GOARCH=$TARGETARCH go build -trimpath -ldflags='-s -w' -o /resources ./cmd/resources

FROM debian:13-slim AS proot-build
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends build-essential pkg-config libtalloc-dev git ca-certificates
COPY patches/proot-arm64-faccessat2.patch /tmp/proot.patch
RUN git clone --depth 1 --branch v5.5.0 --recurse-submodules https://github.com/proot-me/proot.git /src/proot && test "$(git -C /src/proot rev-parse HEAD)" = 25dc6a3134891f98a79f57ce1c2c1b23ff15cad1 && git -C /src/proot apply /tmp/proot.patch && tar --exclude=.git -czf /proot-source.tar.gz -C /src proot && make -C /src/proot/src -j2 WITHOUT_PYTHON=1 proot && strip /src/proot/src/proot

FROM debian:13-slim
LABEL org.opencontainers.image.title="Minux" \
      org.opencontainers.image.authors="CodeX + WorldSpace.cloud" \
      org.opencontainers.image.source="https://github.com/worldspacecloud/Minux"
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends bash libtalloc2 tini ca-certificates && rm -rf /var/lib/apt/lists/* && groupadd -g 1000 container && useradd -m -u 1000 -g container -d /home/container container
COPY --from=proot-build /src/proot/src/proot /usr/local/bin/proot
COPY --from=proot-build /proot-source.tar.gz /usr/share/minux/proot-source.tar.gz
COPY --from=alpine322 /seed.tar.gz /opt/minux/seeds/alpine-3.22.tar.gz
COPY --from=alpine323 /seed.tar.gz /opt/minux/seeds/alpine-3.23.tar.gz
COPY --from=ubuntu2204 /seed.tar.gz /opt/minux/seeds/ubuntu-22.04.tar.gz
COPY --from=ubuntu2404 /seed.tar.gz /opt/minux/seeds/ubuntu-24.04.tar.gz
COPY --from=debian12 /seed.tar.gz /opt/minux/seeds/debian-12.tar.gz
COPY --from=debian13 /seed.tar.gz /opt/minux/seeds/debian-13.tar.gz
COPY --from=helper /resources /opt/minux/bin/resources
COPY scripts/entrypoint.sh scripts/setup.sh /opt/minux/
COPY scripts/console /opt/minux/console
RUN chmod 755 /opt/minux/*.sh /opt/minux/console && chmod 644 /opt/minux/console/* && cd /opt/minux/seeds && sha256sum *.tar.gz > SHA256SUMS
ENV HOME=/home/container USER=container TERM=xterm-256color
USER container
WORKDIR /home/container
ENTRYPOINT ["/usr/bin/tini", "-g", "--", "/opt/minux/entrypoint.sh"]
