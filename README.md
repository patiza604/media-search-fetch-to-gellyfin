# media-search-fetch-to-jellyfin

A self-hosted web app to search and download movies, TV shows, and music directly to your media server via rTorrent.

## Features

- Search movies and TV shows via IPTorrents
- Search music via Orpheus Network
- Send torrents directly to rTorrent with a target download directory
- PIN-protected access
- Clean dark UI designed for Fire TV / remote navigation

## Setup

**1. Clone and install dependencies**
```bash
git clone https://github.com/patiza604/media-search-fetch-to-gellyfin.git
cd media-search-fetch-to-gellyfin
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**2. Configure**
```bash
cp config.example.py config.py
```
Edit `config.py` with your credentials and paths.

**3. Run**
```bash
./start.sh
```

The app runs on port `8090`.

## Requirements

- Python 3.10+
- rTorrent with UNIX socket enabled at `~/.rtorrent.socket`
- IPTorrents account
- Orpheus Network account
