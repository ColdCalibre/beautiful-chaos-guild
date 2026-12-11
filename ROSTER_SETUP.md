# Beautiful Chaos - Dynamic Roster + Raid Progress

This script pulls your **live guild roster** and attempts **raid progress** from Blizzard's official WoW Forever API.

## 1. Get free API credentials (one-time)

1. Go to https://develop.battle.net/
2. Log in with your Battle.net account.
3. Click **API Access** → **Create New Client**.
4. Give it any name (e.g. "Beautiful Chaos Updater").
5. Leave redirect blank / check "I do not have a service URL".
6. Save and copy your **Client ID** and **Client Secret**.

## 2. Install & run

```bash
pip install requests
export BNET_CLIENT_ID="paste_your_id_here"
export BNET_CLIENT_SECRET="paste_your_secret_here"
export BNET_REGION="us"              # change to "eu" if needed
export GUILD_SLUG="beautiful-chaos"  # confirm slug (lowercase, spaces → hyphens)
python update_guild.py
```

It creates:
- `roster.json` – full member list
- `progress.json` – any raid kills found via the API
- Prints ready-to-paste HTML tables for both sections

## 3. Make it automatic with GitHub Actions (recommended)

The workflow now runs **every 30 minutes**.

1. Create a new GitHub repository (or use an existing one).
2. Upload your site files (`index.html`, `logo.jpg`, `banner-forever.jpg`, `update_guild.py`, etc.).
3. Add the workflow file: `.github/workflows/update-roster.yml` (included in the package).
4. In your repo go to **Settings → Secrets and variables → Actions** and add:
   - `BNET_CLIENT_ID`
   - `BNET_CLIENT_SECRET`
5. (Optional) Edit the workflow to change region (`us`/`eu`) or guild slug.
6. Enable GitHub Pages (Settings → Pages → Deploy from `main` branch / root).

The workflow runs every 30 minutes (or manually from the Actions tab). It updates `roster.json`, `progress.json`, **and rewrites the roster + progress sections inside `index.html`**, then commits them. The data is baked into the page and also loaded via JavaScript, so it appears live with no manual pasting.

**Note:** The site must be served from a real host (GitHub Pages, Netlify, etc.). Opening the HTML file directly from your computer may have issues with the JavaScript fetch.

## Raid Progress Notes

- Blizzard's `profile-forever` API still returns limited (often empty) encounter data for raids, even after the Dec 9, 2026 launch.
- The script checks up to 15 level-60 members and aggregates any kills it finds.
- For full, accurate progress and rankings:
  - Upload combat logs to [Warcraft Logs](https://www.warcraftlogs.com/)
  - Claim / link your guild on [WoW Forever Progress](https://wowforeverprogress.com/)
  - Those sites are the current best source for Barrow Deeps, Hyjal Summit, and Onyxia's Lair progress.

## Other Notes

- Roster includes all members (even under level 10).
- Characters only appear in detailed armory after level 10 + logout.
- Guild slug is the name in lowercase with spaces replaced by hyphens.

Once you have the credentials, you can run this anytime to keep the roster (and any available progress) current.
