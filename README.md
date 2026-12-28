# Mythos Leaderboard Discord Bot

Posts the Mythos Online top 50 leaderboards — Level, Melee, Distance, Magic, Defence — to a Discord channel. It edits the same messages each time, so the channel does not fill up with repeats.

## Option A: GitHub Actions + webhook (recommended)

Nothing has to stay running. GitHub runs this every 30 minutes.

1. Make a webhook in your Discord channel (Channel Settings > Integrations > Webhooks) and copy the URL.
2. Put this project in a GitHub repo.
3. Add an Actions secret called `DISCORD_WEBHOOK_URL` with that URL (repo Settings > Secrets and variables > Actions).
4. Enable GitHub Actions. You can also run it manually with Run workflow.

To run it once locally instead: `python mythos_discord_bot.py --webhook-once`. Put the webhook URL in `bot_config.json` or the `DISCORD_WEBHOOK_URL` environment variable.

## Option B: Run the bot yourself

This gives you slash commands, but the bot must be running.

1. Create a bot in the Discord Developer Portal.
2. Copy `bot_config.example.json` to `bot_config.json` and put your token in `token`.
3. Install the dependency: `python -m pip install discord.py`
4. Invite the bot with `bot` and `applications.commands` scopes, plus permission to view channels, send messages, embed links, and read history.
5. Run `python mythos_discord_bot.py` (or `START_MYTHOS_DISCORD_BOT.cmd` on Windows).

Commands:

- `/set category #channel` — pick the channel for a leaderboard (`all`, `level`, `melee`, `distance`, `magic`, `defense`)
- `/all` or `/fetchnow` — post all five
- `/level` `/melee` `/distance` `/magic` `/defense` `/defence` — post one
- `/player <name>` — find a player in the last fetched data
- `/status` — show current setup
- `/panel` — post Refresh/Status buttons

`bot_config.json` is your local config; do not commit it. `bot_state.json` stores message IDs so posts get edited instead of repeated.
