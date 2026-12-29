# TDM VENOMS | OFFICIAL

## Blueprint

| Category | Channels | Who sees it |
|---|---|---|
| 01 INFORMATION | welcome, rules, verify | Everyone who joins (read only) |
| | get-roles, announcements, clan-information | Members (staff post) |
| | staff-announcements | Moderator+ (Admin+ post) |
| 02 COMMUNITY | general-chat, media, clips-and-highlights, gaming-chat | Members |
| 03 COMPETITIVE | tournament-announcements, tournament-registration, team-rosters | Members (Admin+ or bot post) |
| | match-schedule, match-results | Members (Captain+ post) |
| | screenshots-and-proof | Members |
| 04 TEAM OPS | team-chat, scrims, strategies | Substitute+ |
| | training-schedule, player-performance | Substitute+ (Captain+ post) |
| 05 VOICE | Main Lobby, Squad 1-3 (4 players), AFK | Members |
| | Scrims Room, Tournament Room | Substitute+ |
| 06 MANAGEMENT | owner-room | Co-Owner+ |
| | staff-chat, reports | Moderator+ |
| | player-management, tournament-management | Admin+ |

`verify` is one extra channel so new people have a place to apply.
"+" means that role and every role above it.

| Role | Main powers |
|---|---|
| 👑 Owner | Everything |
| Co-Owner | Server settings plus all Head Admin powers |
| Head Admin | Channels, roles, audit log, invites |
| Admin | Approve members, ranks, kick, ban, tournaments |
| Moderator | Delete messages, timeout, warn, voice mute/move |
| Team Captain | Post schedules, results, training, performance |
| Main Player / Substitute | Team area |
| Member | Community and competitive zone |

## Setup

1. **Create the server:** Discord → **+** → Create My Own → For me and my friends. Don't enable Community or Discovery.
2. **Create the bot:** open https://discord.com/developers/applications → New Application → **Bot**.
   - Turn on **Server Members Intent** and **Message Content Intent**.
   - Reset Token and copy it. Never share it or post it in chat.
3. **Invite it:** OAuth2 → URL Generator → scopes `bot` and `applications.commands` → permission **Administrator** → open the generated link.
4. **Copy the server ID:** User Settings → Advanced → Developer Mode on. Then right-click (or long-press) the server → Copy Server ID.
5. **Prepare the files:** unzip the folder. Rename `.env.example` to `.env` and paste in the token and server ID. Keep `logo.png` there.
6. **Run it.** Windows/Mac/Linux (Python 3.10+; on Windows tick "Add Python to PATH"):
   ```
   pip install -r requirements.txt
   python bot.py
   ```
   Android (Termux): `pkg install python`, `cd` into the folder, then the same two commands.
7. In your server type **/setup** (server owner only).
8. **Server Settings → Roles:** keep the bot's role at the top.
9. Delete Discord's default channels if you don't want them.

## Daily use

- New player presses **Apply to join** → Admin+ approves in `player-management`.
- `/setrank` gives Captain, Main Player, Substitute or staff ranks.
- `/tournament` announces and opens registration; `/close_tournament` closes it.
- `/warn`, `/timeout`, `/kick`, `/ban`, `/clear`, `/report`.

## Good to know

- Welcome messages, anti-spam and buttons work only while `bot.py` is running. For 24/7, use an always-on PC or a VPS.
- `data.json` holds registrations and warnings. Back it up.
- Invite people with a limited link: Invite → Edit invite link → 1 day, 1 use.
- To protect staff accounts, enable 2FA.
