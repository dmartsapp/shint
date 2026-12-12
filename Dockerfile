# syntax=docker/dockerfile:1

# --- Build stage -------------------------------------------------------
# Compiles a small, statically-linked (CGO_ENABLED=0) shint binary for
# whatever platform buildx is targeting (TARGETOS/TARGETARCH are set
# automatically by `docker buildx build --platform ...`).
FROM golang:1.27.5-alpine@sha256:373193bcdbf03ded14f4fce730caddd5fd877bebf719d7829c50a75589e45c8d AS builder

WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .

ARG TARGETOS
ARG TARGETARCH
ARG VERSION=dev

RUN CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -buildvcs=false -trimpath \
    -ldflags="-s -w -X main.Version=${VERSION}" \
    -o /out/shint .

# --- Release image -------------------------------------------------------
# What every release publishes (docker build --target release): the release's
# own Linux binary - built, checksummed and attested by the release workflow -
# copied in, so the image holds the same bytes as the published
# shint.linux.<arch>. The build context holds shint.linux.amd64 and
# shint.linux.arm64 and nothing else. Nothing runs here, so an arm64 image
# needs no emulation. Built from source, below, is still the default.
FROM gcr.io/distroless/static-debian12:nonroot@sha256:afa5c872c891853ca7fcf1f12c3edb23f7eeef36189728842dd51042ff57f7ab AS release
ARG TARGETARCH
COPY --chmod=0755 shint.linux.${TARGETARCH} /shint
ENTRYPOINT ["/shint"]
CMD ["--help"]

# --- Final stage ---------------------------------------------------------
# distroless/static carries CA certificates (needed for the "web" command's
# HTTPS requests) and nothing else - no shell, no package manager - keeping
# the image minimal and reducing attack surface. Runs as the built-in
# "nonroot" user.
FROM gcr.io/distroless/static-debian12:nonroot@sha256:afa5c872c891853ca7fcf1f12c3edb23f7eeef36189728842dd51042ff57f7ab

COPY --from=builder /out/shint /shint

ENTRYPOINT ["/shint"]
CMD ["--help"]
