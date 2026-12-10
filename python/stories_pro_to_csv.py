"""PRO: scrape Instagram stories and write them to stories_pro.csv.

One row per story with the campaign context flattened into plain columns:
sponsor brands, the promoted feed post, poll and slider votes, place sticker
and coordinates, highlight titles, AI label and the account details. Opens
directly in Google Sheets or Excel.

Usage:
    export APIFY_TOKEN=your_token_here
    python stories_pro_to_csv.py adidas eater zara

Requires: pip install apify-client
"""

import csv
import os
import sys

from scrape_stories_pro import scrape

FIELDS = [
    "username", "account_type", "owner_category", "owner_website", "story_pk",
    "taken_at", "expiring_at", "media_type", "caption", "link_urls", "mentions",
    "hashtags", "coauthors", "is_paid_partnership", "sponsor_usernames",
    "reshared_post_url", "reshared_story_author", "crossposted_to_facebook",
    "polls", "sliders", "countdowns", "place_name", "place_address",
    "place_lat", "place_lng", "highlight_titles", "ai_label", "music_title",
    "music_artist", "media_url",
]
LIST_FIELDS = {"link_urls", "mentions", "hashtags", "coauthors",
               "sponsor_usernames", "highlight_titles"}


def _defuse(value):
    """Neutralise spreadsheet formula injection.

    Captions, poll options and display names are attacker-controlled. Excel
    and Sheets evaluate a cell starting with = + - @ as a formula on open, so
    prefix those with a quote and keep them as literal text.
    """
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def flatten(s: dict) -> dict:
    row = dict(s)
    for field in LIST_FIELDS:
        if isinstance(row.get(field), list):
            row[field] = " ".join(row[field])
    shortcode = s.get("reshared_post_shortcode")
    row["reshared_post_url"] = f"https://www.instagram.com/p/{shortcode}/" if shortcode else ""
    row["polls"] = " | ".join(
        "; ".join(f"{o.get('text')}={o.get('votes')}" for o in p.get("options") or [])
        for p in s.get("polls") or []
    )
    row["sliders"] = " | ".join(
        f"{sl.get('emoji')} avg {sl.get('average')} ({sl.get('votes')} votes)"
        for sl in s.get("sliders") or []
    )
    row["countdowns"] = " | ".join(
        f"{c.get('text')} until {c.get('ends_at')}" for c in s.get("countdowns") or []
    )
    loc = s.get("location") or {}
    row["place_name"] = loc.get("name")
    row["place_address"] = loc.get("address")
    row["place_lat"] = loc.get("latitude")
    row["place_lng"] = loc.get("longitude")
    return row


def to_csv(stories: list[dict], path: str = "stories_pro.csv") -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for story in stories:
            writer.writerow({k: _defuse(v) for k, v in flatten(story).items()})


if __name__ == "__main__":
    usernames = sys.argv[1:] or ["adidas"]
    stories = scrape(usernames, int(os.environ.get("MAX_RESULTS", "10")))
    to_csv(stories)
    print(f"wrote {len(stories)} stories to stories_pro.csv")
