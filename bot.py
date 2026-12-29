"""TDM VENOMS | OFFICIAL - setup and management bot (discord.py 2.4+)."""
import io, json, os, time, uuid
from collections import defaultdict, deque
from datetime import timedelta
from pathlib import Path

import discord
from discord import app_commands
from dotenv import load_dotenv

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")
TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID") or 0)
SERVER_NAME = "TDM VENOMS | OFFICIAL"

BLACK, RED, GOLD = 0x111111, 0x8A0303, 0xD4AF37

# Highest rank first: (name, color, permissions)
STAFF_MOD = dict(manage_messages=True, moderate_members=True, mute_members=True, move_members=True)
STAFF_ADMIN = dict(STAFF_MOD, kick_members=True, ban_members=True, manage_nicknames=True, manage_events=True)
STAFF_HEAD = dict(STAFF_ADMIN, manage_channels=True, manage_roles=True, view_audit_log=True,
                  mention_everyone=True, deafen_members=True, create_instant_invite=True)
ROLES = [
    ("👑 Owner", GOLD, dict(administrator=True)),
    ("Co-Owner", 0xB8860B, dict(STAFF_HEAD, manage_guild=True)),
    ("Head Admin", 0xC40000, STAFF_HEAD),
    ("Admin", RED, STAFF_ADMIN),
    ("Moderator", 0xB22222, STAFF_MOD),
    ("Team Captain", 0xE5C76B, {}),
    ("Main Player", 0xDC143C, {}),
    ("Substitute", 0x9E4A4A, {}),
    ("Member", 0x808080, {}),
]
ORDER = [r[0] for r in ROLES]
PING_ROLES = ["Tournament Alerts", "Scrim Alerts", "Clips Alerts"]

# (channel, who can see, who can post). "all" = unverified too, None = nobody (bot only)
TEXT = {
    "01 | INFORMATION": [
        ("welcome", "all", None), ("rules", "all", None), ("verify", "all", None),
        ("get-roles", "Member", None), ("announcements", "Member", "Admin"),
        ("clan-information", "Member", "Admin"), ("staff-announcements", "Moderator", "Admin")],
    "02 | COMMUNITY": [(n, "Member", "Member") for n in
        ("general-chat", "media", "clips-and-highlights", "gaming-chat")],
    "03 | COMPETITIVE ZONE": [
        ("tournament-announcements", "Member", "Admin"), ("tournament-registration", "Member", None),
        ("match-schedule", "Member", "Team Captain"), ("match-results", "Member", "Team Captain"),
        ("screenshots-and-proof", "Member", "Member"), ("team-rosters", "Member", "Admin")],
    "04 | TEAM OPERATIONS": [
        ("team-chat", "Substitute", "Substitute"), ("scrims", "Substitute", "Substitute"),
        ("strategies", "Substitute", "Substitute"), ("training-schedule", "Substitute", "Team Captain"),
        ("player-performance", "Substitute", "Team Captain")],
    "06 | MANAGEMENT (PRIVATE)": [
        ("owner-room", "Co-Owner", "Co-Owner"), ("staff-chat", "Moderator", "Moderator"),
        ("player-management", "Admin", "Admin"), ("reports", "Moderator", "Moderator"),
        ("tournament-management", "Admin", "Admin")],
}
VOICE = [("Main Lobby", "Member", 0), ("Squad 1", "Member", 4), ("Squad 2", "Member", 4),
         ("Squad 3", "Member", 4), ("Scrims Room", "Substitute", 0),
         ("Tournament Room", "Substitute", 0), ("AFK", "Member", 0)]

RULES = """**1.** Respect every member. No insults, racism or harassment.
**2.** No cheats, hacks, emulator abuse or account selling.
**3.** No spam, ads or invite links.
**4.** Clan strategies and chats stay inside the server.
**5.** Be on time for scrims and tournaments, or tell your captain early.
**6.** Post real, unedited screenshots as match proof.
**7.** Follow management decisions. Disputes go through `/report`."""

# ---------- storage ----------
DATA_FILE = BASE / "data.json"
data = json.loads(DATA_FILE.read_text("utf-8")) if DATA_FILE.exists() else {}
data.setdefault("tournaments", {})
data.setdefault("warnings", {})
data.setdefault("pending", [])

def save():
    tmp = DATA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    tmp.replace(DATA_FILE)

# ---------- helpers ----------
def embed(title, text="", color=RED):
    e = discord.Embed(title=title, description=text, color=color)
    e.set_footer(text="TDM VENOMS 🐍👑")
    return e

def role(guild, name):
    return discord.utils.get(guild.roles, name=name)

def channel(guild, name):
    return discord.utils.get(guild.text_channels, name=name)

def level(member):
    """0 = Owner ... 8 = Member, 99 = not approved."""
    if member.id == member.guild.owner_id:
        return -1
    names = {r.name for r in member.roles}
    return next((i for i, n in enumerate(ORDER) if n in names), 99)

def has(member, minimum):
    return level(member) <= ORDER.index(minimum)

async def require(i, minimum):
    if has(i.user, minimum):
        return True
    await i.response.send_message(f"⛔ You need **{minimum}** or higher.", ephemeral=True)
    return False

async def log(guild, text):
    ch = channel(guild, "staff-chat")
    if ch:
        await ch.send(embed=embed("🛡️ Moderation log", text, BLACK),
                      allowed_mentions=discord.AllowedMentions.none())

# ---------- verification ----------
class ApplyModal(discord.ui.Modal, title="Join TDM VENOMS"):
    ign = discord.ui.TextInput(label="PUBG Mobile name (IGN)", max_length=30)
    pid = discord.ui.TextInput(label="Character ID", max_length=20)
    info = discord.ui.TextInput(label="Rank, TDM experience, who invited you",
                                style=discord.TextStyle.paragraph, max_length=400)

    async def on_submit(self, i):
        if i.user.id in data["pending"]:
            return await i.response.send_message("You already have a pending request.", ephemeral=True)
        ch = channel(i.guild, "player-management")
        e = embed("📥 New join request", f"{i.user.mention} (`{i.user.id}`)", GOLD)
        e.add_field(name="IGN", value=self.ign.value)
        e.add_field(name="Character ID", value=self.pid.value)
        e.add_field(name="Details", value=self.info.value, inline=False)
        view = discord.ui.View(timeout=None)
        view.add_item(Decision("ok", i.user.id))
        view.add_item(Decision("no", i.user.id))
        await ch.send(embed=e, view=view)
        data["pending"].append(i.user.id); save()
        await i.response.send_message("✅ Sent to management. Please wait for approval.", ephemeral=True)

class Decision(discord.ui.DynamicItem[discord.ui.Button], template=r"v:(?P<act>ok|no):(?P<uid>\d+)"):
    def __init__(self, act, uid):
        self.act, self.uid = act, int(uid)
        super().__init__(discord.ui.Button(
            label="Approve" if act == "ok" else "Reject", custom_id=f"v:{act}:{uid}",
            style=discord.ButtonStyle.success if act == "ok" else discord.ButtonStyle.danger))

    @classmethod
    async def from_custom_id(cls, i, item, match):
        return cls(match["act"], match["uid"])

    async def callback(self, i):
        if not await require(i, "Admin"):
            return
        await i.response.defer()
        member = i.guild.get_member(self.uid)
        if member and self.act == "ok":
            await member.add_roles(role(i.guild, "Member"), reason=f"Approved by {i.user}")
            gc = channel(i.guild, "general-chat")
            if gc:
                await gc.send(f"🐍 Welcome to the Venoms, {member.mention}!")
        if member:
            msg = "approved ✅" if self.act == "ok" else "rejected ❌"
            try:
                await member.send(f"Your TDM VENOMS request was {msg}.")
            except discord.HTTPException:
                pass
        if self.uid in data["pending"]:
            data["pending"].remove(self.uid); save()
        result = "Left the server" if not member else ("Approved" if self.act == "ok" else "Rejected")
        e = i.message.embeds[0]
        e.add_field(name="Decision", value=f"{result} by {i.user.mention}", inline=False)
        await i.message.edit(embed=e, view=None)

class ApplyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Apply to join", emoji="🐍", style=discord.ButtonStyle.danger, custom_id="apply")
    async def apply(self, i, _):
        if level(i.user) != 99:
            return await i.response.send_message("You are already verified.", ephemeral=True)
        await i.response.send_modal(ApplyModal())

# ---------- button roles ----------
class RoleButton(discord.ui.Button):
    def __init__(self, name):
        super().__init__(label=name, custom_id=f"ping:{name}", style=discord.ButtonStyle.secondary)
        self.role_name = name

    async def callback(self, i):
        if level(i.user) == 99:
            return await i.response.send_message("Members only.", ephemeral=True)
        r = role(i.guild, self.role_name)
        if r in i.user.roles:
            await i.user.remove_roles(r); text = f"Removed **{r.name}**"
        else:
            await i.user.add_roles(r); text = f"Added **{r.name}**"
        await i.response.send_message(text, ephemeral=True)

def role_view():
    view = discord.ui.View(timeout=None)
    for name in PING_ROLES:
        view.add_item(RoleButton(name))
    return view

# ---------- tournament registration ----------
class Signup(discord.ui.DynamicItem[discord.ui.Button], template=r"t:(?P<act>join|leave|list):(?P<tid>\w+)"):
    def __init__(self, act, tid):
        self.act, self.tid = act, tid
        label, style = {"join": ("Register", discord.ButtonStyle.success),
                        "leave": ("Withdraw", discord.ButtonStyle.danger),
                        "list": ("View list", discord.ButtonStyle.secondary)}[act]
        super().__init__(discord.ui.Button(label=label, style=style, custom_id=f"t:{act}:{tid}"))

    @classmethod
    async def from_custom_id(cls, i, item, match):
        return cls(match["act"], match["tid"])

    async def callback(self, i):
        t = data["tournaments"].get(self.tid)
        if not t or level(i.user) == 99:
            return await i.response.send_message("Not available.", ephemeral=True)
        players, uid = t["players"], i.user.id
        if self.act == "list":
            text = "\n".join(f"{n}. <@{p}>" for n, p in enumerate(players, 1)) or "Nobody yet."
        elif not t["open"]:
            text = "Registration is closed."
        elif self.act == "join":
            if uid in players:
                text = "You are already registered."
            elif len(players) >= t["slots"]:
                text = "All slots are full."
            else:
                players.append(uid); save(); text = f"✅ Registered ({len(players)}/{t['slots']})"
        elif uid in players:
            players.remove(uid); save(); text = "Withdrawn."
        else:
            text = "You are not registered."
        await i.response.send_message(text[:2000], ephemeral=True)

# ---------- bot ----------
class Venoms(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.recent = defaultdict(lambda: deque(maxlen=6))

    async def setup_hook(self):
        self.add_view(ApplyView())
        self.add_view(role_view())
        self.add_dynamic_items(Decision, Signup)
        guild = discord.Object(id=GUILD_ID)
        self.tree.copy_global_to(guild=guild)
        await self.tree.sync(guild=guild)

    async def on_ready(self):
        print(f"Online as {self.user}. Type /setup in your server.")

    async def on_member_join(self, member):
        ch = channel(member.guild, "welcome")
        verify = channel(member.guild, "verify")
        if ch and verify and member.guild.id == GUILD_ID:
            await ch.send(member.mention, embed=embed(
                "🐍 Welcome to TDM VENOMS 👑",
                f"This is a private clan. Read the rules, then apply in {verify.mention}."))

    async def on_member_remove(self, member):
        if member.id in data["pending"]:
            data["pending"].remove(member.id); save()

    async def on_message(self, m):
        if m.author.bot or not m.guild or m.guild.id != GUILD_ID or has(m.author, "Moderator"):
            return
        now = time.time()
        history = self.recent[m.author.id]
        history.append((now, m.content))
        reason = None
        low = m.content.lower()
        if "discord.gg/" in low or "discord.com/invite/" in low:
            reason = "invite link"
        elif len(m.mentions) + len(m.role_mentions) > 5:
            reason = "mass mention"
        elif len(history) == 6 and now - history[0][0] < 8:
            reason = "message flooding"
        elif m.content and sum(c == m.content and now - t < 30 for t, c in history) >= 4:
            reason = "repeated messages"
        if not reason:
            return
        history.clear()
        try:
            await m.delete()
            await m.author.timeout(timedelta(minutes=5), reason=reason)
        except discord.HTTPException:
            pass
        await log(m.guild, f"Anti-spam: {m.author.mention} for {reason} in {m.channel.mention}")

bot = Venoms()

# ---------- /setup ----------
def overwrites(guild, see, post, voice=False):
    hidden = discord.PermissionOverwrite(view_channel=False)
    if see == "all":
        hidden = discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False,
                                             create_public_threads=False, create_private_threads=False)
    result = {guild.default_role: hidden,
              guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, connect=True)}
    for name in ORDER:
        r = role(guild, name)
        if see != "all" and ORDER.index(name) > ORDER.index(see):
            continue
        o = discord.PermissionOverwrite(view_channel=True)
        if voice:
            o.update(connect=True, speak=True)
        else:
            can = post is not None and ORDER.index(name) <= ORDER.index(post)
            o.update(send_messages=can, send_messages_in_threads=can,
                     create_public_threads=can, create_private_threads=False)
        result[r] = o
    return result

async def post_once(ch, **kwargs):
    async for m in ch.history(limit=20):
        if m.author == ch.guild.me:
            return
    await ch.send(**kwargs)

@bot.tree.command(description="Build the whole TDM VENOMS server (server owner only)")
async def setup(i: discord.Interaction):
    g = i.guild
    if i.user.id != g.owner_id:
        return await i.response.send_message("Only the server owner can run this.", ephemeral=True)
    await i.response.defer(ephemeral=True, thinking=True)
    try:
        for name, color, perms in ROLES:
            if not role(g, name):
                await g.create_role(name=name, colour=discord.Colour(color), hoist=True,
                                    permissions=discord.Permissions(**perms))
        for name in PING_ROLES:
            if not role(g, name):
                await g.create_role(name=name, mentionable=False)

        # Everyone: no invites, no @everyone pings
        await g.default_role.edit(permissions=discord.Permissions(
            view_channel=True, send_messages=True, read_message_history=True, connect=True,
            speak=True, stream=True, use_voice_activation=True, attach_files=True,
            embed_links=True, add_reactions=True, use_application_commands=True,
            change_nickname=True, send_messages_in_threads=True))
        await i.user.add_roles(role(g, "👑 Owner"), role(g, "Member"))

        order = ["01 | INFORMATION", "02 | COMMUNITY", "03 | COMPETITIVE ZONE",
                 "04 | TEAM OPERATIONS", "05 | VOICE CHANNELS", "06 | MANAGEMENT (PRIVATE)"]
        for cat_name in order:
            cat = discord.utils.get(g.categories, name=cat_name) or await g.create_category(
                cat_name, overwrites={g.default_role: discord.PermissionOverwrite(view_channel=False),
                                      g.me: discord.PermissionOverwrite(view_channel=True)})
            for name, see, post in TEXT.get(cat_name, []):
                ow = overwrites(g, see, post)
                ch = discord.utils.get(cat.text_channels, name=name)
                if ch:
                    await ch.edit(overwrites=ow)
                else:
                    await g.create_text_channel(name, category=cat, overwrites=ow)
            if cat_name == "05 | VOICE CHANNELS":
                for name, see, limit in VOICE:
                    ow = overwrites(g, see, None, voice=True)
                    vc = discord.utils.get(cat.voice_channels, name=name)
                    if vc:
                        await vc.edit(overwrites=ow, user_limit=limit)
                    else:
                        await g.create_voice_channel(name, category=cat, overwrites=ow, user_limit=limit)

        logo = BASE / "logo.png"
        extra = {}
        if logo.exists() and logo.stat().st_size < 10_000_000:
            extra["icon"] = logo.read_bytes()
        await g.edit(name=SERVER_NAME, verification_level=discord.VerificationLevel.high,
                     default_notifications=discord.NotificationLevel.only_mentions,
                     explicit_content_filter=discord.ContentFilter.all_members,
                     afk_channel=discord.utils.get(g.voice_channels, name="AFK"),
                     afk_timeout=900, **extra)

        welcome = embed("🐍👑 TDM VENOMS | OFFICIAL", "Private PUBG Mobile esports clan. Strike as one.", GOLD)
        files = {}
        if logo.exists():
            welcome.set_image(url="attachment://logo.png")
            files["file"] = discord.File(io.BytesIO(logo.read_bytes()), "logo.png")
        await post_once(channel(g, "welcome"), embed=welcome, **files)
        await post_once(channel(g, "rules"), embed=embed("📜 Clan rules", RULES))
        await post_once(channel(g, "verify"), view=ApplyView(), embed=embed(
            "✅ Member verification", "Press the button. Management will review your request."))
        await post_once(channel(g, "get-roles"), view=role_view(), embed=embed(
            "🔔 Choose your alerts", "Press a button to add or remove a role."))
        await post_once(channel(g, "clan-information"), embed=embed(
            "🏆 Clan information", "**Game:** PUBG Mobile\n**Clan:** TDM VENOMS\n**Access:** approved members only"))
    except discord.Forbidden:
        return await i.followup.send("❌ Missing permission. Give the bot Administrator and drag its "
                                     "role to the top, then run /setup again.", ephemeral=True)
    except discord.HTTPException as err:
        return await i.followup.send(f"❌ Discord error: {err}\nYou can safely run /setup again.", ephemeral=True)
    await i.followup.send("✅ Setup finished. Check the channels and roles.", ephemeral=True)

# ---------- management commands ----------
@bot.tree.command(description="Give a clan rank to a player")
@app_commands.choices(rank=[app_commands.Choice(name=n, value=n) for n in ORDER[1:]])
async def setrank(i: discord.Interaction, player: discord.Member, rank: app_commands.Choice[str]):
    if not await require(i, "Admin"):
        return
    mine = level(i.user)
    if ORDER.index(rank.value) <= mine or level(player) <= mine:
        return await i.response.send_message("You can only manage ranks below yours.", ephemeral=True)
    await i.response.defer(ephemeral=True)
    old = [r for r in player.roles if r.name in ORDER[:-1]]
    if old:
        await player.remove_roles(*old)
    await player.add_roles(*{role(i.guild, "Member"), role(i.guild, rank.value)})
    await log(i.guild, f"{i.user.mention} set {player.mention} to **{rank.value}**")
    await i.followup.send("Done.", ephemeral=True)

async def moderate(i, player, minimum):
    if not await require(i, minimum):
        return False
    if player.bot or level(player) <= level(i.user):
        await i.response.send_message("You can't act on that user.", ephemeral=True)
        return False
    await i.response.defer(ephemeral=True)
    return True

@bot.tree.command(description="Warn a player")
async def warn(i: discord.Interaction, player: discord.Member, reason: str):
    if not await moderate(i, player, "Moderator"):
        return
    items = data["warnings"].setdefault(str(player.id), [])
    items.append(reason); save()
    await log(i.guild, f"{i.user.mention} warned {player.mention}: {reason} (total {len(items)})")
    await i.followup.send(f"Warned. Total: {len(items)}", ephemeral=True)

@bot.tree.command(description="Timeout a player")
async def timeout(i: discord.Interaction, player: discord.Member,
                  minutes: app_commands.Range[int, 1, 10080], reason: str):
    if not await moderate(i, player, "Moderator"):
        return
    await player.timeout(timedelta(minutes=minutes), reason=reason)
    await log(i.guild, f"{i.user.mention} timed out {player.mention} for {minutes}m: {reason}")
    await i.followup.send("Done.", ephemeral=True)

@bot.tree.command(description="Kick a player")
async def kick(i: discord.Interaction, player: discord.Member, reason: str):
    if not await moderate(i, player, "Admin"):
        return
    await player.kick(reason=reason)
    await log(i.guild, f"{i.user.mention} kicked {player}: {reason}")
    await i.followup.send("Kicked.", ephemeral=True)

@bot.tree.command(description="Ban a player")
async def ban(i: discord.Interaction, player: discord.Member, reason: str):
    if not await moderate(i, player, "Admin"):
        return
    await player.ban(reason=reason)
    await log(i.guild, f"{i.user.mention} banned {player}: {reason}")
    await i.followup.send("Banned.", ephemeral=True)

@bot.tree.command(description="Delete recent messages here")
async def clear(i: discord.Interaction, amount: app_commands.Range[int, 1, 100]):
    if not await require(i, "Moderator"):
        return
    await i.response.defer(ephemeral=True)
    deleted = await i.channel.purge(limit=amount)
    await i.followup.send(f"Deleted {len(deleted)}.", ephemeral=True)

@bot.tree.command(description="Privately report a problem to staff")
async def report(i: discord.Interaction, details: str):
    if not await require(i, "Member"):
        return
    await channel(i.guild, "reports").send(embed=embed("🚨 Report", f"From {i.user.mention}\n\n{details}"))
    await i.response.send_message("Sent to staff.", ephemeral=True)

@bot.tree.command(description="Announce a tournament and open registration")
async def tournament(i: discord.Interaction, name: str,
                     when: str, mode: str,
                     slots: app_commands.Range[int, 1, 100], details: str):
    if not await require(i, "Admin"):
        return
    await i.response.defer(ephemeral=True)
    tid = uuid.uuid4().hex[:6]
    data["tournaments"][tid] = {"name": name, "slots": slots, "players": [], "open": True}; save()
    text = f"**When:** {when}\n**Mode:** {mode}\n**Slots:** {slots}\n\n{details}\n\nID: `{tid}`"
    reg = channel(i.guild, "tournament-registration")
    view = discord.ui.View(timeout=None)
    for act in ("join", "leave", "list"):
        view.add_item(Signup(act, tid))
    await reg.send(embed=embed(f"📝 {name}", text, GOLD), view=view)
    ping = role(i.guild, "Tournament Alerts")
    await channel(i.guild, "tournament-announcements").send(
        f"{ping.mention} register in {reg.mention}", embed=embed(f"🏆 {name}", text),
        allowed_mentions=discord.AllowedMentions(roles=[ping]))
    await i.followup.send(f"Published. ID: {tid}", ephemeral=True)

@bot.tree.command(description="Close registration and save the player list")
async def close_tournament(i: discord.Interaction, tournament_id: str):
    if not await require(i, "Admin"):
        return
    t = data["tournaments"].get(tournament_id)
    if not t:
        return await i.response.send_message("Unknown ID.", ephemeral=True)
    t["open"] = False; save()
    text = "\n".join(f"{n}. <@{p}>" for n, p in enumerate(t["players"], 1)) or "Nobody registered."
    await channel(i.guild, "tournament-management").send(embed=embed(f"🔒 {t['name']}", text[:4000]))
    await i.response.send_message("Registration closed.", ephemeral=True)

if __name__ == "__main__":
    if not TOKEN or not GUILD_ID:
        raise SystemExit("Fill in DISCORD_TOKEN and GUILD_ID in the .env file first.")
    bot.run(TOKEN)
