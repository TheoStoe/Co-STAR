#!/usr/bin/env bash
# Deploy tracked backend source and a fresh webpage build; preserve server credentials and SQLite.
set -euo pipefail
cd "$(dirname "$0")/.."
if ! git diff --quiet || ! git diff --cached --quiet; then
    echo 'Commit tracked changes before deploying.' >&2
    exit 1
fi
target="${1:-root@2.31.149.178}"
release="$(git rev-parse --short HEAD)-$(date -u +%Y%m%dT%H%M%SZ)"
npm --prefix webpage run build
ssh "$target" "install -d -m 755 /opt/costar/releases/$release"
git archive HEAD backend ios/CoStar/Services/SampleData.swift evaluation_criteria | ssh "$target" "tar -x -C /opt/costar/releases/$release"
rsync -az webpage/dist/ "$target:/opt/costar/releases/$release/webpage/"
ssh "$target" bash -s -- "$release" <<'REMOTE'
set -euo pipefail
release="$1"
root="/opt/costar/releases/$release"
ln -s /etc/costar/backend.env "$root/backend/.env"
ln -s /var/lib/costar/audio_cache "$root/backend/audio_cache"
ln -s /var/lib/costar/logs "$root/backend/logs"
(cd "$root/backend" && /opt/costar/venv/bin/python -m pytest -q)
previous="$(readlink -f /opt/costar/current)"
ln -s "$root" /opt/costar/current.next
mv -Tf /opt/costar/current.next /opt/costar/current
systemctl restart costar-backend
healthy=0
for attempt in 1 2 3 4 5; do
    if curl -fsS http://127.0.0.1:8100/health >/dev/null 2>&1; then healthy=1; break; fi
    sleep 1
done
if [ "$healthy" != 1 ]; then
    ln -s "$previous" /opt/costar/current.rollback
    mv -Tf /opt/costar/current.rollback /opt/costar/current
    systemctl restart costar-backend
    echo 'Backend failed health check; restored previous release.' >&2
    exit 1
fi
nginx -t
systemctl reload nginx
printf 'Deployed %s\n' "$release"
REMOTE
curl -fsS https://co-star.tech/health
