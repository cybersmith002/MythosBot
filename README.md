# Mythos Leaderboard Bot

Posts the Mythos Online Top 50 leaderboards (Level, Melee, Distance, Magic, Defence) to Discord. One message per leaderboard, edited in place.

## Add to your server

1. Open the invite link: https://discord.com/oauth2/authorize?client_id=1586892134382960706&scope=bot%20applications.commands&permissions=2147568640
2. Pick a server where you have Manage Server permission and click Authorize.
3. In the channel where the leaderboards should go, an admin runs `/all`.

Nothing is posted until someone runs a command.

## Commands

- `/set <category> <#channel>` — send one leaderboard to a specific channel (`all`, `level`, `melee`, `distance`, `magic`, `defense`)
- `/all` — update all five leaderboards now
- `/fetchnow` — same as `/all`
- `/level` — update only the Level leaderboard
- `/melee` — update only the Melee leaderboard
- `/distance` — update only the Distance leaderboard
- `/magic` — update only the Magic leaderboard
- `/defense` — update only the Defence leaderboard
- `/defence` — same as `/defense`
- `/player <name>` — find a player in the latest fetched data
- `/status` — show the current channel setup
- `/panel` — post Refresh/Status buttons
- `/invite` — post an Add to Server button in this channel

Commands that change setup need Manage Server permission.

## Run the bot yourself

Only the person hosting the bot needs this. Server owners do not.

1. Create an app and bot in the Discord Developer Portal. Turn on Public Bot and Guild Install.
2. Copy `bot_config.example.json` to `bot_config.json` and put your bot token in `token` (or set `DISCORD_BOT_TOKEN`). Never commit `bot_config.json`.
3. Install dependencies: `python -m pip install -r requirements.txt`
4. Run it: `python mythos_discord_bot.py` (Windows: `START_MYTHOS_DISCORD_BOT.cmd`)

Docker instead: `docker build -t mythos-bot .` then `docker run -e DISCORD_BOT_TOKEN=... mythos-bot`

The bot must stay running to answer commands. If `bot_state.json` is lost on a redeploy, run `/set` again in each server.
