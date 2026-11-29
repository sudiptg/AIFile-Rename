# Auto-Rename Bot v3.2

Telegram auto-rename / leech bot (Pyrogram, aria2, ffmpeg) with colourful buttons, live progress cards, a public / private
mode, turbo leech and ready-to-use deployment files for a **VPS** (Docker or systemd) and **Render**.

## What's new in v3.2

| Feature | What it does |
|---|---|
| **Pro welcome** | `/start` shows a picture, the current mode, your role and colourful buttons: Settings, Help, About, Support, Updates, Donate, Admin |
| **Live progress card** | One clean card per file: bar, *Processed*, *Status*, *ETA*, *Speed*, *Elapsed*, a tappable `/cancel_` link, a **Bot Stats** block (CPU, RAM, disk, uptime, DL / UL speed) and a **REFRESH** button |
| **Everything at once** | `/admin` → **ALL at once** runs every file together. A new file only starts when its temp space fits on the disk, so the server can never fill up |
| **Turbo leech** | 16 connections per file, a big write cache, automatic retry with fewer connections and **resume**. Paste **many links at once** |
| **Public / Private mode** | The owner switches with `/mode`. In public mode every stranger is limited so your server stays safe; `/ban` blocks abusers |
| **Audio kept as it is** | Audio is stream-copied (identical quality). Only a codec that MP4 cannot hold (for example TrueHD) is converted, to high-bitrate AAC |
| **Upload order** | *Fast* (each file as soon as it is ready) or *Ordered* (strict episode order) in `/settings` |
| Earlier features | Smarter name reader, manual rename, old-metadata wipe, 320 px thumbnail + HD cover, admins, groups, unlimited batches |
| **Old data is never removed** | New settings are only *added* with safe defaults |

## The progress card

```
Naruto S02E01 720p.mkv
┃[■■■■■■■□□□□□□□] 54.20%
┃Processed: 32.7 MB of 60.3 MB
┃Status: Download | ETA: 5s
┃Speed: 11.9 MB/s | Elapsed: 3s
└ /cancel_3fa9c1d2e4b6

⬡ Bot Stats (Tasks: 4)
┃CPU: 31.2% | F: 249.8GB [64.7%]
┃RAM: 56.4% | UPTIME: 1d, 13h, 59m, 43s
└DL: 43.5 MB/s | UL: 38.9 MB/s
        [ 🔄 Refresh ]  [ ❌ Cancel ]
```

Many files together show **one** batch panel (`3/20 done`, the running files with their own bars, a combined cancel link).
Tap any `/cancel_...` link to stop that file (or the batch). Only the owner of a file and the admins can.

## Rename formats it understands

Quality: `1080p`, `1080 p`, `q144`, `Q 720`, `1920x1080`, `[1080]`, `(720p)`, `4k`, `FHD`, `UHD`, `HD`, `SD` and
(when nothing else explains it) a lone `144 / 240 / 360 / 480 / 720 / 1080 / 1440 / 2160`.
Season: `S01`, `S1`, `Season 1`, `season_2`, `2nd season`, `2x08`.
Episode: `E05`, `EP05`, `Ep.05`, `Episode 5`, `episode_1`, ` - 05`, `#05`, `S01E05`, `E05v2`, `2x08`.
Any order and any separator (space, `.`, `_`, `-`).

With the format `[MyChannel] {title} S{season}E{episode} {quality}`:

| Original name | Result |
|---|---|
| `Naruto q144 1080.mkv` | `[MyChannel] Naruto 144p.mkv` |
| `Naruto season 1 Episode 1.mkv` | `[MyChannel] Naruto S01E01.mkv` |
| `Naruto episode_1_season_2_.mkv` | `[MyChannel] Naruto S02E01.mkv` |
| `Bleach EP 07 480.mp4` | `[MyChannel] Bleach E07 480p.mp4` |
| `Spy x Family 2x08 360p.mkv` | `[MyChannel] Spy x Family S02E08 360p.mkv` |
| `Jujutsu Kaisen - 12 [720p].mkv` | `[MyChannel] Jujutsu Kaisen E12 720p.mkv` |
| `Attack on Titan Episode 12 q720.mkv` | `[MyChannel] Attack on Titan E12 720p.mkv` |
| `One Piece S01E05 FHD.mkv` | `[MyChannel] One Piece S01E05 1080p.mkv` |

Format variables: `{title} {season} {episode} {quality} {year} {codec} {original}`. Missing values vanish cleanly.
A plain number without any hint (for example `Naruto 15`) is deliberately **not** guessed as an episode, so titles such as
*Movie 1917* are never damaged; write `E15` or `- 15` instead.

## Commands

**Everyone allowed**

| Command | Purpose |
|---|---|
| `/start`, `/help`, `/about`, `/support` | Welcome, guide, bot info, support card |
| `/settings` | Output type, audio, subtitles, thumbnail, HD cover, rename mode, **upload order**, advanced |
| `/metadata` | Your metadata tags, master ON/OFF, wipe-old switch |
| `/autorename` | Rename format with live preview |
| `/rename New Name` | Reply to a file to rename it now (in private chat `/rename` alone asks for the name) |
| `/thumb` | Thumbnail / HD cover settings. Send a picture to set it (send it as a **File** for the sharpest result) |
| `/l links` | **Turbo leech**, see below |
| `/queue`, `/cancel` | See and cancel your files (or tap the `/cancel_...` link of a card) |
| `/ping` | Latency |

**Admins** (owner + friends the owner promoted)

| Command | Purpose |
|---|---|
| `/admin`, `/stats` | Admin panel (parallel files, mode, groups, bans) and statistics |
| `/auth id`, `/unauth id` | Allow / block a user in private mode |
| `/ban id`, `/unban id`, `/banned` | Block abusers (owner and admins can never be banned) |
| `/addgroup`, `/removegroup` | Activate / deactivate a group (send inside the group, or `/addgroup -100...` in private) |

**Owner only**

| Command | Purpose |
|---|---|
| `/mode`, `/mode public`, `/mode private` | Switch the bot mode (admins can only look) |
| `/addadmin id`, `/removeadmin id`, `/admins` | Manage admins |
| `/restart` | Restart the bot |

## Turbo leech

```
/l https://site.com/ep1.mkv
/l https://site.com/ep1.mkv | My New Name EP 01
```

Send **many links in one message** (one per line, or separated by spaces). You can also simply **paste links without `/l`** when the
message contains nothing but links. All files appear in one batch panel and run together, then are renamed and uploaded.

What makes it fast: 16 parallel connections per file, 1 MB split size (even small files are cut into 16 parts), a 64 MB write
cache, HTTP pipelining and adaptive mirror selection. If a server refuses 16 connections the bot **automatically retries with 8, 4 and 1 and resumes**
the partly downloaded file; only the very last attempt tolerates a broken certificate. Speed is of course limited by the source server and
your VPS bandwidth. Settings: `ARIA2_CONNECTIONS`, `ARIA2_DISK_CACHE`.

## Everything at once

`/admin` → choose how many files run together: `1 2 3 4 5 6 8 10 15 20 30 50` or **ALL**. Files start in order; the rest wait in the queue and
there is no limit on how many you may send. Since every file is fully downloaded before it is uploaded, a file only starts when its temp
space fits on the disk (`DISK_SAFETY_BYTES` is kept free). If you use *Ordered* upload, files are uploaded strictly in episode order even when
they finish downloading in a different order. The speed you really get depends on your VPS bandwidth and Telegram's own limits.

## Public and private mode

* **Private** (default): only the owner, admins and `/auth` users.
* **Public**: everybody can use the bot. To protect your server, one stranger may run at most `PUBLIC_USER_PARALLEL` (3) files at a time and keep
  `PUBLIC_MAX_FILES` (25) in the queue. Owner, admins and `/auth` users are never limited. A public bot still answers **only in groups you activate**.
* The owner switches with `/mode` (or the **Mode** button in `/admin`); the choice is remembered. `PUBLIC_MODE` only sets the start-up default.

## Audio quality

Audio is **stream-copied**, so it is bit-for-bit the original. Only when the output is an MP4/MOV and a track uses a codec that container cannot
hold (for example **TrueHD**), that one track is converted to AAC with an adaptive high bitrate (stereo 320k, 5.1 576k) while keeping channels
and sample rate, and the bot tells you. MKV outputs always keep every track untouched. If the original file's audio is poor, nothing can improve it.

## Thumbnail and HD cover

Telegram limits a thumbnail to 320 px / 200 kB, so the bot sends **two pictures**: a sharp 320 px thumbnail and a large **HD cover** (default 1280 px,
`COVER_SIZE`) on top of the video. If your library or the viewer's Telegram app does not support covers, the file is still sent with the thumbnail.
Covers work in *Video* upload mode.

## Old metadata wipe

With **Wipe old meta: ON** (default) the bot removes the original file's tags, per-track titles, comments, chapters, embedded cover and encoder notes and
writes your metadata. Audio / subtitle **languages**, default/forced flags and embedded **fonts** are kept. *Keep chapters* is in `/settings` → Advanced.

## Admins and groups

* Owner: everything. Admins: users, groups, bans, statistics, parallel files. Admins cannot add admins, switch the mode or restart the bot.
* In an activated group every member can send files. The group uses the **settings of the admin who activated it**.
* For the bot to see files in a group: make it a **group admin**, or open @BotFather → `/setprivacy` → *Disable*.

## Environment variables

Copy `.env.example` to `.env` and fill it in. Required: `API_ID`, `API_HASH`, `BOT_TOKEN`, `OWNER_ID`.

| Variable | Default | Description |
|---|---|---|
| `SUPPORT_LINK`, `UPDATES_LINK`, `DONATE_LINK` | empty | Link buttons on the welcome / help / about cards. Empty hides the button |
| `ABOUT_TEXT` | empty | One extra line on the About card |
| `WELCOME_PIC` | built-in | Picture of the welcome message |
| `BOT_NAME`, `DEFAULT_RENAME_FORMAT` | | Branding and default rename format |
| `PUBLIC_MODE` | `false` | Start-up mode (the owner's `/mode` choice is remembered afterwards) |
| `PUBLIC_USER_PARALLEL`, `PUBLIC_MAX_FILES` | `3`, `25` | Limits for ONE stranger in public mode |
| `MAX_CONCURRENT_TASKS` | `5` | Files at once (`0` = ALL). Changeable live in `/admin`. **Render Free: use `1`** |
| `MAX_PARALLEL` | `50` | Largest number on the `/admin` buttons |
| `DISK_SAFETY_BYTES` | `1000000000` | Free space always kept when starting a file |
| `ARIA2_CONNECTIONS`, `ARIA2_DISK_CACHE` | `16`, `64M` | Leech speed |
| `COVER_SIZE` | `1280` | HD cover size in px |
| `ADMIN_USERS`, `AUTH_USERS` | empty | Extra admins / allowed users from the first start |
| `MONGO_URI` | empty | Required on Render Free (its disk is wiped on every restart) |
| `DATA_DIR`, `DOWNLOAD_DIR` | `data`, `downloads` | Where `database.json` / temp files live |
| `KEEP_ALIVE`, `APP_URL`, `PORT` | | Render Free keep-alive and web server |

## Deploy on a VPS (recommended)

**Option A - Docker**

```bash
git clone <your-repo> autorename-bot && cd autorename-bot
cp .env.example .env && nano .env      # fill API_ID, API_HASH, BOT_TOKEN, OWNER_ID
docker compose up -d --build
docker compose logs -f
```

Data lives in `./data` (survives updates). Update later with `git pull && docker compose up -d --build`.

**Option B - systemd, no Docker (Ubuntu / Debian)**

```bash
sudo bash deploy/vps_install.sh
sudo nano /opt/autorename-bot/.env
sudo systemctl restart autorename-bot
sudo journalctl -u autorename-bot -f
```

Re-running the installer updates the code but never overwrites `.env` or `data/`. A VPS close to Telegram's data centres (Europe / Singapore)
with a fast network gives the best download and upload speed.

## Deploy on Render

1. Push the folder to GitHub.
2. Render → **New → Web Service** → pick the repo → **Runtime: Docker**.
3. Environment: `API_ID`, `API_HASH`, `BOT_TOKEN`, `OWNER_ID`, `MONGO_URI`, `KEEP_ALIVE=true`, `MAX_CONCURRENT_TASKS=1`. Health check path: `/health`.

Render Free wipes its disk on every restart, which is why `MONGO_URI` is required there, and its small RAM / disk cannot handle many files at once.

## Your data is safe

* Settings are only ever **added**. Old users keep their format, metadata, thumbnail, words and statistics; new options appear with safe defaults.
  Old `database.json` files (v1, v2, v3.0, v3.1) are migrated automatically.
* One setting follows the new default on purpose: until an admin picks a number of parallel files himself, the faster default of this version
  (`MAX_CONCURRENT_TASKS`) is used instead of the old default of 1. Pick a number in `/admin` and it is remembered.
* `DOWNLOAD_DIR` can never be the data folder, so cleaning temporary files at start-up cannot touch `database.json`.
* The previous `database.json` is kept as `database.bak` on every save.

## Important notes

* Run **only one instance per bot token**.
* This bot needs `pyrotgfork` (colourful buttons and the video cover). Never install it together with `pyrofork` or `pyrogram`;
  in an old environment run `pip uninstall -y pyrofork pyrogram` first.
* Only rename, leech and process files you own or have permission to share.
