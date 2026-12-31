import json, os, secrets, hashlib
from datetime import date
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from dotenv import load_dotenv

# Config (12-factor): dibaca dari environment; .env hanya membantu saat development
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
APP_ENV = os.getenv("APP_ENV", "development")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "5000"))
CORS_ORIGIN = os.getenv("CORS_ORIGIN", "http://localhost:8000")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
if not ADMIN_EMAIL or not ADMIN_PASSWORD:
    raise SystemExit("ADMIN_EMAIL dan ADMIN_PASSWORD wajib diisi (lihat .env.example)")
if APP_ENV == "production" and ADMIN_PASSWORD == "admin123":
    raise SystemExit("Ganti ADMIN_PASSWORD sebelum dijalankan di production")

h = lambda p: hashlib.sha256(p.encode()).hexdigest()
DB = {  # data hardcoded (tanpa database)
 "mahasiswa": [{"nim":"1001","nama":"Andi","prodi":"Informatika"}],
 "alat": [{"id_alat":"A1","nama":"Arduino Uno","kategori":"Mikrokontroler","stok":10},
          {"id_alat":"A2","nama":"Router","kategori":"Jaringan","stok":5}],
 "peminjaman": []}
KEY = {"mahasiswa":"nim","alat":"id_alat","peminjaman":"id_pinjam"}
USERS = {ADMIN_EMAIL:{"pw":h(ADMIN_PASSWORD),"role":"admin","nim":None}}
TOKENS = {}
find = lambda t,v: next((x for x in DB[t] if str(x[KEY[t]])==str(v)),None)

def status(p):
    if p["tgl_dikembalikan"]: return "Kembali"
    return "Terlambat" if p["batas_kembali"] < date.today().isoformat() else "Dipinjam"

class H(BaseHTTPRequestHandler):
    def send(s, code, body=None):
        out = json.dumps(body if body is not None else {}).encode()
        s.send_response(code)
        for k,v in (("Content-Type","application/json"),("Access-Control-Allow-Origin",CORS_ORIGIN),
                    ("Access-Control-Allow-Headers","Content-Type, Authorization"),
                    ("Access-Control-Allow-Methods","GET, POST, PUT, DELETE, OPTIONS")):
            s.send_header(k,v)
        s.end_headers(); s.wfile.write(out)
    def do_OPTIONS(s): s.send(200)
    def do_GET(s): s.route("GET")
    def do_POST(s): s.route("POST")
    def do_PUT(s): s.route("PUT")
    def do_DELETE(s): s.route("DELETE")
    def route(s, m):
        try:
            n = int(s.headers.get("Content-Length") or 0)
            b = json.loads(s.rfile.read(n)) if n else {}
            s.handle_api(m, s.path.strip("/").split("/"), b)
        except (KeyError, ValueError, TypeError, AttributeError):
            s.send(400, {"error":"Data tidak valid"})
    def handle_api(s, m, p, b):
        if p == ["api","health"]: return s.send(200, {"ok":True})
        if m=="POST" and p==["api","register"]:
            if not all(b[k] for k in ("nim","nama","email","password")) or b["email"] in USERS:
                return s.send(400, {"error":"Data kosong atau email terpakai"})
            if find("mahasiswa", b["nim"]): return s.send(400, {"error":"NIM sudah terdaftar"})
            USERS[b["email"]] = {"pw":h(b["password"]),"role":"mahasiswa","nim":b["nim"]}
            DB["mahasiswa"].append({"nim":b["nim"],"nama":b["nama"],"prodi":b.get("prodi","-")})
            return s.send(201)
        if m=="POST" and p==["api","login"]:
            u = USERS.get(b["email"])
            if not u or u["pw"] != h(b["password"]): return s.send(401, {"error":"Email/password salah"})
            t = secrets.token_hex(16); TOKENS[t] = u
            return s.send(200, {"token":t,"role":u["role"],"nim":u["nim"]})
        u = TOKENS.get(s.headers.get("Authorization",""))
        if not u: return s.send(401, {"error":"Silakan login"})
        admin, t = u["role"]=="admin", p[1] if len(p)>1 else ""
        if t not in DB: return s.send(404, {"error":"Tidak ditemukan"})
        item = find(t, p[2]) if len(p)>2 else None
        if len(p)>2 and not item: return s.send(404, {"error":"Data tidak ada"})
        if m=="GET":
            if t=="mahasiswa" and not admin: return s.send(403)
            if t!="peminjaman": return s.send(200, DB[t])
            return s.send(200, [dict(x, status=status(x),
                nama=(find("mahasiswa",x["nim"]) or {}).get("nama","-"),
                alat=(find("alat",x["id_alat"]) or {}).get("nama","-"))
                for x in DB[t] if admin or x["nim"]==u["nim"]])
        if t=="peminjaman" and m=="POST" and len(p)==2:   # ajukan peminjaman
            nim = b["nim"] if admin else u["nim"]
            a, j = find("alat", b["id_alat"]), int(b["jumlah"])
            if not find("mahasiswa",nim) or not a or not 0 < j <= a["stok"]:
                return s.send(400, {"error":"Mahasiswa/alat/stok tidak valid"})
            start, due = date.fromisoformat(b["tgl_pinjam"]), date.fromisoformat(b["batas_kembali"])
            if due < start: return s.send(400, {"error":"Batas kembali salah"})
            a["stok"] -= j
            DB[t].append({"id_pinjam":secrets.token_hex(3),"nim":nim,"id_alat":a["id_alat"],"jumlah":j,
                "tgl_pinjam":b["tgl_pinjam"],"batas_kembali":b["batas_kembali"],"tgl_dikembalikan":None})
            return s.send(201)
        if not admin: return s.send(403, {"error":"Khusus admin"})
        if t=="peminjaman":
            if not item: return s.send(400)
            a, active = find("alat",item["id_alat"]), not item["tgl_dikembalikan"]
            if m=="PUT" and b.get("kembali"):              # pengembalian
                if not active: return s.send(400, {"error":"Sudah kembali"})
                item["tgl_dikembalikan"] = date.today().isoformat()
            elif m=="PUT":
                due = date.fromisoformat(b["batas_kembali"])
                if due < date.fromisoformat(item["tgl_pinjam"]): return s.send(400, {"error":"Batas kembali salah"})
                item["batas_kembali"] = due.isoformat()
                return s.send(200)
            elif m=="DELETE": DB[t].remove(item)
            else: return s.send(405)
            if a and active: a["stok"] += item["jumlah"]
            return s.send(200)
        fields = {"mahasiswa":["nim","nama","prodi"],"alat":["id_alat","nama","kategori","stok"]}[t]
        if m in ("POST","PUT"):
            d = {k:b[k] for k in fields}
            if t=="alat":
                d["stok"] = int(d["stok"])
                if d["stok"] < 0: return s.send(400)
            if m=="POST" and not item:
                if not d[KEY[t]] or find(t,d[KEY[t]]): return s.send(400, {"error":"ID kosong/sudah ada"})
                DB[t].append(d); return s.send(201)
            if m=="PUT" and item:
                d[KEY[t]] = item[KEY[t]]; item.update(d); return s.send(200)
        if m=="DELETE" and item:
            if any(x[KEY[t]]==item[KEY[t]] and not x["tgl_dikembalikan"] for x in DB["peminjaman"]):
                return s.send(400, {"error":"Masih ada peminjaman aktif"})
            DB[t].remove(item)
            if t=="mahasiswa":   # hapus juga akun dan sesi loginnya
                for email in [e for e,x in USERS.items() if x["nim"]==item["nim"]]: del USERS[email]
                for tok in [k for k,x in TOKENS.items() if x["nim"]==item["nim"]]: del TOKENS[tok]
            return s.send(200)
        s.send(405)

if __name__ == "__main__":
    print(f"LabPinjam API [{APP_ENV}] di {HOST}:{PORT}", flush=True)
    ThreadingHTTPServer((HOST,PORT), H).serve_forever()
