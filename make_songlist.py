#!/usr/bin/env python3
"""Write SONGS.md (song list with Spotify links) and playlist.txt (Artist - Song) from data/."""

import csv
import os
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
    total = sum(len(v) for v in songs.values())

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
        f"4–6 June 2027, Nürburgring · {len(lineup)} bands · {total} songs · as of 5 December 2026",
        "",
        "Tap a song to open it in Spotify (works with a free account). To get all of them into one "
        "playlist at once, see [the README](README.md#turn-the-list-into-a-spotify-playlist).",
        "",
        "Songs are listed best-known first. For the smaller and newer bands the order is approximate.",
    ]
    for title, test in groups:
        out += ["", f"## {title}"]
        for r in filter(test, lineup):
            note = f" – *{r['note']}*" if r["note"] else ""
            out += ["", f"### {r['band']}{note}", ""]
            for i, s in enumerate(songs.get(r["band"], []), 1):
                q = urllib.parse.quote(f"{r['band']} {s}")
                out.append(f"{i}. [{s}](https://open.spotify.com/search/{q})")
    with open(os.path.join(HERE, "SONGS.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    with open(os.path.join(HERE, "playlist.txt"), "w", encoding="utf-8") as f:
        for r in lineup:
            for s in songs.get(r["band"], []):
                f.write(f"{r['band']} - {s}\n")
    print(f"Wrote SONGS.md and playlist.txt: {len(lineup)} bands, {total} songs.")


if __name__ == "__main__":
    main()
