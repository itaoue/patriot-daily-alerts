#!/usr/bin/env python3
"""
Push a built newsletter issue to BigMailer as a campaign (draft by default).

    python tools/push_newsletter.py 2026-09-08-am              # create a DRAFT campaign (or update that issue's unsent draft)
    python tools/push_newsletter.py 2026-09-08-am --ready      # mark it ready so BigMailer sends it
    python tools/push_newsletter.py 2026-09-08-am --send-at 06:10   # schedule it for the next 06:10 New York time and mark it ready
    python tools/push_newsletter.py 2026-09-08-am --dry-run
    python tools/push_newsletter.py --brands | --lists         # discover ids

Environment: BIGMAILER_API_KEY, BIGMAILER_BRAND_ID, optional BIGMAILER_LIST_ID (one id or a comma-separated set;
leave it unset to send to EVERY list in the brand), optional BIGMAILER_SEGMENT_ID (default: the "30/60/10 Added"
engaged-readers segment; "none" = no segment, i.e. every contact on the lists), optional BM_SEND_TZ (default
America/New_York), optional BM_FROM_NAME / BM_FROM_EMAIL / BM_REPLY_TO.
The HTML uses BigMailer merge tags *|UNSUB|* and the static "View online" URL.
"""
import argparse
import datetime
import os
import pathlib
import sys
import time
import zoneinfo

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
BM = "https://api.bigmailer.io/v1"
# "30/60/10 Added": opened in 30 days, clicked in 60, or added in the last 10. Without a segment the issue goes to every
# contact on the lists (~84k, a quarter of them soft-bouncing) instead of the ~16k engaged readers.
DEFAULT_SEGMENT = "6e0c200a-f9f4-489c-b743-862c1eed7930"
MIN_LEAD = 15 * 60  # BigMailer needs some room before a scheduled send


def segment_id():
    v = os.environ.get("BIGMAILER_SEGMENT_ID", "").strip() or DEFAULT_SEGMENT
    return None if v.lower() == "none" else v


def next_send_time(hhmm, now=None, tz=None):
    """The next HH:MM in the send timezone that is at least MIN_LEAD away, as an aware datetime."""
    tz = zoneinfo.ZoneInfo(tz or os.environ.get("BM_SEND_TZ") or "America/New_York")
    now = (now or datetime.datetime.now(tz)).astimezone(tz)
    hh, mm = (int(x) for x in hhmm.split(":"))
    when = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if when < now + datetime.timedelta(seconds=MIN_LEAD):
        when = (when + datetime.timedelta(days=1)).replace(hour=hh, minute=mm)  # same wall-clock time across a DST change
    return when


def schedule(brand, cid, when, segment):
    """Set the send time, check that it and the segment were saved, then mark the campaign ready. A campaign that is
    "ready" without a time sends at once, and one without its segment goes to every contact, so either miss leaves a draft."""
    url = f"{BM}/brands/{brand}/bulk-campaigns/{cid}"
    ts = int(when.timestamp())
    r = requests.post(url, headers=headers(), json={"scheduled_for": ts}, timeout=60)
    if r.status_code >= 300:
        sys.exit(f"left as a DRAFT: BigMailer refused the send time {r.status_code}: {r.text[:300]}")
    c = requests.get(url, headers=headers(), timeout=30).json()
    if c.get("scheduled_for") != ts:
        sys.exit("left as a DRAFT: the send time did not save; schedule it by hand")
    if (c.get("segment_id") or None) != segment:
        sys.exit(f"left as a DRAFT: segment is {c.get('segment_id')}, expected {segment}; fix it and schedule by hand")
    r = requests.post(url, headers=headers(), json={"ready": True}, timeout=60)
    if r.status_code >= 300:
        sys.exit(f"left as a DRAFT: BigMailer refused 'ready' {r.status_code}: {r.text[:300]}")
    c = requests.get(url, headers=headers(), timeout=30).json()
    print(f"scheduled: status {c.get('status')} for {when:%Y-%m-%d %H:%M %Z}")
    if c.get("status") != "pending":
        sys.exit(f"status is '{c.get('status')}', not 'pending'; check the campaign in BigMailer")


def need(name):
    v = os.environ.get(name, "")
    if not v:
        sys.exit(f"Set {name} first.")
    return v


def headers():
    return {"X-API-Key": need("BIGMAILER_API_KEY"), "accept": "application/json", "content-type": "application/json"}


def all_lists(brand):
    r = requests.get(f"{BM}/brands/{brand}/lists?limit=100", headers=headers(), timeout=30)
    r.raise_for_status()
    return r.json().get("data", [])


def recent_campaigns(brand):
    """The brand's bulk campaigns (all pages); empty on any API error, so a lookup failure only means a new draft."""
    out, cursor = [], ""
    try:
        for _ in range(20):
            r = requests.get(f"{BM}/brands/{brand}/bulk-campaigns?limit=100" + (f"&cursor={cursor}" if cursor else ""),
                             headers=headers(), timeout=30)
            r.raise_for_status()
            j = r.json()
            out += j.get("data", [])
            cursor = j.get("cursor") or ""
            if not j.get("has_more") or not cursor:
                break
    except (requests.RequestException, ValueError) as exc:
        print(f"  could not list campaigns ({exc}); creating a new one")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("campaign", nargs="?", help="issue id like 2026-09-08-am (from dist/newsletters)")
    ap.add_argument("--ready", action="store_true", help="mark the campaign ready to send (default: draft)")
    ap.add_argument("--send-at", metavar="HH:MM", help="schedule for the next HH:MM New York time (BM_SEND_TZ) and mark it ready")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--brands", action="store_true")
    ap.add_argument("--lists", action="store_true")
    a = ap.parse_args()
    if a.brands:
        for b in requests.get(f"{BM}/brands?limit=50", headers=headers(), timeout=30).json().get("data", []):
            print(f"  {b['id']}  {b['name']}  from: {b.get('from_name')} <{b.get('from_email')}>")
        return
    brand = need("BIGMAILER_BRAND_ID")
    if a.lists:
        for lst in all_lists(brand):
            print(f"  {lst['id']}  {lst['name']}  ({lst.get('num_contacts', '?')} contacts)")
        return
    if not a.campaign:
        sys.exit("campaign id required, e.g. 2026-09-08-am")
    import json
    base = ROOT / "dist" / "newsletters" / a.campaign
    issue = json.loads(base.with_suffix(".json").read_text())
    html = base.with_suffix(".html").read_text(encoding="utf-8")
    text = base.with_suffix(".txt").read_text(encoding="utf-8")
    b = requests.get(f"{BM}/brands/{brand}", headers=headers(), timeout=30).json()
    from_name = os.environ.get("BM_FROM_NAME") or b.get("from_name") or "Patriot Daily Alerts"
    from_email = os.environ.get("BM_FROM_EMAIL") or b.get("from_email")
    env_lists = [x.strip() for x in os.environ.get("BIGMAILER_LIST_ID", "").split(",") if x.strip()]
    if env_lists:
        list_ids, list_desc = env_lists, f"{len(env_lists)} list(s) from BIGMAILER_LIST_ID"
    else:
        lists = all_lists(brand)
        if not lists:
            sys.exit("the brand has no lists")
        list_ids = [lst["id"] for lst in lists]
        list_desc = "all lists: " + ", ".join(f"{lst['name']} ({lst.get('num_contacts', '?')})" for lst in lists)
    payload = {
        "name": f"PDA {a.campaign}", "subject": issue["subject"], "preview": issue.get("preheader", ""),
        "from": {"name": from_name, "email": from_email},
        "reply_to": {"name": from_name, "email": os.environ.get("BM_REPLY_TO") or from_email},
        "html": html, "text": text, "list_ids": list_ids,
        "track_opens": True, "track_clicks": True, "ready": bool(a.ready) and not a.send_at,
    }
    segment = segment_id()
    if segment:
        payload["segment_id"] = segment
    when = next_send_time(a.send_at) if a.send_at else None
    print(f"brand {b.get('name')} | from {from_name} <{from_email}> | {list_desc} | segment {segment or 'NONE (every contact)'} | "
          f"subject '{issue['subject']}' | html {len(html):,} chars | "
          + (f"send at {when:%Y-%m-%d %H:%M %Z}" if when else f"ready={a.ready}"))
    if a.dry_run:
        print("dry run: nothing created")
        return
    # a rebuilt issue (same name) replaces its unsent draft instead of leaving a second campaign beside it
    draft = next((c for c in recent_campaigns(brand) if c.get("name") == payload["name"] and c.get("status") == "draft"), None)
    if draft:
        r = requests.post(f"{BM}/brands/{brand}/bulk-campaigns/{draft['id']}", headers=headers(), json=payload, timeout=60)
        if r.status_code >= 300:
            sys.exit(f"BigMailer error updating draft {draft['id']} {r.status_code}: {r.text[:400]}")
        print(f"draft updated: id {draft['id']}")
        if when:
            schedule(brand, draft["id"], when, segment)
        return
    r = requests.post(f"{BM}/brands/{brand}/bulk-campaigns", headers=headers(), json=payload, timeout=60)
    if r.status_code >= 300:
        sys.exit(f"BigMailer error {r.status_code}: {r.text[:400]}")
    c = r.json()
    print(f"campaign created: id {c.get('id')} status {c.get('status')}")
    if when:
        schedule(brand, c["id"], when, segment)


if __name__ == "__main__":
    main()
