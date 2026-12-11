#!/usr/bin/env python3
"""
Beautiful Chaos - WoW Forever Dynamic Guild Updater
Fetches live guild roster + attempts raid progress from Blizzard's official API.

Requirements:
- Free Battle.net Developer account: https://develop.battle.net/
- Create a client to get CLIENT_ID and CLIENT_SECRET
- Python 3.8+ with requests: pip install requests

Usage:
1. Set environment variables:
   export BNET_CLIENT_ID="your_client_id"
   export BNET_CLIENT_SECRET="your_client_secret"
   export BNET_REGION="us"          # or "eu"
   export GUILD_SLUG="beautiful-chaos"

2. Run: python update_guild.py

Outputs:
- roster.json
- progress.json
- Prints ready-to-paste HTML for both sections
"""

import os
import sys
import json
import time
import re
import requests
from datetime import datetime
from collections import defaultdict

# Config from environment
CLIENT_ID = os.getenv("BNET_CLIENT_ID")
CLIENT_SECRET = os.getenv("BNET_CLIENT_SECRET")
REGION = os.getenv("BNET_REGION", "us").lower()
GUILD_SLUG = os.getenv("GUILD_SLUG", "beautiful-chaos")

# Known Forever raids (as of Dec 2026 launch)
RAIDS = {
    "Barrow Deeps": {"size": 10, "bosses": 8, "bosses_list": [
        "Chillhowl", "Elder Tangleclaw", "Khalith the Dreadspinner",
        "Well of Sorrow", "Amethrax", "Del'lynar Songwood",
        "Ravus and Darlissa", "Sonya Darkhallow"
    ]},
    "Hyjal Summit": {"size": 20, "bosses": 13, "bosses_list": [
        "Bandalar", "Time-Lost Battalion", "Old Gloomlurker", "Kathris the Haunted",
        # Add remaining as they are confirmed
    ]},
    "Onyxia's Lair": {"size": 40, "bosses": 1, "bosses_list": ["Onyxia"]}
}

if not CLIENT_ID or not CLIENT_SECRET:
    print("ERROR: Set BNET_CLIENT_ID and BNET_CLIENT_SECRET environment variables.")
    print("Get them free at https://develop.battle.net/ → API Access → Create New Client")
    sys.exit(1)

TOKEN_URL = f"https://{REGION}.battle.net/oauth/token"
API_BASE = f"https://{REGION}.api.blizzard.com"
NAMESPACE = f"profile-forever-{REGION}"

def get_token():
    resp = requests.post(
        TOKEN_URL,
        auth=(CLIENT_ID, CLIENT_SECRET),
        data={"grant_type": "client_credentials"},
        timeout=15
    )
    resp.raise_for_status()
    return resp.json()["access_token"]

def api_get(token, path, params=None):
    url = f"{API_BASE}{path}"
    params = params or {}
    params.update({"namespace": NAMESPACE, "locale": "en_US"})
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(url, params=params, headers=headers, timeout=20)
    return resp

def fetch_guild_info(token):
    resp = api_get(token, f"/data/wow/guild/{GUILD_SLUG}")
    resp.raise_for_status()
    return resp.json()

def fetch_guild_roster(token):
    resp = api_get(token, f"/data/wow/guild/{GUILD_SLUG}/roster")
    if resp.status_code == 404:
        print(f"Guild '{GUILD_SLUG}' not found in region {REGION}.")
        sys.exit(1)
    resp.raise_for_status()
    return resp.json()

def fetch_character_profile(token, name, surname):
    """Fetch individual character profile for race, class, etc."""
    slug = f"{name.lower()}-{surname.lower()}" if surname else name.lower()
    path = f"/profile/wow/character/{slug}"
    resp = api_get(token, path)
    if resp.status_code != 200:
        return None
    return resp.json()

def fetch_character_raids(token, name, surname):
    """Try to get raid encounters for a character. Returns list of killed bosses or empty."""
    slug = f"{name.lower()}-{surname.lower()}" if surname else name.lower()
    # Try the standard encounters/raids endpoint
    path = f"/profile/wow/character/{slug}/encounters/raids"
    resp = api_get(token, path)
    if resp.status_code != 200:
        return []
    data = resp.json()
    killed = []
    expansions = data.get("expansions", [])
    for exp in expansions:
        for instance in exp.get("instances", []):
            for mode in instance.get("modes", []):
                for encounter in mode.get("progress", {}).get("encounters", []):
                    if encounter.get("completed_count", 0) > 0 or encounter.get("last_kill_timestamp"):
                        killed.append({
                            "name": encounter.get("encounter", {}).get("name", "Unknown"),
                            "instance": instance.get("instance", {}).get("name", "Unknown"),
                            "kills": encounter.get("completed_count", 1)
                        })
    return killed

def main():
    print(f"Fetching Beautiful Chaos data ({REGION.upper()})...")
    token = get_token()

    guild = fetch_guild_info(token)
    roster_raw = fetch_guild_roster(token)

    members = roster_raw.get("members", [])
    members.sort(key=lambda m: (-m["character"].get("level", 0), m["character"].get("name", "")))

    # ---- Roster ----
    roster_out = {
        "guild": guild.get("name", "Beautiful Chaos"),
        "ruleset": guild.get("ruleset", {}).get("name", "Normal"),
        "faction": guild.get("faction", {}).get("name", "Unknown"),
        "member_count": len(members),
        "updated": datetime.utcnow().isoformat() + "Z",
        "members": []
    }

    level_60s = []
    for m in members:
        char = m["character"]
        full = f"{char.get('name', '')} {char.get('surname', '')}".strip()
        race = char.get("playable_race", {}).get("name", "Unknown")
        class_name = char.get("playable_class", {}).get("name", "Unknown")

        # If race or class missing, try the individual character profile
        if race == "Unknown" or class_name == "Unknown":
            profile = fetch_character_profile(token, char.get("name", ""), char.get("surname", ""))
            if profile:
                race = profile.get("race", {}).get("name", race)
                class_name = profile.get("character_class", {}).get("name", class_name)
            time.sleep(0.15)  # gentle rate limiting

        entry = {
            "name": char.get("name"),
            "surname": char.get("surname", ""),
            "full_name": full,
            "level": char.get("level"),
            "class": class_name,
            "race": race,
            "rank": m.get("rank", 0),
            "rank_name": "Guild Master" if m.get("rank") == 0 else f"Rank {m.get('rank', '?')}"
        }
        roster_out["members"].append(entry)
        if char.get("level", 0) >= 60:
            level_60s.append(entry)

    with open("roster.json", "w", encoding="utf-8") as f:
        json.dump(roster_out, f, indent=2, ensure_ascii=False)
    print(f"Saved roster ({len(members)} members, {len(level_60s)} at 60) → roster.json")

    # ---- Raid Progress (try Blizzard API on high-level members) ----
    print(f"\nChecking raid progress on up to 15 level-60 members...")
    all_kills = defaultdict(list)
    checked = 0
    for mem in level_60s[:15]:
        kills = fetch_character_raids(token, mem["name"], mem["surname"])
        if kills:
            for k in kills:
                all_kills[k["instance"]].append(k["name"])
        checked += 1
        time.sleep(0.25)  # be nice to the API

    # Deduplicate
    progress_summary = {}
    for instance, bosses in all_kills.items():
        unique = sorted(set(bosses))
        progress_summary[instance] = {
            "killed": unique,
            "count": len(unique)
        }

    progress_out = {
        "guild": roster_out["guild"],
        "updated": roster_out["updated"],
        "source": "Blizzard Battle.net API (profile-forever)",
        "note": "Encounter data is still sparse on Forever. For full rankings see Warcraft Logs / wowforeverprogress.com",
        "members_checked": checked,
        "progress": progress_summary,
        "known_raids": RAIDS,
        "links": {
            "warcraft_logs": "https://www.warcraftlogs.com/",
            "forever_progress": "https://wowforeverprogress.com/",
            "foreverdb": "https://foreverdb.net/"
        }
    }

    with open("progress.json", "w", encoding="utf-8") as f:
        json.dump(progress_out, f, indent=2, ensure_ascii=False)
    print(f"Saved progress → progress.json")

    # ---- Update index.html directly so data is baked in ----
    try:
        with open("index.html", "r", encoding="utf-8") as f:
            html = f.read()

        # Roster rows
        rows = []
        for mem in roster_out["members"][:80]:
            rows.append(
                f'                <tr><td>{mem["full_name"]}</td><td>{mem["race"]}</td>'
                f'<td>{mem["class"]}</td><td>{mem["level"]}</td><td>{mem["rank_name"]}</td></tr>'
            )
        if len(roster_out["members"]) > 80:
            rows.append(f'                <tr><td colspan="5">... and {len(roster_out["members"]) - 80} more members</td></tr>')
        roster_tbody = "\n".join(rows) if rows else '                <tr><td colspan="5" style="text-align:center;">No members found</td></tr>'

        # Simple replace of the roster tbody content
        import re
        html = re.sub(
            r'(<tbody id="roster-body">)(.*?)(</tbody>)',
            r'\1\n' + roster_tbody + r'\n            \3',
            html,
            flags=re.DOTALL
        )

        # Update status text
        updated_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        html = re.sub(
            r'(id="roster-status">)(.*?)(</p>)',
            f'\\1{roster_out["guild"]} — {roster_out["ruleset"]} ruleset ({roster_out["member_count"]} members)\\3',
            html,
            count=1
        )
        html = re.sub(
            r'(id="roster-meta">)(.*?)(</p>)',
            f'\\1Updated {updated_str}\\3',
            html,
            count=1
        )

        # Progress content
        if progress_summary:
            prog_html = '<table class="roster-table" style="margin:0 auto; max-width:600px;"><thead><tr><th>Instance</th><th>Bosses Killed</th></tr></thead><tbody>'
            for inst, data in progress_summary.items():
                names = ", ".join(data["killed"][:5])
                prog_html += f'<tr><td>{inst}</td><td>{data["count"]} ({names})</td></tr>'
            prog_html += '</tbody></table>'
        else:
            prog_html = '''<p>No raid kills found in the Blizzard API yet.</p>
            <p style="margin-top:0.5rem; color:#aaa;">Encounters are still sparse on Forever. Full rankings live on the sites below.</p>'''

        html = re.sub(
            r'(<div id="progress-content"[^>]*>)(.*?)(</div>)',
            r'\1\n            ' + prog_html + r'\n        \3',
            html,
            flags=re.DOTALL
        )
        html = re.sub(
            r'(id="progress-status">)(.*?)(</p>)',
            f'\\1Last checked: {updated_str}\\3',
            html,
            count=1
        )

        with open("index.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("Updated index.html with latest roster and progress")
    except Exception as e:
        print(f"Could not update index.html: {e}")

    # ---- HTML output (also printed for manual paste if needed) ----
    print("\n" + "="*60)
    print("ROSTER TABLE (also written into index.html)")
    print("="*60)
    print("<tbody>")
    for mem in roster_out["members"][:60]:
        print(f'    <tr><td>{mem["full_name"]}</td><td>{mem["race"]}</td><td>{mem["class"]}</td><td>{mem["level"]}</td><td>{mem["rank_name"]}</td></tr>')
    if len(roster_out["members"]) > 60:
        print(f'    <tr><td colspan="5">... and {len(roster_out["members"]) - 60} more</td></tr>')
    print("</tbody>")

    print(f"\nDone. Members: {len(members)} | Level 60s checked: {checked}")
    print("For richer progress data, upload logs to Warcraft Logs and claim the guild on wowforeverprogress.com")

if __name__ == "__main__":
    main()
