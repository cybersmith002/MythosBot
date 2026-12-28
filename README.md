# Mythos Leaderboard Bot

Mythos Online Top 50s in Discord: Level, Melee, Distance, Magic, Defence.

## Add to your server

1. Open the invite and pick your server: https://discord.com/oauth2/authorize?client_id=1586892134382960706&scope=bot%20applications.commands&permissions=2147568640
2. Authorize.
3. In the channel for the leaderboards, an admin runs `/all`.

Nothing posts until someone runs a command.

## Commands

- `/set <category> <#channel>` — category channel (`all`, `level`, `melee`, `distance`, `magic`, `defense`)
- `/all`, `/fetchnow` — update all five
- `/level`, `/melee`, `/distance`, `/magic`, `/defense`, `/defence` — update one
- `/player <name>` — look up a player
- `/status` — show setup
- `/panel` — post control buttons
- `/invite` — post Add to Server button

Setup commands need Manage Server.

## Run it yourself

1. Create an app and bot in the Discord Developer Portal. Public Bot and Guild Install on.
2. Copy `bot_config.example.json` to `bot_config.json` and add your token. Do not commit `bot_config.json`.
3. `python -m pip install -r requirements.txt`
4. `python mythos_discord_bot.py`

Docker: `docker build -t mythos-bot . && docker run -e DISCORD_BOT_TOKEN=... mythos-bot`

Bot must stay running. If `bot_state.json` is lost, run `/set` again.
