from __future__ import annotations
import json, os, re, time, asyncio, urllib.request, urllib.error, urllib.parse, sys
from datetime import datetime, timezone

try:
    import discord
    from discord import app_commands
    from discord.ext import commands
except Exception:
    discord = None
    app_commands = None
    commands = None

BASE = "https://play.playmythosonline.com/api/leaderboard"
CATEGORIES = [
    ("Level", "level"),
    ("Melee", "melee"),
    ("Distance", "distance"),
    ("Magic", "magic"),
    ("Defence", "defence"),
]
DELAY_SEC = 0.4
TIMEOUT = 20
HEADERS = {"User-Agent": "MythosDiscordBot/1.0 (sequential leaderboard fetch; respectful)"}
HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "bot_config.json")
STATE_PATH = os.path.join(HERE, "bot_state.json")

def now():
    return int(time.time())

def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)

def load_config():
    if not os.path.exists(CONFIG_PATH):
        return {}
    with open(CONFIG_PATH, "r", encoding="utf-8-sig") as f:
        return json.load(f)

def sanitize_text(value, limit=32):
    s = str(value).replace("`", "'")
    s = re.sub(r"[\x00-\x1f\x7f]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"<@[!&]?[^>]*>", "", s)
    s = re.sub(r"<#[^>]*>", "", s)
    s = re.sub(r"(?i)@(?=(?:everyone|here)\b)", "@\u200b", s)
    return s[:limit]

def level_value(v):
    if isinstance(v, bool):
        return v
    try:
        iv = int(str(v).strip(), 10)
    except Exception:
        return v
    return iv if 0 <= iv <= 1000000 else v

def save_config(cfg):
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    os.replace(tmp, CONFIG_PATH)

def load_state():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, STATE_PATH)

MAX_RESPONSE_BYTES = 1048576

class _HostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlparse(newurl).hostname != "play.playmythosonline.com":
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    t0 = time.time()
    opener = urllib.request.build_opener(_HostRedirect())
    try:
        with opener.open(req, timeout=TIMEOUT) as resp:
            body = resp.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                return None, b"", int((time.time() - t0) * 1000), "Response too large"
            return resp.status, body, int((time.time() - t0) * 1000), None
    except urllib.error.HTTPError as e:
        body = e.read(MAX_RESPONSE_BYTES + 1) if hasattr(e, "read") else b""
        if len(body) > MAX_RESPONSE_BYTES:
            body = b""
        return e.code, body, int((time.time() - t0) * 1000), str(e)
    except Exception as e:
        return None, b"", int((time.time() - t0) * 1000), str(e)

def fetch_one_category(cat_name, skill):
    captured_at = now()
    url = f"{BASE}?skill={skill}"
    status, body, ms, err = fetch(url)
    log(f"[{cat_name}] status={status} ms={ms} bytes={len(body)} err={err or ''}")
    if status != 200:
        return None, captured_at, f"HTTP {status}" + (f" ({err})" if err else "")
    data = json.loads(body.decode("utf-8"))
    entries = data.get(cat_name)
    if not isinstance(entries, list):
        for k, v in data.items():
            if k.lower() == cat_name.lower() and isinstance(v, list):
                entries = v
                break
    if isinstance(entries, list):
        return entries[:50], captured_at, None
    return None, captured_at, "Missing category data"

def fetch_all_sequential():
    results = {}
    errors = {}
    captured_at = now()
    for i, (cat_name, skill) in enumerate(CATEGORIES):
        url = f"{BASE}?skill={skill}"
        status, body, ms, err = fetch(url)
        log(f"[{cat_name}] status={status} ms={ms} bytes={len(body)} err={err or ''}")
        if status == 200:
            try:
                data = json.loads(body.decode("utf-8"))
                entries = data.get(cat_name)
                if not isinstance(entries, list):
                    for k, v in data.items():
                        if k.lower() == cat_name.lower() and isinstance(v, list):
                            entries = v
                            break
                if isinstance(entries, list):
                    results[cat_name] = entries[:50]
                else:
                    errors[cat_name] = "Missing category data"
            except Exception as e:
                errors[cat_name] = f"Parse error: {e}"
        elif status == 429:
            errors[cat_name] = "Rate limited (429)"
            log("  429 rate limited; backing off 30s and stopping this cycle")
            time.sleep(30)
            break
        else:
            errors[cat_name] = f"HTTP {status}" + (f" ({err})" if err else "")
        if i < len(CATEGORIES) - 1:
            time.sleep(DELAY_SEC)
    return results, captured_at, errors

def normalize_entries(entries):
    out = []
    for e in entries or []:
        if isinstance(e, list) and len(e) >= 3:
            out.append([str(e[0]), str(e[1]), level_value(e[2])])
    return out

def build_messages_for_category(cat_name, entries, captured_at, old_entries=None):
    old_norm = normalize_entries(old_entries) if isinstance(old_entries, list) else []
    old_map = {e[0].lower(): (i + 1, e[2]) for i, e in enumerate(old_norm)}
    lines = []
    for i, entry in enumerate(entries[:50], start=1):
        if not isinstance(entry, list) or len(entry) < 3:
            continue
        name, cls, lvl = str(entry[0]), sanitize_text(entry[1], 16), level_value(entry[2])
        cls_short = {"Melee": "Mle", "Distance": "Dst", "Magic": "Mag", "Defence": "Def"}.get(cls, cls[:3])
        tag = ""
        key = name.lower()
        name = sanitize_text(name)
        if old_map:
            if key not in old_map:
                tag = " NEW"
            else:
                old_rank, old_lvl = old_map[key]
                if i < old_rank:
                    tag = f" ▲{old_rank - i}"
                elif i > old_rank:
                    tag = f" ▼{i - old_rank}"
                elif old_lvl != lvl:
                    tag = " +LVL"
        lines.append(f"{i:>2}. {name} ({cls_short}) {sanitize_text(lvl)}{tag}")
    header = f"**{cat_name} Top 50 — Mythos Online**"
    body = "```\n" + ("\n".join(lines) if lines else "No data") + "\n```"
    msg = "\n".join([header, body, "Created by Rip"])
    if len(msg) > 2000:
        lines2 = []
        for i, entry in enumerate(entries[:50], start=1):
            if not isinstance(entry, list) or len(entry) < 3:
                continue
            name, cls, lvl = sanitize_text(entry[0], 16), sanitize_text(entry[1], 16), sanitize_text(level_value(entry[2]))
            cls_short = {"Melee": "Mle", "Distance": "Dst", "Magic": "Mag", "Defence": "Def"}.get(cls, cls[:3])
            lines2.append(f"{i:>2}.{name[:16]} {cls_short}{lvl}")
        body = "```\n" + "\n".join(lines2) + "\n```"
        msg = "\n".join([header, body, "Created by Rip"])
    return [msg]

def get_guild_cfg(state, guild_id):
    guilds = state.setdefault("guilds", {})
    g = guilds.setdefault(str(guild_id), {"channel_id": None, "channels": {}, "message_ids": {}, "last": {}})
    g.setdefault("channels", {})
    g.setdefault("message_ids", {})
    g.setdefault("last", {})
    return g

def channel_for_category(gcfg, cat_name):
    channels = gcfg.get("channels", {})
    if channels:
        return channels.get(cat_name)
    return gcfg.get("channel_id")

def is_manager_member(member: discord.Member) -> bool:
    perms = member.guild_permissions
    return perms.manage_guild or perms.administrator

def is_manager(interaction: discord.Interaction) -> bool:
    if not isinstance(interaction.user, discord.Member):
        return False
    return interaction.user.guild_permissions.manage_guild or interaction.user.guild_permissions.administrator

async def post_results_to_guild(bot: commands.Bot, guild_id: int, results: dict, captured_at: int, state: dict, force: bool = False):
    gcfg = get_guild_cfg(state, guild_id)
    msg_ids = gcfg.setdefault("message_ids", {})
    last = gcfg.setdefault("last", {})
    any_changes = False
    posted = 0
    for cat_name, _skill in CATEGORIES:
        entries = results.get(cat_name)
        if not isinstance(entries, list):
            continue
        channel_id = channel_for_category(gcfg, cat_name)
        if not channel_id:
            log(f"  skip {cat_name}: no channel set")
            continue
        channel = bot.get_channel(int(channel_id))
        if channel is None:
            try:
                channel = await bot.fetch_channel(int(channel_id))
            except Exception as e:
                log(f"  cannot access channel {channel_id} for {cat_name}: {e}")
                continue
        old_entries = last.get(cat_name, {}).get("entries")
        new_norm = normalize_entries(entries)
        old_norm = normalize_entries(old_entries) if isinstance(old_entries, list) else None
        changed = force or (old_norm != new_norm)
        if changed:
            any_changes = True
            messages = build_messages_for_category(cat_name, entries, captured_at, old_entries if isinstance(old_entries, list) else None)
            existing = msg_ids.get(cat_name, [])
            last_chan = last.get(cat_name, {}).get("channel_id")
            if str(last_chan) != str(channel_id):
                existing = []
            new_ids = []
            for idx, content in enumerate(messages):
                mid = existing[idx] if idx < len(existing) else None
                msg_obj = None
                if mid:
                    try:
                        msg_obj = await channel.fetch_message(int(mid))
                        await msg_obj.edit(content=content, allowed_mentions=discord.AllowedMentions(users=False, roles=False, everyone=False, replied_user=False))
                    except Exception:
                        msg_obj = None
                if msg_obj is None:
                    try:
                        msg_obj = await channel.send(content, allowed_mentions=discord.AllowedMentions(users=False, roles=False, everyone=False, replied_user=False))
                    except Exception as e:
                        log(f"  send failed {cat_name}: {e}")
                        msg_obj = None
                if msg_obj is not None:
                    new_ids.append(str(msg_obj.id))
                await asyncio.sleep(0.2)
            msg_ids[cat_name] = new_ids
            last[cat_name] = {"entries": new_norm, "channel_id": str(channel_id)}
            save_state(state)
            posted += 1
        else:
            log(f"  no changes for {cat_name}")
    if not any_changes:
        return True, "No changes detected."
    return True, f"Updated {posted} categories."

if commands is not None:
    class MythosBot(commands.Bot):
        def __init__(self):
            intents = discord.Intents.default()
            super().__init__(command_prefix="!", intents=intents, help_command=None, allowed_mentions=discord.AllowedMentions(users=False, roles=False, everyone=False, replied_user=False))
            self.state = load_state()
            self.last_results = None
            self.last_captured_at = None
            self.fetch_lock = asyncio.Lock()
            self.fetch_last = {}

        async def setup_hook(self):
            self.add_view(ControlView(self))
            try:
                synced = await self.tree.sync()
                log(f"Synced {len(synced)} global command(s)")
            except Exception as e:
                log(f"Command sync failed: {e}")

        async def on_ready(self):
            log(f"Logged in as {self.user} (id={self.user.id})")
            log(f"Invite URL: https://discord.com/oauth2/authorize?client_id={self.user.id}&scope=bot%20applications.commands&permissions=2147568640")
            try:
                for g in self.guilds:
                    self.tree.clear_commands(guild=g)
                    await self.tree.sync(guild=g)
                log("Cleared guild command duplicates")
            except Exception as e:
                log(f"Guild command cleanup warning: {e}")

    bot = MythosBot()

    async def do_fetch_and_post(interaction: discord.Interaction, force: bool = True):
        if interaction.guild is None:
            await interaction.followup.send("Use this in a server.", ephemeral=True)
            return
        if not is_manager(interaction):
            await interaction.followup.send("You need Manage Server permission.", ephemeral=True)
            return
        if bot.fetch_lock.locked():
            await interaction.followup.send("A fetch is already running. Try again in a few seconds.", ephemeral=True)
            return
        if now() - bot.fetch_last.get(interaction.guild_id, 0) < 10:
            await interaction.followup.send("Please wait a few seconds between fetches.", ephemeral=True)
            return
        bot.fetch_last[interaction.guild_id] = now()
        gcfg = get_guild_cfg(bot.state, interaction.guild_id)
        if not channel_for_category(gcfg, "Level") and not gcfg.get("channels") and not gcfg.get("channel_id"):
            gcfg["channel_id"] = str(interaction.channel_id)
            save_state(bot.state)
        async with bot.fetch_lock:
            try:
                results, captured_at, errors = await asyncio.to_thread(fetch_all_sequential)
            except Exception as e:
                await interaction.followup.send(f"Fetch failed: {e}", ephemeral=True)
                return
            bot.last_results = results
            bot.last_captured_at = captured_at
            if not results:
                err = "; ".join([f"{k}: {v}" for k, v in errors.items()]) or "Unknown error"
                await interaction.followup.send(f"No leaderboard data fetched. {err}", ephemeral=True)
                return
            ok, msg = await post_results_to_guild(bot, interaction.guild_id, results, captured_at, bot.state, force=force)
            if ok:
                bot.state["last_run_at"] = captured_at
                save_state(bot.state)
                extra = ""
                if errors:
                    extra = " | Errors: " + "; ".join([f"{k}: {v}" for k, v in errors.items()])
                await interaction.followup.send(f"{msg}{extra}", ephemeral=True)
            else:
                await interaction.followup.send(f"Fetched data but could not post: {msg}", ephemeral=True)

    async def post_one_category(interaction: discord.Interaction, cat_name: str, skill: str):
        if interaction.guild is None:
            await interaction.response.send_message("Use this in a server.", ephemeral=True)
            return
        if not is_manager(interaction):
            await interaction.response.send_message("You need Manage Server permission.", ephemeral=True)
            return
        gcfg = get_guild_cfg(bot.state, interaction.guild_id)
        target = channel_for_category(gcfg, cat_name)
        if not target:
            await interaction.response.send_message(f"No channel set for {cat_name}. Use `/set {cat_name.lower()} #channel` first.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        if bot.fetch_lock.locked():
            await interaction.followup.send("A fetch is already running. Try again in a few seconds.", ephemeral=True)
            return
        if now() - bot.fetch_last.get(interaction.guild_id, 0) < 10:
            await interaction.followup.send("Please wait a few seconds between fetches.", ephemeral=True)
            return
        bot.fetch_last[interaction.guild_id] = now()
        async with bot.fetch_lock:
            try:
                entries, captured_at, err = await asyncio.to_thread(fetch_one_category, cat_name, skill)
            except Exception as e:
                await interaction.followup.send(f"Fetch failed: {e}", ephemeral=True)
                return
            if not isinstance(entries, list):
                await interaction.followup.send(f"No data fetched for {cat_name}. {err or ''}".strip(), ephemeral=True)
                return
            results = {cat_name: entries}
            bot.last_results = (bot.last_results or {})
            bot.last_results[cat_name] = entries
            bot.last_captured_at = captured_at
            ok, msg = await post_results_to_guild(bot, interaction.guild_id, results, captured_at, bot.state, force=True)
            bot.state["last_run_at"] = captured_at
            save_state(bot.state)
            await interaction.followup.send(f"{cat_name}: {msg}", ephemeral=True)

    class ControlView(discord.ui.View):
        def __init__(self, bot_ref: MythosBot):
            super().__init__(timeout=None)
            self.bot_ref = bot_ref

        async def _check(self, interaction: discord.Interaction) -> bool:
            if interaction.guild is None or not isinstance(interaction.user, discord.Member):
                await interaction.response.send_message("Use this in a server.", ephemeral=True)
                return False
            if not is_manager_member(interaction.user):
                await interaction.response.send_message("You need Manage Server permission to use this.", ephemeral=True)
                return False
            return True

        @discord.ui.button(label="Refresh Now", style=discord.ButtonStyle.primary, emoji="🔄", custom_id="mythos_refresh")
        async def refresh_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
            if not await self._check(interaction):
                return
            await interaction.response.defer(ephemeral=True, thinking=True)
            await do_fetch_and_post(interaction, force=True)

        @discord.ui.button(label="Status", style=discord.ButtonStyle.secondary, emoji="ℹ️", custom_id="mythos_status")
        async def status_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
            if interaction.guild is None:
                await interaction.response.send_message("Use this in a server.", ephemeral=True)
                return
            if not isinstance(interaction.user, discord.Member) or not is_manager_member(interaction.user):
                await interaction.response.send_message("You need Manage Server permission.", ephemeral=True)
                return
            gcfg = get_guild_cfg(self.bot_ref.state, interaction.guild_id)
            channel_id = gcfg.get("channel_id")
            last = self.bot_ref.state.get("last_run_at")
            last_str = datetime.fromtimestamp(last, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if last else "never"
            chan_map = gcfg.get("channels", {})
            mapping = ", ".join([f"{k}: <#{v}>" for k, v in chan_map.items()]) if chan_map else "none (using default)"
            msg = (f"**Mythos Bot Status**\n"
                   f"Default channel: {('<#' + str(channel_id) + '>') if channel_id else 'not set'}\n"
                   f"Per-category: {mapping}\n"
                   f"Last fetch: {last_str}\n"
                   f"Mode: slash commands only (no auto-fetch)")
            await interaction.response.send_message(msg, ephemeral=True)

    @bot.tree.command(name="set", description="Set a leaderboard to post in a specific channel. Example: /set level #leaderboards")
    @app_commands.default_permissions(manage_guild=True)
    @app_commands.describe(category="Leaderboard category (or all)", channel="Target channel")
    @app_commands.choices(category=[
        app_commands.Choice(name="all", value="All"),
        app_commands.Choice(name="level", value="Level"),
        app_commands.Choice(name="melee", value="Melee"),
        app_commands.Choice(name="distance", value="Distance"),
        app_commands.Choice(name="magic", value="Magic"),
        app_commands.Choice(name="defense", value="Defence"),
    ])
    async def set_cmd(interaction: discord.Interaction, category: app_commands.Choice[str], channel: discord.TextChannel):
        if interaction.guild is None:
            await interaction.response.send_message("Use this in a server.", ephemeral=True)
            return
        if not is_manager(interaction):
            await interaction.response.send_message("You need Manage Server permission.", ephemeral=True)
            return
        gcfg = get_guild_cfg(bot.state, interaction.guild_id)
        if category.value == "All":
            gcfg["channel_id"] = str(channel.id)
            gcfg["channels"] = {}
            save_state(bot.state)
            await interaction.response.send_message(f"All leaderboards will post to {channel.mention} (default).", ephemeral=True)
            return
        gcfg.setdefault("channels", {})[category.value] = str(channel.id)
        if not gcfg.get("channel_id"):
            gcfg["channel_id"] = str(channel.id)
        save_state(bot.state)
        await interaction.response.send_message(f"{category.value} leaderboard will post to {channel.mention}.", ephemeral=True)

    @bot.tree.command(name="status", description="Show Mythos bot status.")
    @app_commands.default_permissions(manage_guild=True)
    async def status_cmd(interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message("Use this in a server.", ephemeral=True)
            return
        if not is_manager(interaction):
            await interaction.response.send_message("You need Manage Server permission.", ephemeral=True)
            return
        gcfg = get_guild_cfg(bot.state, interaction.guild_id)
        channel_id = gcfg.get("channel_id")
        last = bot.state.get("last_run_at")
        last_str = datetime.fromtimestamp(last, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if last else "never"
        chan_map = gcfg.get("channels", {})
        mapping = ", ".join([f"{k}: <#{v}>" for k, v in chan_map.items()]) if chan_map else "none (using default)"
        msg = (f"**Mythos Bot Status**\n"
               f"Default channel: {('<#' + str(channel_id) + '>') if channel_id else 'not set'}\n"
               f"Per-category: {mapping}\n"
               f"Last fetch: {last_str}\n"
               f"Source: https://playmythosonline.com/leaderboard\n"
               f"Mode: slash commands only (no auto-fetch)")
        await interaction.response.send_message(msg, ephemeral=True)

    @bot.tree.command(name="fetchnow", description="Fetch and update all leaderboards now (sequential).")
    @app_commands.default_permissions(manage_guild=True)
    async def fetchnow_cmd(interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message("Use this in a server.", ephemeral=True)
            return
        if not is_manager(interaction):
            await interaction.response.send_message("You need Manage Server permission.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        await do_fetch_and_post(interaction, force=True)

    @bot.tree.command(name="all", description="Fetch and update all leaderboards now (alias).")
    @app_commands.default_permissions(manage_guild=True)
    async def all_cmd(interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message("Use this in a server.", ephemeral=True)
            return
        if not is_manager(interaction):
            await interaction.response.send_message("You need Manage Server permission.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        await do_fetch_and_post(interaction, force=True)

    @bot.tree.command(name="level", description="Fetch and update only the Level Top 50 leaderboard.")
    @app_commands.default_permissions(manage_guild=True)
    async def level_cmd(interaction: discord.Interaction):
        await post_one_category(interaction, "Level", "level")

    @bot.tree.command(name="melee", description="Fetch and update only the Melee Top 50 leaderboard.")
    @app_commands.default_permissions(manage_guild=True)
    async def melee_cmd(interaction: discord.Interaction):
        await post_one_category(interaction, "Melee", "melee")

    @bot.tree.command(name="distance", description="Fetch and update only the Distance Top 50 leaderboard.")
    @app_commands.default_permissions(manage_guild=True)
    async def distance_cmd(interaction: discord.Interaction):
        await post_one_category(interaction, "Distance", "distance")

    @bot.tree.command(name="magic", description="Fetch and update only the Magic Top 50 leaderboard.")
    @app_commands.default_permissions(manage_guild=True)
    async def magic_cmd(interaction: discord.Interaction):
        await post_one_category(interaction, "Magic", "magic")

    @bot.tree.command(name="defense", description="Fetch and update only the Defence Top 50 leaderboard.")
    @app_commands.default_permissions(manage_guild=True)
    async def defense_cmd(interaction: discord.Interaction):
        await post_one_category(interaction, "Defence", "defence")

    @bot.tree.command(name="defence", description="Fetch and update only the Defence Top 50 leaderboard.")
    @app_commands.default_permissions(manage_guild=True)
    async def defence_cmd(interaction: discord.Interaction):
        await post_one_category(interaction, "Defence", "defence")

    @bot.tree.command(name="player", description="Find a player in the latest fetched leaderboards.")
    @app_commands.describe(name="Player name to search for")
    async def player_cmd(interaction: discord.Interaction, name: str):
        query = name.strip().lower()
        if not query:
            await interaction.response.send_message("Give a player name.", ephemeral=True)
            return
        results = bot.last_results or {}
        hits = []
        for cat_name, _ in CATEGORIES:
            entries = results.get(cat_name, [])
            for i, e in enumerate(entries, start=1):
                if isinstance(e, list) and len(e) >= 3 and str(e[0]).lower() == query:
                    hits.append(f"{cat_name}: #{i} — {sanitize_text(e[0])} ({sanitize_text(e[1], 16)}) Lv {sanitize_text(level_value(e[2]))}")
                    break
        if hits:
            await interaction.response.send_message("**Player lookup**\n" + "\n".join(hits), ephemeral=True)
        else:
            await interaction.response.send_message("No results for that player in the latest fetched data. Run `/all` or a category command first.", ephemeral=True)

    @bot.tree.command(name="panel", description="Post control buttons (Refresh / Status).")
    @app_commands.default_permissions(manage_guild=True)
    async def panel_cmd(interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message("Use this in a server.", ephemeral=True)
            return
        if not is_manager(interaction):
            await interaction.response.send_message("You need Manage Server permission.", ephemeral=True)
            return
        gcfg = get_guild_cfg(bot.state, interaction.guild_id)
        if not gcfg.get("channel_id") and not gcfg.get("channels"):
            gcfg["channel_id"] = str(interaction.channel_id)
            save_state(bot.state)
        await interaction.response.send_message("**Mythos Leaderboard Controls**\nManual refresh only (no auto-fetch)", view=ControlView(bot))

    @bot.tree.command(name="invite", description="Post an Add to Server button that opens the Discord invite page.")
    @app_commands.default_permissions(manage_guild=True)
    async def invite_cmd(interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message("Use this in a server.", ephemeral=True)
            return
        if not is_manager(interaction):
            await interaction.response.send_message("You need Manage Server permission.", ephemeral=True)
            return
        view = discord.ui.View(timeout=None)
        view.add_item(discord.ui.Button(label="Add Mythos to a Server", style=discord.ButtonStyle.link, url=f"https://discord.com/oauth2/authorize?client_id={bot.user.id}&scope=bot%20applications.commands&permissions=2147568640"))
        await interaction.response.send_message("**Add Mythos to your server**\nClick the button below, pick a server where you have Manage Server permission, and authorize.", view=view)

def valid_webhook_url(url):
    try:
        u = urllib.parse.urlparse(str(url))
    except Exception:
        return False
    return u.scheme == "https" and u.hostname == "discord.com" and (u.path.startswith("/api/webhooks/") or u.path.startswith("/api/v10/webhooks/"))

def webhook_post(webhook_url, content):
    data = json.dumps({"content": content, "allowed_mentions": {"parse": []}}).encode("utf-8")
    req = urllib.request.Request(webhook_url, data=data, headers={"Content-Type": "application/json", "User-Agent": "MythosBot/1.0"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
        return json.loads(b.decode()) if b else None

def webhook_edit(webhook_url, message_id, content):
    data = json.dumps({"content": content, "allowed_mentions": {"parse": []}}).encode("utf-8")
    req = urllib.request.Request(f"{webhook_url}/messages/{urllib.parse.quote(str(message_id), safe='')}", data=data, headers={"Content-Type": "application/json", "User-Agent": "MythosBot/1.0"}, method="PATCH")
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
        return json.loads(b.decode()) if b else None

def run_webhook_once():
    cfg = load_config()
    webhook_url = cfg.get("webhook_url") or os.environ.get("DISCORD_WEBHOOK_URL")
    if not webhook_url:
        raise SystemExit("Missing webhook_url in bot_config.json (or DISCORD_WEBHOOK_URL env).")
    if not valid_webhook_url(webhook_url):
        raise SystemExit("Invalid webhook URL. Expected an https://discord.com/api/webhooks/... URL.")
    state = load_state()
    gcfg = state.setdefault("webhook", {"message_ids": {}, "last": {}})
    msg_ids = gcfg.setdefault("message_ids", {})
    last = gcfg.setdefault("last", {})
    results, captured_at, errors = fetch_all_sequential()
    if not results:
        log("No results: " + str(errors))
        return 1
    for cat_name, _ in CATEGORIES:
        entries = results.get(cat_name)
        if not isinstance(entries, list):
            continue
        old_entries = last.get(cat_name, {}).get("entries")
        messages = build_messages_for_category(cat_name, entries, captured_at, old_entries if isinstance(old_entries, list) else None)
        existing = msg_ids.get(cat_name, [])
        new_ids = []
        for idx, content in enumerate(messages):
            mid = existing[idx] if idx < len(existing) else None
            msg_obj = None
            if mid and str(mid).isdigit():
                try:
                    msg_obj = webhook_edit(webhook_url, mid, content)
                except Exception:
                    msg_obj = None
            if msg_obj is None:
                msg_obj = webhook_post(webhook_url, content)
            if msg_obj and msg_obj.get("id"):
                new_ids.append(str(msg_obj["id"]))
            time.sleep(0.2)
        msg_ids[cat_name] = new_ids
        last[cat_name] = {"entries": normalize_entries(entries)}
        save_state(state)
        log(f"posted {cat_name}")
    state["last_run_at"] = captured_at
    save_state(state)
    log("Webhook update complete")
    return 0

def main():
    if "--webhook-once" in sys.argv:
        raise SystemExit(run_webhook_once())
    if commands is None:
        raise SystemExit("discord.py is not installed. Install it for bot mode, or use --webhook-once for no-host mode.")
    config = load_config()
    token = config.get("token") or os.environ.get("DISCORD_BOT_TOKEN")
    if not token or token == "PASTE_YOUR_BOT_TOKEN_HERE":
        raise SystemExit("Set your bot token in bot_config.json (or DISCORD_BOT_TOKEN env var).")
    log("Starting Mythos Discord Bot (manual slash commands)...")
    bot.run(token)

if __name__ == "__main__":
    main()
