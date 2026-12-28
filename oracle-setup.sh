#!/usr/bin/env bash
set -euo pipefail

if ! command -v apt-get >/dev/null 2>&1; then
  echo "This script expects an Ubuntu VM (apt-get not found)."
  echo "Recreate the instance with a Canonical Ubuntu image and run it again."
  exit 1
fi

echo "Installing Docker and git..."
sudo apt-get update -y
sudo apt-get install -y docker.io docker-compose-v2 git
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER" || true

DIR="$HOME/MythosBot"
if [ -d "$DIR/.git" ]; then
  echo "Updating existing checkout in $DIR"
  git -C "$DIR" pull --ff-only
else
  git clone https://github.com/cybersmith002/MythosBot.git "$DIR"
fi
cd "$DIR"

if [ ! -f .env ]; then
  read -rsp "Paste the Discord bot token (input hidden): " TOKEN
  echo
  printf 'DISCORD_BOT_TOKEN=%s\n' "$TOKEN" > .env
  chmod 600 .env
  unset TOKEN
  echo "Saved token to $DIR/.env (mode 600). Never commit this file."
else
  echo "Found existing .env, keeping it."
fi

echo "Building and starting the bot..."
sudo docker compose up -d --build
sudo docker compose ps
echo "Logs: cd $DIR && sudo docker compose logs -f mythos-bot"
echo "Note: stop any other running copy of this bot (e.g. on a PC) before using this one, or Discord sessions will fight."
