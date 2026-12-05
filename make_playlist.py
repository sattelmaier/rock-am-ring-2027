#!/usr/bin/env python3
"""Build a Spotify playlist with the hits to know from every Rock am Ring 2027 band.

Only the Python standard library is used. Run:

    python3 make_playlist.py --client-id YOUR_CLIENT_ID          # create / update the playlist
    python3 make_playlist.py --client-id YOUR_CLIENT_ID --dry-run  # only show what it would add
    python3 make_playlist.py --export                              # write playlist.txt, no Spotify needed

How it works
- data/lineup.tsv lists the bands. Headliners get up to 10 songs, everyone else up to 6.
- data/hits.tsv lists hand-picked songs per band. Each one is looked up with Spotify search.
- A band with fewer hand-picked songs is filled up from Spotify search results for the
  artist (search results come roughly in popularity order). Spotify removed the
  "artist top tracks" endpoint for personal apps in February 2026, so search is all there is.
- If the script picks the wrong artist (two bands with the same name), put the right
  Spotify artist ID in the spotify_artist_id column of data/lineup.tsv and run it again.

Running it again replaces the playlist's contents, so it is safe to re-run after a new
line-up wave: add the bands to data/lineup.tsv and run it once more.
"""

import argparse
import base64
import csv
import hashlib
import http.server
import json
import os
import re
import secrets
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE = os.path.join(HERE, ".spotify_token.json")
STATE_FILE = os.path.join(HERE, ".playlist_id")
REPORT_FILE = os.path.join(HERE, "report.md")
EXPORT_FILE = os.path.join(HERE, "playlist.txt")

REDIRECT_URI = "http://127.0.0.1:8888/callback"
SCOPES = "playlist-modify-private playlist-modify-public"
API = "https://api.spotify.com/v1"
PLAYLIST_NAME = "Rock am Ring 2027 – Hits to know"
PLAYLIST_DESC = "The songs to know from every band announced for Rock am Ring 2027 (4–6 June, Nürburgring)."
HEADLINER_SONGS = 10
OTHER_SONGS = 6


# ---------------------------------------------------------------- data

def read_tsv(name):
    with open(os.path.join(HERE, "data", name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def load_data():
    lineup = read_tsv("lineup.tsv")
    hits = {}
    for row in read_tsv("hits.tsv"):
        hits.setdefault(row["band"], []).append(row["track"])
    unknown = set(hits) - {b["band"] for b in lineup}
    if unknown:
        sys.exit(f"hits.tsv names bands that are not in lineup.tsv: {sorted(unknown)}")
    return lineup, hits


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"^the ", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


# ---------------------------------------------------------------- auth (PKCE, no client secret)

def _pkce_pair():
    verifier = secrets.token_urlsafe(64)[:128]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def _token_request(data):
    req = urllib.request.Request(
        "https://accounts.spotify.com/api/token",
        data=urllib.parse.urlencode(data).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req) as r:
        tok = json.load(r)
    tok["expires_at"] = time.time() + tok.get("expires_in", 3600) - 60
    return tok


def _save_token(tok):
    with open(TOKEN_FILE, "w") as f:
        json.dump(tok, f)
    os.chmod(TOKEN_FILE, 0o600)


def _wait_for_code(auth_url, state, manual):
    """Return the authorization code: from the local callback, or pasted by the user."""
    if not manual:
        result = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                result.update({k: v[0] for k, v in q.items()})
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write("<h2>Done – you can close this tab and go back to the terminal.</h2>".encode())

            def log_message(self, *args):
                pass

        try:
            server = http.server.HTTPServer(("127.0.0.1", 8888), Handler)
        except OSError:
            manual = True
        else:
            threading.Thread(target=server.handle_request, daemon=True).start()
            print("Opening Spotify in your browser to log in …")
            print(f"If no browser opens, visit:\n  {auth_url}\n")
            webbrowser.open(auth_url)
            for _ in range(300):
                if result:
                    break
                time.sleep(1)
            server.server_close()
            if result.get("state") != state or "code" not in result:
                sys.exit(f"Login failed or timed out: {result.get('error', 'no answer')}")
            return result["code"]

    print("Open this link in a browser, log in and allow access:\n")
    print(f"  {auth_url}\n")
    print("The browser then goes to a page that does not load (127.0.0.1…). That is expected.")
    pasted = input("Copy the whole address from the address bar and paste it here: ").strip()
    q = urllib.parse.parse_qs(urllib.parse.urlparse(pasted).query)
    if q.get("state", [None])[0] != state or "code" not in q:
        sys.exit("That address has no valid login code. Run the script again.")
    return q["code"][0]


def get_token(client_id, manual=False):
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE) as f:
            tok = json.load(f)
        if tok.get("client_id") == client_id:
            if time.time() < tok["expires_at"]:
                return tok["access_token"]
            try:
                new = _token_request({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"],
                                      "client_id": client_id})
                new.setdefault("refresh_token", tok["refresh_token"])
                new["client_id"] = client_id
                _save_token(new)
                return new["access_token"]
            except urllib.error.HTTPError:
                pass  # refresh token expired or revoked: log in again

    verifier, challenge = _pkce_pair()
    state = secrets.token_urlsafe(16)
    auth_url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
        "client_id": client_id, "response_type": "code", "redirect_uri": REDIRECT_URI, "scope": SCOPES,
        "code_challenge_method": "S256", "code_challenge": challenge, "state": state,
    })
    code = _wait_for_code(auth_url, state, manual)
    tok = _token_request({"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT_URI,
                          "client_id": client_id, "code_verifier": verifier})
    tok["client_id"] = client_id
    _save_token(tok)
    return tok["access_token"]


# ---------------------------------------------------------------- API

class Spotify:
    def __init__(self, token):
        self.token = token

    def call(self, method, path, params=None, body=None):
        url = path if path.startswith("http") else API + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(6):
            req = urllib.request.Request(url, data=data, method=method, headers={
                "Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req) as r:
                    raw = r.read()
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as e:
                if e.code == 429 or e.code >= 500:
                    wait = int(e.headers.get("Retry-After", 2 ** attempt))
                    print(f"  (Spotify says wait {wait}s …)")
                    time.sleep(min(wait, 60))
                    continue
                e.body = e.read().decode(errors="replace")
                raise
        sys.exit("Spotify kept refusing requests (rate limit). Try again later.")

    def search_tracks(self, query):
        res = self.call("GET", "/search", {"q": query, "type": "track", "limit": 10})
        return [t for t in res.get("tracks", {}).get("items", []) if t]

    # Spotify renamed /playlists/{id}/tracks to /items in 2026 and moved playlist creation
    # to /me/playlists. Try the new path first and fall back to the old one.
    def call_either(self, method, new_path, old_path, **kw):
        try:
            return self.call(method, new_path, **kw)
        except urllib.error.HTTPError as e:
            if e.code in (404, 405, 410):
                return self.call(method, old_path, **kw)
            raise

    def create_playlist(self):
        body = {"name": PLAYLIST_NAME, "description": PLAYLIST_DESC, "public": False}
        try:
            return self.call("POST", "/me/playlists", body=body)["id"]
        except urllib.error.HTTPError as e:
            if e.code not in (404, 405, 410):
                raise
            me = self.call("GET", "/me")["id"]
            return self.call("POST", f"/users/{me}/playlists", body=body)["id"]

    def playlist_exists(self, pid):
        try:
            self.call("GET", f"/playlists/{pid}", {"fields": "id"})
            return True
        except urllib.error.HTTPError:
            return False

    def set_items(self, pid, uris):
        first, rest = uris[:100], uris[100:]
        self.call_either("PUT", f"/playlists/{pid}/items", f"/playlists/{pid}/tracks", body={"uris": first})
        for i in range(0, len(rest), 100):
            self.call_either("POST", f"/playlists/{pid}/items", f"/playlists/{pid}/tracks",
                             body={"uris": rest[i:i + 100]})


# ---------------------------------------------------------------- matching

JUNK = re.compile(r"\b(live|karaoke|instrumental|demo|acoustic version|remix|8-bit|tribute|commentary)\b", re.I)


def by_band(track, band, artist_id):
    if artist_id:
        return any(a["id"] == artist_id for a in track["artists"])
    return any(norm(a["name"]) == norm(band) for a in track["artists"])


def is_clean(track):
    return not JUNK.search(track["name"]) and not JUNK.search(track.get("album", {}).get("name", ""))


def find_song(sp, band, title, artist_id):
    for q in (f'track:"{title}" artist:"{band}"', f"{title} {band}"):
        hits = [t for t in sp.search_tracks(q) if by_band(t, band, artist_id)]
        clean = [t for t in hits if is_clean(t)]
        exact = [t for t in clean if norm(t["name"]).startswith(norm(title))]
        for pool in (exact, clean, hits):
            if pool:
                return pool[0]
    return None


def fill_up(sp, band, artist_id, have, need):
    """Most popular remaining songs of the band, from artist search."""
    out = []
    seen = {norm(t["name"]) for t in have}
    for t in sp.search_tracks(f'artist:"{band}"'):
        if len(out) >= need:
            break
        if by_band(t, band, artist_id) and is_clean(t) and norm(t["name"]) not in seen:
            seen.add(norm(t["name"]))
            out.append(t)
    return out


def pick_tracks(sp, lineup, hits):
    chosen, report = [], []
    for row in lineup:
        band = row["band"]
        artist_id = (row.get("spotify_artist_id") or "").strip() or None
        want = HEADLINER_SONGS if row["headliner"] == "yes" else OTHER_SONGS
        got, missing = [], []
        for title in hits.get(band, [])[:want]:
            t = find_song(sp, band, title, artist_id)
            if t:
                got.append(t)
                if not artist_id:  # lock onto the artist the hand-picked song belongs to
                    artist_id = next(a["id"] for a in t["artists"] if norm(a["name"]) == norm(band))
            else:
                missing.append(title)
        auto = fill_up(sp, band, artist_id, got, want - len(got)) if len(got) < want else []
        tracks = got + auto
        chosen.extend(tracks)
        artist = next((a for t in tracks for a in t["artists"] if by_band({"artists": [a]}, band, artist_id)), None)
        report.append((row, tracks, len(got), missing, artist))
        print(f"  {band:28} {len(tracks)} songs" + (f"   (not found: {', '.join(missing)})" if missing else ""))
    return chosen, report


def write_report(report, pid):
    lines = [f"# {PLAYLIST_NAME}\n"]
    if pid:
        lines.append(f"Playlist: https://open.spotify.com/playlist/{pid}\n")
    lines.append("Songs marked *auto* were not hand-picked: they are the band's top search results on Spotify. "
                 "If a band shows the wrong artist, copy the right artist ID from its Spotify link "
                 "into `data/lineup.tsv` and run the script again.\n")
    for row, tracks, n_hand, missing, artist in report:
        art = f"[{artist['name']}](https://open.spotify.com/artist/{artist['id']}) `{artist['id']}`" if artist else "*not found on Spotify*"
        lines.append(f"\n## {row['band']}{' (headliner)' if row['headliner'] == 'yes' else ''} – wave {row['wave']}\n")
        lines.append(f"Artist: {art}\n")
        for i, t in enumerate(tracks):
            lines.append(f"- {t['name']}{'' if i < n_hand else ' *auto*'}")
        for m in missing:
            lines.append(f"- ~~{m}~~ (not found)")
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------- main

def export(lineup, hits):
    with open(EXPORT_FILE, "w", encoding="utf-8") as f:
        for row in lineup:
            for title in hits.get(row["band"], []):
                f.write(f"{row['band']} - {title}\n")
    no_picks = [r["band"] for r in lineup if r["band"] not in hits]
    print(f"Wrote {EXPORT_FILE}.")
    print(f"{len(no_picks)} bands have no hand-picked songs yet (the Spotify script fills these in): "
          + ", ".join(no_picks))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--client-id", default=os.environ.get("SPOTIFY_CLIENT_ID"),
                    help="Client ID of your Spotify app (or set SPOTIFY_CLIENT_ID)")
    ap.add_argument("--dry-run", action="store_true", help="find the songs but do not touch any playlist")
    ap.add_argument("--manual-login", action="store_true",
                    help="paste the login address by hand (for a computer without a browser)")
    ap.add_argument("--new", action="store_true", help="make a new playlist instead of updating the last one")
    ap.add_argument("--export", action="store_true", help="only write playlist.txt (Artist - Song), no Spotify")
    args = ap.parse_args()

    lineup, hits = load_data()
    if args.export:
        return export(lineup, hits)
    if not args.client_id:
        ap.error("--client-id is required (see README.md, step 1)")

    sp = Spotify(get_token(args.client_id, args.manual_login))
    print(f"Looking up songs for {len(lineup)} bands …")
    tracks, report = pick_tracks(sp, lineup, hits)
    uris = list(dict.fromkeys(t["uri"] for t in tracks))

    pid = None
    if not args.dry_run:
        if not args.new and os.path.exists(STATE_FILE):
            pid = open(STATE_FILE).read().strip()
            if not sp.playlist_exists(pid):
                pid = None
        if not pid:
            pid = sp.create_playlist()
            with open(STATE_FILE, "w") as f:
                f.write(pid)
        sp.set_items(pid, uris)

    write_report(report, pid)
    print(f"\n{len(uris)} songs. Details: {REPORT_FILE}")
    if pid:
        print(f"Playlist: https://open.spotify.com/playlist/{pid}")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        sys.exit(f"Spotify error {e.code}: {getattr(e, 'body', '') or e.reason}")
