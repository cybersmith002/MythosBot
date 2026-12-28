# Mythos Leaderboard Bot

Posts the Mythos Online top 50 leaderboards (Level, Melee, Distance, Magic, Defence) to Discord. It edits the same messages each time.

## For server owners

- Invite link: https://discord.com/oauth2/authorize?client_id=1586892134382960706&scope=bot%20applications.commands&permissions=2147568640
- Click the link to add the bot and its slash commands to your server. Nothing is posted until a person runs a command.
- Nothing to install or run. The one-time manual step for an admin: run `/all` in the channel where the leaderboards should go, or run `/set all #channel` first and then `/all` (or a category command).

Commands:

- `/set <category> <#channel>` — choose the channel for a leaderboard (`all`, `level`, `melee`, `distance`, `magic`, `defense`)
- `/all` or `/fetchnow` — update all five leaderboards now
- `/level`, `/melee`, `/distance`, `/magic`, `/defense`, `/defence` — update one leaderboard
- `/player <name>` — find a player in the latest data
- `/status` — show the current setup
- `/panel` — post Refresh/Status buttons

## For whoever hosts the bot (developer only, one-time)

### Option 1: Docker on Render, Railway, Fly, or your own server

- Set the `DISCORD_BOT_TOKEN` environment variable. Do not put a token in the image or commit `bot_config.json`.
- Locally: `docker build -t mythos-bot .` then `docker run -e DISCORD_BOT_TOKEN=... mythos-bot`
- Render: this repo includes `render.yaml` for a background worker using the Dockerfile. Set `DISCORD_BOT_TOKEN` in the Render dashboard.
- Railway/Fly/other hosts: point them at the Dockerfile and set the same environment variable.
- Note: host filesystems may be temporary. On Render the worker filesystem is ephemeral, so `bot_state.json` resets on redeploy. After a redeploy, run `/set` again in each server.

### Option 2: Run it locally

1. Create a bot in the Discord Developer Portal.
2. Install dependencies: `python -m pip install -r requirements.txt`
3. Copy `bot_config.example.json` to `bot_config.json` and put your token in `token`, or set `DISCORD_BOT_TOKEN`.
4. Run `python mythos_discord_bot.py` (or `START_MYTHOS_DISCORD_BOT.cmd` on Windows).

## Optional backup: GitHub Actions webhook mode

No bot stays running. GitHub Actions runs the script on a schedule and posts through a Discord webhook (webhook mode needs no installs; standard library only).

- Set the `DISCORD_WEBHOOK_URL` Actions secret to your channel webhook URL.
- Or run once locally: `python mythos_discord_bot.py --webhook-once` with `DISCORD_WEBHOOK_URL` set.
