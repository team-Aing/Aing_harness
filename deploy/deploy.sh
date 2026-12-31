#!/usr/bin/env bash
# Installs or updates the service on an Ubuntu server. Run as a user with sudo:
#   bash deploy.sh https://<public host> [git ref]
# Secrets live in /etc/aing-harness.env, which only root can read. This script creates that file
# once and never prints or changes it afterwards.
#
# Every version is built in its own folder and `current` points to the one that runs, so the old
# version keeps serving during a build and comes back when the new one does not start.
# After the first run a timer deploys the `production` branch, which CI moves after its checks.
set -euo pipefail

ORIGIN=${1:?"Usage: deploy.sh https://<public host> [git ref]"}
REF=${2:-production}
REPO=https://github.com/team-Aing/Aing_harness.git
NODE=v24.24.0
UV=0.14.0
ROOT=/opt/aing
CURRENT=$ROOT/current
ENV_FILE=/etc/aing-harness.env

export UV_PYTHON_INSTALL_DIR=$ROOT/python UV_CACHE_DIR=$ROOT/cache
export PATH=$ROOT/node/bin:$ROOT/bin:$PATH

# Services run as other users, so the files must be readable for everyone.
umask 022
sudo install -d -o "$USER" "$ROOT" "$ROOT/bin" "$ROOT/releases"

# Building the web app needs more memory than a 2 GB server has free.
if [ ! -e /swapfile ]; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile >/dev/null
  echo "/swapfile none swap sw 0 0" | sudo tee -a /etc/fstab >/dev/null
  sudo swapon /swapfile
fi

# Downloads a file and its published checksum, and stops when they differ.
fetch() { # url file checksum-url
  curl -fsSL "$1" -o "$2"
  curl -fsSL "$3" | grep -E "[ *]$2\$" | sha256sum -c --quiet -
}

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
if [ "$(node --version 2>/dev/null)" != "$NODE" ]; then
  file=node-$NODE-linux-x64.tar.xz
  fetch "https://nodejs.org/dist/$NODE/$file" "$file" "https://nodejs.org/dist/$NODE/SHASUMS256.txt"
  rm -rf "$ROOT/node" && mkdir "$ROOT/node"
  tar -xJf "$file" -C "$ROOT/node" --strip-components=1
fi
if [ "$(uv --version 2>/dev/null | cut -d' ' -f2)" != "$UV" ]; then
  file=uv-x86_64-unknown-linux-gnu.tar.gz
  url=https://github.com/astral-sh/uv/releases/download/$UV/$file
  fetch "$url" "$file" "$url.sha256"
  tar -xzf "$file" -C "$ROOT/bin" --strip-components=1
fi

sha=$(git ls-remote "$REPO" "refs/heads/$REF" | cut -f1)
[ -n "$sha" ] || { echo "No branch $REF in $REPO" >&2; exit 1; }
release=$ROOT/releases/$sha
if [ -e "$release/.failed" ]; then
  echo "Version $sha did not start before. Remove $release to try it again." >&2
  exit 1
fi
if [ ! -e "$release/.built" ]; then
  rm -rf "$release"
  git init -q "$release"
  cd "$release"
  git fetch -q --depth 1 "$REPO" "$sha"
  git checkout -q --detach FETCH_HEAD
  uv sync --locked --no-dev --python 3.12
  (cd apps/web && npm ci --no-audit --no-fund && API_URL=http://127.0.0.1:8000 npm run build)
  touch .built
fi
cd "$release"

if ! sudo test -e "$ENV_FILE"; then
  key=$(.venv/bin/python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
  sed -e "s|^SESSION_KEY=.*|SESSION_KEY=$key|" -e "s|^WEB_ORIGIN=.*|WEB_ORIGIN=$ORIGIN|" .env.example |
    sudo install -m 600 /dev/stdin "$ENV_FILE"
fi

service() { # name, description, working directory, command, extra lines
  sudo tee "/etc/systemd/system/$1.service" >/dev/null <<UNIT
[Unit]
Description=$2
After=network-online.target
Wants=network-online.target

[Service]
DynamicUser=yes
WorkingDirectory=$3
ExecStart=$4
Environment=NODE_ENV=production PYTHONDONTWRITEBYTECODE=1
Restart=always
RestartSec=5
$5

[Install]
WantedBy=multi-user.target
UNIT
}
# The access log would hold the sign-in codes of the callback address.
service aing-api "aing harness API" "$CURRENT" \
  "$CURRENT/.venv/bin/uvicorn aing_api.main:app --host 127.0.0.1 --port 8000 --no-access-log" \
  "EnvironmentFile=$ENV_FILE"
service aing-web "aing harness web" "$CURRENT/apps/web" \
  "$ROOT/node/bin/node node_modules/next/dist/bin/next start --port 3000" ""
sudo tee /etc/systemd/system/aing-deploy.service >/dev/null <<UNIT
[Unit]
Description=Deploy the production branch of aing harness

[Service]
Type=oneshot
User=$USER
# Nothing to do while the running version is the newest one.
ExecCondition=/bin/sh -c 'sha=\$\$(git ls-remote $REPO refs/heads/production | cut -f1); \\
  test -n "\$\$sha" && test "\$\$sha" != "\$\$(basename "\$\$(readlink $CURRENT)")"'
ExecStart=/bin/bash $CURRENT/deploy/deploy.sh $ORIGIN production
UNIT
sudo tee /etc/systemd/system/aing-deploy.timer >/dev/null <<UNIT
[Unit]
Description=Look for a new production version every minute

[Timer]
OnBootSec=1min
OnUnitInactiveSec=1min

[Install]
WantedBy=timers.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable -q aing-web

configured() {
  ! sudo grep -Eq '^(GITHUB_CLIENT_ID|GITHUB_CLIENT_SECRET|GITHUB_APP_SLUG)=\s*$' "$ENV_FILE"
}
start() { # Points `current` at a release, restarts the services and waits until they answer.
  ln -sfn "$1" "$CURRENT"
  sudo systemctl restart aing-web
  curl -fsS -o /dev/null --retry 20 --retry-delay 1 --retry-all-errors http://127.0.0.1:3000/ ||
    return 1
  configured || return 0
  sudo systemctl enable -q aing-api
  sudo systemctl restart aing-api
  # Any answer will do: without a session every address is refused.
  curl -sS -o /dev/null --retry 20 --retry-delay 1 --retry-all-errors http://127.0.0.1:8000/
}
previous=$(readlink "$CURRENT" || true)
if ! start "$release"; then
  echo "Version $sha does not start." >&2
  touch "$release/.failed"
  if [ -n "$previous" ] && [ "$previous" != "$release" ]; then
    start "$previous" && echo "Went back to $(basename "$previous")." >&2
  fi
  exit 1
fi

# Keep the running version and the one before it.
find "$ROOT/releases" -mindepth 1 -maxdepth 1 ! -path "$release" ! -path "${previous:-none}" \
  -exec rm -rf {} +
sudo systemctl enable -q --now aing-deploy.timer
configured || cat <<TEXT
Fill in the GitHub values: sudo nano $ENV_FILE
Then run: sudo systemctl enable --now aing-api
TEXT
echo "Deployed ${sha:0:7} for $ORIGIN"
