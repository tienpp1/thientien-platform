FROM caddy:2.10.2-alpine@sha256:4c6e91c6ed0e2fa03efd5b44747b625fec79bc9cd06ac5235a779726618e530d
# The executable requests privileged ports. With cap_drop ALL the kernel
# refuses execve. Only 8080 and 8443 are used inside the container.
RUN setcap -r /usr/bin/caddy && test -z "$(getcap /usr/bin/caddy)"
ARG REVISION
LABEL org.opencontainers.image.revision=$REVISION
USER 10001:10001
