# Mythos Leaderboard Discord Bot

Posts Mythos Online Top 50 leaderboards (Level, Melee, Distance, Magic, Defence) to Discord.

- Source: https://playmythosonline.com/leaderboard
- Sequential fetches (one category at a time, small delay) to avoid burst/rate-limit issues
- Updates existing messages (no spam)
- Shows rank movement markers (`▲`, `▼`, `NEW`, `+LVL`) when ranks change

## Option A — No-host mode (recommended)

Runs on GitHub Actions every 30 minutes. No PC/server required.

1. Create a Discord webhook in the target channel (Channel Settings → Integrations → Webhooks).
2. Put this project in a GitHub repo.
3. In GitHub repo settings, add Actions secret:
   - `DISCORD_WEBHOOK_URL` = your webhook URL
4. Enable GitHub Actions. The workflow (`.github/workflows/update-leaderboards.yml`) runs every 30 minutes and can also be run manually with **Run workflow**.

Manual local webhook run:
```bash
python mythos_discord_bot.py --webhook-once
```

## Option B — Discord bot mode (slash commands)

Requires the bot process to be running somewhere.

1. Create a Discord application/bot in the Discord Developer Portal.
2. Copy `bot_config.example.json` to `bot_config.json` and set your bot token.
3. Install dependency:
   ```bash
   python -m pip install discord.py
   ```
4. Invite the bot with `bot` + `applications.commands` scopes and permissions to view/send/embed/read history.
5. Run:
   ```bash
   python mythos_discord_bot.py
   ```
   (Windows: `START_MYTHOS_DISCORD_BOT.cmd`)

### Slash commands
- `/set category #channel` — map a leaderboard to a channel (`all`, `level`, `melee`, `distance`, `magic`, `defense`)
- `/all` or `/fetchnow` — fetch and post all leaderboards (sequential)
- `/level` `/melee` `/distance` `/magic` `/defense` — fetch and post one leaderboard
- `/player <name>` — look up a player in the latest fetched data
- `/status` — show current config
- `/panel` — post Refresh/Status buttons

## Config

`bot_config.json` (not committed):
```json
{
  "token": "DISCORD_BOT_TOKEN",
  "webhook_url": "DISCORD_WEBHOOK_URL"
}
```

`bot_state.json` stores message IDs/state so updates edit existing posts.

## Notes
- Webhook mode is the easiest "set and forget" option.
- Bot mode is manual/interactive and needs a host while running.
