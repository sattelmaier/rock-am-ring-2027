# Rock am Ring 2027 – the hits to know

Rock am Ring 2027 takes place **4–6 June 2027 at the Nürburgring**. This repo holds the
announced line-up and the songs you should know from every band before you go:
**[SONGS.md](SONGS.md)** – 376 songs for 73 bands. Headliners get 10, the big names 5–6, and the
smaller bands up to 5. Each song links to Spotify.

Every band has **genre tags** and a one-line description of its sound, and SONGS.md starts with a
**bands-by-genre index**, so you can find the smaller bands that match your taste.

For die-hard fans there are also **91 fan favourites** for 34 bands: album tracks, old songs and live
staples that aren't among a band's most-streamed songs ([`playlist-fan-favourites.txt`](playlist-fan-favourites.txt)).

## The line-up (as of 5 December 2026)

75 acts were announced in three waves (15 Sep, 21 Oct and 13 Nov 2026). 73 of them are listed here.
Two names from the third wave were not in any source I could read. Wave **3?** means the act
appears in third-wave coverage but its wave is not confirmed. Check the
[official line-up](https://www.rock-am-ring.com/en) for the final list and the day split.

The full list of bands with their songs is in [SONGS.md](SONGS.md).

## Turn the list into a Spotify playlist

This works with a **free** Spotify account and needs no developer account:

1. Open [`playlist.txt`](playlist.txt) and copy everything. Each line is `Artist - Song`.
2. Go to a free playlist import site such as **TuneMyMusic** (tunemymusic.com) or **Soundiiz**.
   Choose **"Free text"** or **"Import from text"** as the source and paste the list.
3. Choose **Spotify** as the destination and log in. The site creates the playlist and shows any songs it
   couldn't match.

Do the same with [`playlist-fan-favourites.txt`](playlist-fan-favourites.txt) to get a second playlist with
the fan favourites, or paste both lists together for one big playlist.

This also works on the iPhone in Safari. If you'd rather add songs one by one, tap them in [SONGS.md](SONGS.md).

## Files

| File | What it is |
|---|---|
| `SONGS.md` | The song list, grouped by band, with Spotify links |
| `playlist.txt` | The hits as `Artist - Song` for import sites |
| `playlist-fan-favourites.txt` | The fan favourites in the same format |
| `data/lineup.tsv` | Bands, announcement wave, headliner yes/no, genre tags, style description |
| `data/hits.tsv` | Hits per band (`band<TAB>song`). Edit this, then run `python3 make_songlist.py` |
| `data/deepcuts.tsv` | Fan favourites per band, same format |
| `make_songlist.py` | Rebuilds `SONGS.md` and both playlist files from `data/` |
| `make_playlist.py` | Optional: builds the playlist through the Spotify API (Premium only) |

## Optional: build the playlist with a script (needs Spotify Premium)

You need a computer with Python 3 for this, plus a **Spotify Premium** account. Since February 2026,
Spotify only lets Premium users create personal API apps.

**1. Create a Spotify app (one time, about 2 minutes)**

1. Go to <https://developer.spotify.com/dashboard> and log in with your Spotify account.
2. Click **Create app**. Any name and description will do.
3. Under **Redirect URIs**, add exactly `http://127.0.0.1:8888/callback`.
4. Under **Which API/SDKs are you planning to use?**, tick **Web API**. Save.
5. Open the app's **Settings** and copy the **Client ID**. You do not need the client secret.

**2. Run the script**

```bash
git clone https://github.com/sattelmaier/rock-am-ring-2027.git
```

```bash
cd rock-am-ring-2027
```

```bash
python3 make_playlist.py --client-id PASTE_YOUR_CLIENT_ID
```

A browser window opens. Log in to Spotify and click **Agree**. The script then finds the songs and
creates a private playlist called **"Rock am Ring 2027 – Hits to know"**. It also writes
`report.md`, which lists every song it picked per band.

- `--dry-run` finds the songs without touching your playlists.
- After a new line-up wave, add the bands to `data/lineup.tsv` (and songs to `data/hits.tsv` if
  you like) and run the script again. It updates the same playlist instead of creating a new one.
- If a band name belongs to several artists on Spotify (Poppy, Currents, Leap, SPEED …), check
  `report.md`. If it picked the wrong one, copy the right artist ID from the band's Spotify link
  (`open.spotify.com/artist/<ID>`) into the `spotify_artist_id` column of `data/lineup.tsv`.

## Sources

- [Rock am Ring: first line-up wave, 15 Sep 2026](https://www.rock-am-ring.com/en/news/15-sep-26-first-major-line-up-announcement-for-2027)
- [Kerrang: Rock am Ring 2027 announcement](https://www.kerrang.com/rock-am-ring-and-rock-im-park-confirm-bring-me-the-horizon-faith-no-more-evanescence-and-more-for-2027)
- [Rock im Park: second wave, 21 Oct 2026](https://www.rock-im-park.com/en/news/21-oct-26-second-line-up-announcement-for-2027)
- [British Rock: list of the 24 second-wave acts](https://www.britishrock.cc/magazin-detail.php?theme=News&id=1685)
- [Rock am Ring: third wave, 13 Nov 2026](https://www.rock-am-ring.com/en/news/13-nov-26-dritte-line-up-welle-fuer-2027)
- [Chaoszine: third wave](https://chaoszine.net/rock-am-ring-and-rock-im-park-reveal-third-wave-of-bands/)
- [Impericon: third wave](https://www.impericon.com/blogs/magazine/rock-am-ring-2027-new-wave-of-bands-brings-erra-dayseeker-wage-war-and-many-more)
- Songs for the smaller bands: Shazam, iHeart, Soundcharts, Billboard chart peaks, Apple Music and band press coverage
