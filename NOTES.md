# Movies app for the Hisense 75U6SF

Written 2026-12-06. Read this before changing the search order or the size filters.
A copy of the same facts is on the phone in the workspace file `DECISIONS.md`, under "Movie and TV download order".

## What this app is

- This directory, user service `movies-app.service`, port 8090.
- The Fire TV app in `~/movies-firetv` is a WebView of this site. A change to `main.py` changes both.
- Restart with `systemctl --user restart movies-app.service`. That forgets in-memory PIN sessions, so the app asks for the PIN again.
- Do not print `config.py`. It holds the tracker cookie, the PIN, and the music API key.
- `main.py.bak-tv-sort` is `main.py` from before the sort.

## The TV

Hisense 75U6SF, a 2026 75-inch U6, Fire TV. Fire OS 8.1.8.0, build RS8180/3749, Fire TV Home 7300157.1.

It plays H.265, including 10-bit. Audio that plays straight through is AAC or Dolby Digital (AC3, DD, DD+). DTS and TrueHD get converted on the server and the picture cuts off. Opus often will not play straight through either.

The file is streamed from this seed box, so a big file can stall even when the TV could play it. For a two-hour movie, about 4 GB of 1080p H.265, or about 8 GB of 1080p H.264. Turning the transcode bitrate down does not make the transcode cheaper. A stream set near 2 Mbps was still cutting off.

## Tracker listing HTML, 25 Dec 2026

IPTorrents changed the search table. The release name is now in `span.n-t` plus `span.n-r`, size is in `td.n-csz`, and seeders are in `td.n-cse`. The old parser looked for a plain title and bare `<td>` size cells, so every movie and TV search came back empty even though the tracker page still had rows. `parse_results` in `main.py` reads both the new markup and the old markup.

## What changed

`order_for_tv` in `main.py` reorders movie and TV results. It does not add or remove any. Music is not reordered.

Best first:

1. H.265, then H.264, then anything else.
2. Within that, AAC / AC3 / DD / DD+ first, then a track with no audio label, then Opus, then DTS / TrueHD / a remux that has none of the direct-play audio.
3. Then 1080p, then 4K, then 720p.
4. For movies, closer to about 4 GB (H.265) or about 7 GB (H.264) comes first, then more seeders.

The first version ranked Dolby audio above the picture type. On a Spa Weekend search the only H.265 then sat at the bottom. The picture type stays first.

## Filters that were already there

These are not on the screen. They are in `config.py` (and `config.example.py`) and in the search functions.

- Every movie and TV search adds the word `1080p`. 720p and 4K do not show. Leave that.
- Movies were 2 GB to 8 GB. The 2 GB floor hid the 1080p H.265 copies of Spa Weekend at about 1.4 to 1.8 GB. Movies are now 1.2 GB to 8 GB.
- The 8 GB ceiling stays. It hides a 15 GB Blu-ray and the 28 GB DTS-HD remuxes, which stall or get converted.
- TV was 300 MB to 40 GB. It is now 150 MB to 40 GB, so a short H.265 episode is not dropped. 40 GB still fits a 1080p season.
- TV search is limited to tracker categories 22, 99, and 65.
- Movie search is not limited to movies. An episode whose title matches can show under Movies. Spa Weekend also returned The Grand Tour and The Five Star Weekend.
- Only the first page of tracker results is read, and then the size window is applied.

## Spa Weekend, checked the same day

The 1080p page had 21 rows before the size window. Inside the old 2 to 8 GB window, the only H.265 was "Spa Weekend 2026 1080p WebRip Opus 5 1 x265-Lootera" at 2.24 GB, so it sorted last while Dolby ranked above the codec. With the codec first it is at the top, but Opus may still be converted. The one that plays straight through is "Spa Weekend 2026 1080p AMZN WEB-DL DD 5 1 H 264-playWEB" at 6.06 GB.

H.265 copies the old floor had hidden, now visible: about 1.42 to 1.79 GB, including a WEB-DL HEVC 5.1 and 10-bit WEBRips.

Still hidden on purpose: the 15.10 GB BluRay x264, and the 28 GB Blu-ray remux AVC DTS-HD MA.

## Fire TV app

The Android app, how to rebuild it and put it on a TV (adb), and the Projectivy setup are in `FIRETV.md` (2026-12-25). The web app here is shared by every TV; only the APK address (`APP_URL`) needs a rebuild.
