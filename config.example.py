IPT_COOKIE = "uid=YOUR_UID; pass=YOUR_PASS_HASH"
IPT_SEARCH = "https://iptorrents.com/t"
IPT_BASE = "https://iptorrents.com"
IPT_TV_CATS = [22, 99, 65]

PIN = "1234"

DOWNLOAD_DIR = "/path/to/movies"
TV_DOWNLOAD_DIR = "/path/to/tv"
MUSIC_DOWNLOAD_DIR = "/path/to/music"

# Movies, 1.2 to 8 GB. This TV is a Hisense 75U6SF, and the file is streamed from this box.
# A 1080p H.265 movie is often under 2 GB, and the old 2 GB floor hid those.
# Over 8 GB is a large Blu-ray or a remux, and that stalls the stream.
SIZE_MIN = 1_200_000_000
SIZE_MAX = 8_000_000_000
# TV, 150 MB to 40 GB. A half-hour 1080p H.265 episode can sit near 300 MB.
# 40 GB still fits a 1080p season and leaves out a remux season.
TV_SIZE_MIN = 150_000_000
TV_SIZE_MAX = 40_000_000_000

ORPHEUS_API_KEY = "YOUR_ORPHEUS_API_KEY"
ORPHEUS_PASS = "YOUR_ORPHEUS_PASSKEY"
ORPHEUS_SEARCH = "https://orpheus.network/ajax.php"
ORPHEUS_DL = "https://orpheus.network/torrents.php"
ORPHEUS_USETOKEN = 0
