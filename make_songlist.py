#!/usr/bin/env python3
"""Write SONGS.md (song list with Spotify links), playlist.txt and playlist-fan-favourites.txt from data/."""

import csv
import os
import re
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))


def read(name):
    with open(os.path.join(HERE, "data", name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def main():
    lineup = read("lineup.tsv")
    songs = {}
    for row in read("hits.tsv"):
        songs.setdefault(row["band"], []).append(row["track"])
    deep = {}
    for row in read("deepcuts.tsv"):
        deep.setdefault(row["band"], []).append(row["track"])
    total = sum(len(v) for v in songs.values())
    total_deep = sum(len(v) for v in deep.values())

    def link(band, song):
        return f"[{song}](https://open.spotify.com/search/{urllib.parse.quote(f'{band} {song}')})"

    groups = [
        ("Headliners", lambda r: r["headliner"] == "yes"),
        ("First wave (15 Sep 2026)", lambda r: r["headliner"] != "yes" and r["wave"] == "1"),
        ("Second wave (21 Oct 2026)", lambda r: r["wave"] == "2"),
        ("Third wave (13 Nov 2026)", lambda r: r["wave"] == "3"),
        ("Also announced (wave not confirmed)", lambda r: r["wave"] == "3?"),
    ]

    out = [
        "# Rock am Ring 2027 – the songs to know",
        "",
        f"4–6 June 2027, Nürburgring · {len(lineup)} bands · {total} hits + {total_deep} fan favourites · as of 5 December 2026",
        "",
        "Tap a song to open it in Spotify (works with a free account). To get all of them into one "
        "playlist at once, see [the README](README.md#turn-the-list-into-a-spotify-playlist).",
        "",
        "Songs are listed best-known first. For the smaller and newer bands the order is approximate.",
        "",
        "**🤘 Fan favourites** are songs for die-hard fans: album tracks, old songs and live staples that are not "
        "among the band's most-streamed songs, but that the crowd will know when they play them. Newer bands have "
        "no fan favourites yet, because their catalogue is still small.",
    ]
    def anchor(band):
        return "#" + re.sub(r"[^a-z0-9 _-]", "", band.lower()).replace(" ", "-")

    tags = {}
    for r in lineup:
        for t in r["genres"].split("; "):
            tags.setdefault(t, []).append(r["band"])
    out += ["", "## Bands by genre", "",
            "Bands can have more than one tag. Tap a band to jump to its songs.", ""]
    for t in sorted(tags, key=lambda t: (-len(tags[t]), t)):
        out.append(f"- **{t}** ({len(tags[t])}): " + ", ".join(f"[{b}]({anchor(b)})" for b in tags[t]))

    for title, test in groups:
        out += ["", f"## {title}"]
        for r in filter(test, lineup):
            note = f" ({r['note']})" if r["note"] else ""
            genres = " · ".join(r["genres"].split("; "))
            out += ["", f"### {r['band']}", "", f"*{genres}* – {r['style']}{note}", ""]
            for i, s in enumerate(songs.get(r["band"], []), 1):
                out.append(f"{i}. {link(r['band'], s)}")
            if r["band"] in deep:
                out += ["", "🤘 Fan favourites: " + " · ".join(link(r["band"], s) for s in deep[r["band"]])]
    with open(os.path.join(HERE, "SONGS.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    with open(os.path.join(HERE, "playlist.txt"), "w", encoding="utf-8") as f:
        for r in lineup:
            for s in songs.get(r["band"], []):
                f.write(f"{r['band']} - {s}\n")
    with open(os.path.join(HERE, "playlist-fan-favourites.txt"), "w", encoding="utf-8") as f:
        for r in lineup:
            for s in deep.get(r["band"], []):
                f.write(f"{r['band']} - {s}\n")
    print(f"Wrote SONGS.md, playlist.txt ({total} songs) and playlist-fan-favourites.txt ({total_deep} songs).")


if __name__ == "__main__":
    main()
