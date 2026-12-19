#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
for file in infra/scripts/*.sh infra/backup/*.sh; do bash -n "$file"; done
python3 -B -m unittest discover -s infra/scripts -p 'test_*.py'
export CADDY_IMAGE=tt-caddy:check API_IMAGE=tt-api:check UI_IMAGE=tt-ui:check RELEASE=check DEMO_HOST=localhost
export DEMO_DB_URL=placeholder DEMO_PG_ADMIN=placeholder DEMO_KEY=placeholder
compose=(docker compose --env-file /dev/null -f infra/docker-compose.prod.yml)
"${compose[@]}" config -q
"${compose[@]}" config --format json | python3 -c '
import json,sys
services=json.load(sys.stdin)["services"]
assert set(services)=={"postgres","backend","worker","frontend","caddy"}
for name,s in services.items():
    if name!="caddy": assert not s.get("ports")
    if name!="postgres":
        assert s["user"]=="10001:10001" and s["read_only"] and s["cap_drop"]==["ALL"]
        assert all(str(v.get("target","")).startswith("/tmp") for v in s.get("volumes",[]) if v["type"]=="tmpfs")
        assert all(v.startswith("/tmp:") for v in s.get("tmpfs",[]))
    if name in {"backend","worker"}:
        env=s["environment"]
        assert env["APP_MODE"]=="demo" and env["LLM_PROVIDER"]=="mock" and env["LLM_ALLOW_EXTERNAL"]=="false"
assert {v["host_ip"] for v in services["caddy"]["ports"]}=={"127.0.0.1"}'
image=$CADDY_IMAGE
docker build -t "$image" infra/caddy
for host in localhost demo.example.org; do
  tls=""
  if [[ $host == localhost ]]; then tls="tls internal"; fi
  docker run --rm --network none --read-only --tmpfs /data:uid=10001,gid=10001 --tmpfs /config:uid=10001,gid=10001 --cap-drop ALL --security-opt no-new-privileges --user 10001:10001 -i -e DEMO_HOST="$host" -e TLS_DIRECTIVE="$tls" "$image" caddy validate --adapter caddyfile --config - <infra/Caddyfile
done
