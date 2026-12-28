"""One-time local helper to generate a YouTube OAuth2 refresh token for GitHub Actions.

Run on your own computer (with a browser) after creating a Desktop App OAuth Client ID
in Google Cloud Console with the YouTube Data API v3 enabled:

    python3 src/get_youtube_token.py --client-id YOUR_ID --client-secret YOUR_SECRET

Or download client_secret.json and pass --client-secrets client_secret.json.
Copy the printed YOUTUBE_REFRESH_TOKEN into GitHub:
  Settings -> Secrets and variables -> Actions -> New repository secret
"""

from __future__ import annotations

import argparse
import http.server
import json
import secrets
import threading
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Obtain a long-lived YouTube OAuth2 refresh token.")
    parser.add_argument("--client-secrets", type=Path, help="Path to Google OAuth client_secret.json.")
    parser.add_argument("--client-id", help="OAuth Client ID.")
    parser.add_argument("--client-secret", help="OAuth Client Secret.")
    parser.add_argument("--port", type=int, default=8765, help="Local callback port (default 8765).")
    parser.add_argument("--upload-only", action="store_true", help="Request only youtube.upload scope (no comments).")
    args = parser.parse_args()

    if args.client_secrets:
        data = json.loads(args.client_secrets.read_text(encoding="utf-8"))
        cfg = data.get("installed") or data.get("web") or {}
        client_id = cfg["client_id"]
        client_secret = cfg["client_secret"]
    elif args.client_id and args.client_secret:
        client_id = args.client_id.strip()
        client_secret = args.client_secret.strip()
    else:
        parser.error("Provide --client-secrets client_secret.json OR both --client-id and --client-secret.")

    scopes = [SCOPES[0]] if args.upload_only else SCOPES
    redirect_uri = f"http://localhost:{args.port}/"
    state = secrets.token_urlsafe(16)
    result: dict[str, str] = {}
    done = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if qs.get("state", [""])[0] != state:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Invalid state.")
                return
            if "code" in qs:
                result["code"] = qs["code"][0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"<h2>Success! You can close this tab and return to your terminal.</h2>")
            else:
                result["error"] = qs.get("error", ["unknown"])[0]
                self.send_response(400)
                self.end_headers()
                self.wfile.write(f"OAuth error: {result['error']}".encode("utf-8"))
            done.set()

        def log_message(self, fmt, *a):
            return

    server = http.server.HTTPServer(("127.0.0.1", args.port), Handler)
    thread = threading.Thread(target=server.handle_request, daemon=True)
    thread.start()

    auth_params = urllib.parse.urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    })
    url = f"{AUTH_URL}?{auth_params}"
    print("\nOpening Google sign-in in your browser (or visit this URL manually):\n")
    print(url + "\n")
    webbrowser.open(url)
    done.wait(timeout=180)
    server.server_close()

    if "code" not in result:
        raise RuntimeError(f"Authorization failed or timed out: {result.get('error', 'timeout')}")

    token_data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "code": result["code"],
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }).encode("utf-8")
    req = urllib.request.Request(
        TOKEN_URL,
        data=token_data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        tokens = json.loads(resp.read().decode("utf-8"))

    refresh = tokens.get("refresh_token")
    if not refresh:
        raise RuntimeError(f"No refresh_token returned. Ensure prompt=consent was used. Response keys: {list(tokens.keys())}")

    print("\n=== SAVE THESE 3 GITHUB ACTIONS SECRETS ===")
    print(f"YOUTUBE_CLIENT_ID     = {client_id}")
    print(f"YOUTUBE_CLIENT_SECRET = {client_secret}")
    print(f"YOUTUBE_REFRESH_TOKEN = {refresh}")
    print("===========================================")
    print("Keep these secret! Never commit them to Git.")


if __name__ == "__main__":
    main()
