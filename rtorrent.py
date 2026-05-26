import socket
import xmlrpc.client
import os

SOCKET_PATH = os.path.expanduser("~/.rtorrent.socket")


class SCGITransport(xmlrpc.client.Transport):
    def __init__(self, socket_path):
        super().__init__()
        self._socket_path = socket_path
        self.verbose = False

    def single_request(self, host, handler, request_body, verbose=False):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(60)
        s.connect(self._socket_path)
        env = (b'CONTENT_LENGTH\x00' + str(len(request_body)).encode()
               + b'\x00SCGI\x001\x00')
        s.sendall(str(len(env)).encode() + b':' + env + b',' + request_body)
        data = b''
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
        s.close()
        if b'\r\n\r\n' in data:
            data = data.split(b'\r\n\r\n', 1)[1]
        return self.parse_response(xmlrpc.client.BytesIO(data))


def get_client():
    transport = SCGITransport(SOCKET_PATH)
    return xmlrpc.client.ServerProxy("http://localhost/", transport=transport)


def load_torrent(torrent_bytes: bytes, download_dir: str) -> None:
    rt = get_client()
    rt.load.raw_start("", xmlrpc.client.Binary(torrent_bytes),
                      f"d.directory.set={download_dir}")


def get_progress(infohash: str) -> dict:
    rt = get_client()
    ih = infohash.upper()
    try:
        completed = rt.d.completed_bytes(ih)
        total = rt.d.size_bytes(ih)
        done = rt.d.complete(ih)
        pct = int(100 * completed / total) if total > 0 else 0
        return {"pct": pct, "completed_bytes": completed,
                "total_bytes": total, "done": bool(done)}
    except Exception:
        return {"pct": 0, "completed_bytes": 0, "total_bytes": 0, "done": False}
