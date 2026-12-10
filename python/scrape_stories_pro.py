"""PRO: scrape active Instagram stories with the campaign context built in.

Each story also carries the sponsor brand on a paid partnership, the feed
post it promotes, poll and slider votes, countdowns, the place sticker,
highlight titles, Instagram's AI label and the account's type, website and
category (37 fields per story).

Usage:
    export APIFY_TOKEN=your_token_here
    python scrape_stories_pro.py adidas eater

Requires: pip install apify-client
"""

import json
import os
import sys

from apify_client import ApifyClient

ACTOR = "intropix/instagram-stories-scraper-pro"


def scrape(usernames: list[str], max_results: int = 10) -> list[dict]:
    """maxResults is the most stories per account; every account is checked."""
    token = os.environ.get("APIFY_TOKEN")
    if not token:
        sys.exit("APIFY_TOKEN is not set. Export it before running.")
    client = ApifyClient(token)
    run = client.actor(ACTOR).call(
        run_input={"usernames": usernames, "maxResults": max_results}
    )
    if run["status"] != "SUCCEEDED":
        raise RuntimeError(f"run finished with status {run['status']}")

    # An empty dataset means either "no active stories" or "run refused"
    # (free daily limit, for example). The OUTPUT record says which.
    output = client.key_value_store(run["defaultKeyValueStoreId"]).get_record("OUTPUT")
    if output and output["value"].get("outcome") == "denied":
        value = output["value"]
        print(
            f"run refused ({value.get('reason')}): {value.get('message')}",
            file=sys.stderr,
        )
        return []

    return list(client.dataset(run["defaultDatasetId"]).iterate_items())


def describe(s: dict) -> list[str]:
    """The PRO context of one story, one line per sticker or label present."""
    lines = []
    if s.get("sponsor_usernames"):
        lines.append(f"  paid partnership with: {', '.join(s['sponsor_usernames'])}")
    if s.get("reshared_post_shortcode"):
        lines.append(f"  promotes post: https://www.instagram.com/p/{s['reshared_post_shortcode']}/")
    if s.get("reshared_story_author"):
        lines.append(f"  reshares a story by: @{s['reshared_story_author']}")
    for poll in s.get("polls") or []:
        votes = ", ".join(f"{o.get('text')}: {o.get('votes')}" for o in poll.get("options") or [])
        lines.append(f"  poll ({poll.get('total_votes')} votes): {votes}")
    for slider in s.get("sliders") or []:
        lines.append(f"  slider {slider.get('emoji')}: average {slider.get('average')}, "
                     f"{slider.get('votes')} votes")
    for countdown in s.get("countdowns") or []:
        lines.append(f"  countdown '{countdown.get('text')}' ends {countdown.get('ends_at')}")
    loc = s.get("location")
    if loc:
        lines.append(f"  place: {loc.get('name')} ({loc.get('latitude')}, {loc.get('longitude')})")
    if s.get("highlight_titles"):
        lines.append(f"  saved to highlights: {', '.join(s['highlight_titles'])}")
    if s.get("ai_label"):
        lines.append(f"  AI label: {s['ai_label']}")
    if s.get("link_urls"):
        lines.append(f"  links: {' '.join(s['link_urls'])}")
    return lines


if __name__ == "__main__":
    usernames = sys.argv[1:] or ["adidas"]
    stories = scrape(usernames, int(os.environ.get("MAX_RESULTS", "10")))
    if not sys.stdout.isatty():
        # piped: emit clean JSON (python scrape_stories_pro.py adidas > stories.json)
        print(json.dumps(stories, indent=2))
    else:
        print(f"{len(stories)} active stories for {', '.join(usernames)}\n")
        for s in stories:
            print(f"@{s.get('username')} ({s.get('account_type')}) [{s.get('media_type')}] "
                  f"posted {s.get('taken_at')}, expires {s.get('expiring_at')}")
            for line in describe(s):
                print(line)
