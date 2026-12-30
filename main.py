import hashlib
import json
import os
import re
import secrets
import time
import uuid
from pathlib import Path

import bencodepy
import httpx
from fastapi import FastAPI, HTTPException, Header, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from rtorrent import load_torrent, get_progress
from config import (
    IPT_COOKIE, IPT_SEARCH, IPT_BASE, IPT_TV_CATS, PIN,
    DOWNLOAD_DIR, TV_DOWNLOAD_DIR, MUSIC_DOWNLOAD_DIR,
    SIZE_MIN, SIZE_MAX, TV_SIZE_MIN, TV_SIZE_MAX,
    ORPHEUS_API_KEY, ORPHEUS_PASS, ORPHEUS_SEARCH, ORPHEUS_DL, ORPHEUS_USETOKEN,
)

sessions: set[str] = set()
search_cache: dict[str, list] = {}
tv_cache: dict[str, list] = {}
music_cache: dict[str, list] = {}

app = FastAPI()
# The public proxy sandboxes the page (opaque origin), so its API calls are cross-origin. Auth is a bearer token; a long-lived device cookie (SameSite=None; Secure) lets a device skip the PIN after the first time.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def no_cache_pages(request: Request, call_next):
    # pages and scripts are re-checked on every load, so edits reach TVs and phones at once
    resp = await call_next(request)
    if not request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


def to_bytes(s: str) -> int:
    m = re.search(r'[\d.]+', s)
    if not m:
        return 0
    n = float(m.group())
    if 'TB' in s:
        return int(n * 1_000_000_000_000)
    if 'GB' in s:
        return int(n * 1_000_000_000)
    if 'MB' in s:
        return int(n * 1_000_000)
    return 0


def format_size(n: int) -> str:
    if n >= 1_000_000_000_000:
        return f"{n/1e12:.1f} TB"
    if n >= 1_000_000_000:
        return f"{n/1e9:.1f} GB"
    if n >= 1_000_000:
        return f"{n/1e6:.0f} MB"
    return f"{n/1e3:.0f} KB"


def tv_match_key(item: dict, kind: str, index: int) -> tuple:
    """Sort key for the Hisense 75U6SF. Lower comes first.

    H.265 comes before H.264. Within the same picture, AAC or Dolby
    Digital (AC3 / DD+) comes first, then an unlabeled track, then
    Opus, and DTS or TrueHD goes last because those still get transcoded.
    1080p comes first, then 4K, then 720p. A movie prefers about 4 GB
    for H.265 and about 7 GB for H.264. Nothing is added or dropped.
    """
    t = (item.get("title") or "").lower()

    if re.search(r"(?:x265|h\.?\s*265|hevc)", t):
        video = 0
    elif re.search(r"(?:x264|h\.?\s*264|\bavc\b)", t):
        video = 1
    else:
        video = 2

    if re.search(r"\b1080[pi]\b", t):
        res = 0
    elif re.search(r"\b(?:2160p|uhd|4k)\b", t):
        res = 1
    elif re.search(r"\b720p\b", t):
        res = 2
    else:
        res = 1

    has_good = re.search(
        r"(?:\baac|e-?ac-?3|\bac-?3\b|\bddp|dd\+|dolby\s*digital|\bdd\s*\d|\bdd\b)",
        t,
    )
    has_opus = bool(re.search(r"\bopus\b", t))
    has_bad = bool(re.search(r"(?:\bdts(?:-hd)?\b|true-?hd)", t))
    if re.search(r"\bremux\b", t) and not has_good:
        has_bad = True
    if has_good and not has_bad:
        audio = 0
    elif has_bad:
        audio = 3
    elif has_opus:
        audio = 2
    else:
        audio = 1

    size = item.get("size_bytes") or 0
    if kind == "movie":
        if video == 0:
            ideal = 4_000_000_000
        elif video == 1:
            ideal = 7_000_000_000
        else:
            ideal = 5_000_000_000
        size_rank = abs(size - ideal)
    else:
        size_rank = 0

    seeders = item.get("seeders") or 0
    return (video, audio, res, size_rank, -seeders, index)


def order_for_tv(results: list, kind: str) -> list:
    ranked = sorted(enumerate(results), key=lambda pair: tv_match_key(pair[1], kind, pair[0]))
    return [item for _, item in ranked]


def parse_results(html: str, size_min=SIZE_MIN, size_max=SIZE_MAX) -> list:
    m = re.search(r'<table id="torrents".*?</table>', html, re.DOTALL)
    if not m:
        return []
    rows = m.group().split('<tr>')[2:]  # skip header rows
    results = []
    for row in rows:
        # IPTorrents used to put the release name as plain text in the title
        # link. As of 25 Dec 2026 the name is split across n-t and n-r spans,
        # size sits in td.n-csz, and seeders sit in td.n-cse.
        tid = re.search(
            r'<a class="[^"]*hv[^"]*" href="/t/(\d+)">'
            r'(?:<span class="n-t">([^<]+)</span>\s*<span class="n-r">([^<]*)</span>|([^<]+))'
            r'</a>',
            row,
        )
        dl = re.search(r'href="(/download\.php/\d+/[^"]+\.torrent)"', row)
        sz = re.search(r'<td class="n-csz">([\d.]+\s*(?:GB|MB|TB))<', row) or re.search(
            r'<td>([\d.]+\s*(?:GB|MB|TB))<td>', row
        )
        fc = re.search(r'href="/t/\d+/files"[^>]*>(\d+)<', row)
        sd = re.search(r'<td class="n-cse">(\d+)<', row) or re.search(
            r'Go to files</div></a><td>(\d+)<td>', row
        )
        if not (tid and dl and sz):
            continue
        title = ((tid.group(2) or "") + (tid.group(3) or "")).strip() or (tid.group(4) or "")
        size_bytes = to_bytes(sz.group(1))
        if not (size_min <= size_bytes <= size_max):
            continue
        results.append({
            "id": tid.group(1),
            "title": title,
            "size_str": sz.group(1).strip(),
            "size_bytes": size_bytes,
            "files": int(fc.group(1)) if fc else 0,
            "seeders": int(sd.group(1)) if sd else 0,
            "dl_url": dl.group(1),
        })
    return results


def parse_orpheus(data: dict) -> list:
    results = []
    for group in data.get("response", {}).get("results", []):
        artist = group.get("artist", "")
        album = group.get("groupName", "")
        year = group.get("groupYear", "")
        for t in group.get("torrents", []):
            tid = t.get("torrentId")
            fmt = t.get("format", "")
            enc = t.get("encoding", "")
            media = t.get("media", "")
            size = t.get("size", 0)
            title = f"{artist} — {album} ({year}) [{fmt} {enc} {media}]".strip()
            results.append({
                "id": str(tid),
                "title": title,
                "size_str": format_size(size),
                "size_bytes": size,
                "format": fmt,
                "encoding": enc,
                "media": media,
                "seeders": t.get("seeders", 0),
                "files": t.get("fileCount", 0),
            })
    return results


# 2026-12-26: PIN once per device. After a correct PIN the server hands the device a long-lived random token, stored in a cookie
# (`movies_dev`) and in devices.json (mode 600), so later visits from that device skip the PIN. The provider's public proxy sandboxes
# the page, so the page cannot use localStorage; the cookie is set/read by the API (CORS with credentials, SameSite=None; Secure).
# To forget every device: delete devices.json and restart. REQUIRE_PIN = False lets everyone in without any PIN (not used now).
REQUIRE_PIN = True
DEVICE_COOKIE = "movies_dev"
DEVICE_MAX_AGE = 60 * 60 * 24 * 365
DEVICES_FILE = Path(__file__).with_name("devices.json")


def _load_devices() -> set[str]:
    try:
        return set(json.loads(DEVICES_FILE.read_text()))
    except Exception:
        return set()


def _save_devices() -> None:
    tmp = DEVICES_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(sorted(devices)))
    os.chmod(tmp, 0o600)
    tmp.replace(DEVICES_FILE)


devices: set[str] = _load_devices()
fails: dict[str, list[float]] = {}   # client ip -> recent wrong-PIN times


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?"))


def require_auth(authorization: str | None) -> str:
    if not REQUIRE_PIN:
        if authorization and authorization.startswith("Bearer ") and authorization[7:].strip():
            return authorization[7:].strip()[:64]
        return "anon"
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    token = authorization.split(" ", 1)[1]
    if token not in sessions and token not in devices:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return token


class AuthBody(BaseModel):
    pin: str


class DownloadBody(BaseModel):
    torrent_id: str


class TvDownloadBody(BaseModel):
    torrent_id: str


class MusicDownloadBody(BaseModel):
    torrent_id: str


@app.post("/api/auth")
def auth(body: AuthBody, request: Request, response: Response):
    ip = _client_ip(request)
    now = time.time()
    recent = [t for t in fails.get(ip, []) if now - t < 900]
    if len(recent) >= 8:
        raise HTTPException(status_code=429, detail="Too many wrong PINs, try again in 15 minutes")
    if not secrets.compare_digest(body.pin, PIN):
        recent.append(now)
        fails[ip] = recent
        raise HTTPException(status_code=401, detail="Wrong PIN")
    fails.pop(ip, None)
    token = secrets.token_urlsafe(32)
    devices.add(token)
    _save_devices()
    response.set_cookie(DEVICE_COOKIE, token, max_age=DEVICE_MAX_AGE, secure=True, httponly=True, samesite="none", path=None)  # no Path: the provider proxy rewrites Path=/ to /movies/, which then never matches; the browser default (/public-pat604/movies/api) does
    return {"token": token}


@app.get("/api/me")
def me(request: Request):
    token = request.cookies.get(DEVICE_COOKIE)
    if token and token in devices:
        return {"token": token}
    raise HTTPException(status_code=401, detail="Unknown device")


@app.get("/api/search")
def search(q: str, authorization: str | None = Header(default=None)):
    token = require_auth(authorization)
    query = q.strip() + " 1080p"
    resp = httpx.get(IPT_SEARCH, params={"q": query},
                     headers={"Cookie": IPT_COOKIE}, follow_redirects=True,
                     timeout=20)
    results = order_for_tv(parse_results(resp.text), "movie")
    search_cache[token] = results
    return [{"id": r["id"], "title": r["title"], "size_str": r["size_str"],
             "size_bytes": r["size_bytes"], "files": r["files"],
             "seeders": r["seeders"]} for r in results]


@app.get("/api/tv/search")
def tv_search(q: str, authorization: str | None = Header(default=None)):
    token = require_auth(authorization)
    try:
        params = [("q", q.strip() + " 1080p")] + [("cat[]", c) for c in IPT_TV_CATS]
        resp = httpx.get(IPT_SEARCH, params=params,
                         headers={"Cookie": IPT_COOKIE}, follow_redirects=True, timeout=20)
        results = order_for_tv(
            parse_results(resp.text, size_min=TV_SIZE_MIN, size_max=TV_SIZE_MAX),
            "tv",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    tv_cache[token] = results
    return [{"id": r["id"], "title": r["title"], "size_str": r["size_str"],
             "size_bytes": r["size_bytes"], "files": r["files"],
             "seeders": r["seeders"]} for r in results]


@app.get("/api/music/search")
def music_search(q: str, authorization: str | None = Header(default=None)):
    token = require_auth(authorization)
    try:
        resp = httpx.get(ORPHEUS_SEARCH,
                         params={"action": "browse", "searchstr": q.strip()},
                         headers={"Authorization": f"token {ORPHEUS_API_KEY}"},
                         follow_redirects=True, timeout=20)
        data = resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Orpheus request failed: {e}")
    results = parse_orpheus(data)
    music_cache[token] = results
    return [{"id": r["id"], "title": r["title"], "size_str": r["size_str"],
             "size_bytes": r["size_bytes"], "files": r["files"],
             "seeders": r["seeders"]} for r in results]


@app.post("/api/download")
def download(body: DownloadBody, authorization: str | None = Header(default=None)):
    token = require_auth(authorization)
    cached = search_cache.get(token, [])
    entry = next((r for r in cached if r["id"] == body.torrent_id), None)
    if not entry:
        raise HTTPException(status_code=404, detail="Torrent not found in cache")
    resp = httpx.get(IPT_BASE + entry["dl_url"],
                     headers={"Cookie": IPT_COOKIE}, follow_redirects=True,
                     timeout=30)
    torrent_bytes = resp.content
    decoded = bencodepy.decode(torrent_bytes)
    info_bytes = bencodepy.encode(decoded[b"info"])
    infohash = hashlib.sha1(info_bytes).hexdigest().upper()
    load_torrent(torrent_bytes, DOWNLOAD_DIR)
    return {"ok": True, "infohash": infohash}


@app.post("/api/tv/download")
def tv_download(body: TvDownloadBody, authorization: str | None = Header(default=None)):
    token = require_auth(authorization)
    entry = next((r for r in tv_cache.get(token, []) if r["id"] == body.torrent_id), None)
    if not entry:
        raise HTTPException(status_code=404, detail="Torrent not found in cache")
    resp = httpx.get(IPT_BASE + entry["dl_url"],
                     headers={"Cookie": IPT_COOKIE}, follow_redirects=True, timeout=30)
    torrent_bytes = resp.content
    decoded = bencodepy.decode(torrent_bytes)
    info_bytes = bencodepy.encode(decoded[b"info"])
    infohash = hashlib.sha1(info_bytes).hexdigest().upper()
    load_torrent(torrent_bytes, TV_DOWNLOAD_DIR)
    return {"ok": True, "infohash": infohash}


@app.post("/api/music/download")
def music_download(body: MusicDownloadBody, authorization: str | None = Header(default=None)):
    token = require_auth(authorization)
    entry = next((r for r in music_cache.get(token, []) if r["id"] == body.torrent_id), None)
    if not entry:
        raise HTTPException(status_code=404, detail="Torrent not found in cache")
    resp = httpx.get(ORPHEUS_DL,
                     params={"action": "download", "id": body.torrent_id,
                             "torrent_pass": ORPHEUS_PASS, "usetoken": ORPHEUS_USETOKEN},
                     follow_redirects=True, timeout=30)
    torrent_bytes = resp.content
    decoded = bencodepy.decode(torrent_bytes)
    info_bytes = bencodepy.encode(decoded[b"info"])
    infohash = hashlib.sha1(info_bytes).hexdigest().upper()
    load_torrent(torrent_bytes, MUSIC_DOWNLOAD_DIR)
    return {"ok": True, "infohash": infohash}


@app.get("/api/status/{infohash}")
def status(infohash: str, authorization: str | None = Header(default=None)):
    require_auth(authorization)
    return get_progress(infohash)


app.mount("/", StaticFiles(directory="static", html=True), name="static")
