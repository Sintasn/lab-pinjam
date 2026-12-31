"""Pintu masuk Vercel Function: memakai ulang back-end LabPinjam."""
import sys
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _backend import H

class handler(H):
    def route(self, method):
        # vercel.json mengirim /api/xxx sebagai /api/index?path=xxx
        url = urlsplit(self.path)
        path = parse_qs(url.query).get("path", [""])[0]
        self.path = "/api/" + path if path else url.path
        super().route(method)
