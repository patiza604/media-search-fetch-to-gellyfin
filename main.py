import hashlib
import re
import uuid

import bencodepy
import httpx
from fastapi import FastAPI, HTTPException, Header
from fastapi.staticfiles import StaticFiles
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


def parse_results(html: str, size_min=SIZE_MIN, size_max=SIZE_MAX) -> list:
    m = re.search(r'<table id="torrents".*?</table>', html, re.DOTALL)
    if not m:
        return []
    rows = m.group().split('<tr>')[2:]  # skip header rows
    results = []
    for row in rows:
        tid = re.search(r'<a class="[^"]*hv[^"]*" href="/t/(\d+)">([^<]+)</a>', row)
        dl = re.search(r'href="(/download\.php/\d+/[^"]+\.torrent)"', row)
        sz = re.search(r'<td>([\d.]+\s*(?:GB|MB|TB))<td>', row)
        fc = re.search(r'href="/t/\d+/files"[^>]*>(\d+)<', row)
        sd = re.search(r'Go to files</div></a><td>(\d+)<td>', row)
        if not (tid and dl and sz):
            continue
        size_bytes = to_bytes(sz.group(1))
        if not (size_min <= size_bytes <= size_max):
            continue
        results.append({
            "id": tid.group(1),
            "title": tid.group(2),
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


def require_auth(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    token = authorization.split(" ", 1)[1]
    if token not in sessions:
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
def auth(body: AuthBody):
    if body.pin != PIN:
        raise HTTPException(status_code=401, detail="Wrong PIN")
    token = str(uuid.uuid4())
    sessions.add(token)
    return {"token": token}


@app.get("/api/search")
def search(q: str, authorization: str | None = Header(default=None)):
    token = require_auth(authorization)
    query = q.strip() + " 1080p"
    resp = httpx.get(IPT_SEARCH, params={"q": query},
                     headers={"Cookie": IPT_COOKIE}, follow_redirects=True,
                     timeout=20)
    results = parse_results(resp.text)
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
        results = parse_results(resp.text, size_min=TV_SIZE_MIN, size_max=TV_SIZE_MAX)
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
