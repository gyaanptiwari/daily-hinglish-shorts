"""One-time local helper to exchange a short-lived Meta Graph Explorer token for:
  1. Never-expiring Facebook Page Access Token (META_ACCESS_TOKEN)
  2. Your Facebook Page ID (FB_PAGE_ID)
  3. Your linked Instagram Business/Creator Account ID (IG_USER_ID)

Run once on your own computer after creating a Business-type Meta App at
https://developers.facebook.com/apps/ and generating a short-lived User Token in
Graph API Explorer with permissions:
  pages_show_list, pages_read_engagement, pages_manage_posts,
  instagram_basic, instagram_content_publish

Usage:
    python3 get_meta_token.py --app-id YOUR_APP_ID --app-secret YOUR_APP_SECRET --token SHORT_USER_TOKEN
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.parse
import urllib.request

GRAPH_VER = "v27.0"


def get_json(url: str) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Meta Graph API HTTP {exc.code}: {body}") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="Mint a never-expiring Meta Page token + fetch FB_PAGE_ID & IG_USER_ID.")
    parser.add_argument("--app-id", required=True, help="Meta App ID.")
    parser.add_argument("--app-secret", required=True, help="Meta App Secret.")
    parser.add_argument("--token", required=True, help="Short-lived User Access Token from Graph API Explorer.")
    parser.add_argument("--graph-version", default=GRAPH_VER, help=f"Graph API version (default {GRAPH_VER}).")
    args = parser.parse_args()

    base = f"https://graph.facebook.com/{args.graph_version}"

    # 1. Exchange short-lived user token -> 60-day long-lived user token
    qs = urllib.parse.urlencode({
        "grant_type": "fb_exchange_token",
        "client_id": args.app_id.strip(),
        "client_secret": args.app_secret.strip(),
        "fb_exchange_token": args.token.strip(),
    })
    ll_resp = get_json(f"{base}/oauth/access_token?{qs}")
    ll_token = ll_resp.get("access_token")
    if not ll_token:
        raise RuntimeError(f"No long-lived token returned: {ll_resp}")

    # 2. List Pages + linked Instagram Business/Creator accounts (Page tokens from long-lived user tokens do not expire)
    acc_qs = urllib.parse.urlencode({
        "fields": "id,name,access_token,instagram_business_account{id,username}",
        "access_token": ll_token,
    })
    pages = get_json(f"{base}/me/accounts?{acc_qs}").get("data") or []
    if not pages:
        raise RuntimeError(
            "No Facebook Pages returned! Make sure you selected your Page and granted "
            "pages_show_list + pages_manage_posts + pages_read_engagement in Graph API Explorer."
        )

    print("\n=== FOUND FACEBOOK PAGES & LINKED INSTAGRAM ACCOUNTS ===")
    for i, pg in enumerate(pages, start=1):
        ig = pg.get("instagram_business_account") or {}
        print(f"\n[{i}] Page: {pg.get('name')}")
        print(f"    FB_PAGE_ID        = {pg.get('id')}")
        print(f"    IG_USER_ID        = {ig.get('id', '(NOT LINKED — link IG Pro account to this Page)')}"
              + (f"  (@{ig.get('username')})" if ig.get("username") else ""))
        print(f"    META_ACCESS_TOKEN = {pg.get('access_token')}")
    print("\n========================================================")
    print("Save the 3 values above as GitHub Actions secrets (never commit or paste in chat!).")


if __name__ == "__main__":
    main()
