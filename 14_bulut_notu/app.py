"""Bulut Notu Servisi — Flask + SQLite + Fernet şifreleme.
Notlar AES (Fernet) ile şifreli saklanır. Ana parola ile açılır. Etiketleme + arama.
"""
import os
import sqlite3, os, base64
from flask import Flask, request, redirect, url_for, render_template_string, session, flash
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "notes-demo")
DB = os.path.join(os.path.dirname(__file__), "notes.db")
SALT_FILE = os.path.join(os.path.dirname(__file__), ".salt")
CHECK = b"unlock-ok"


def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c


def init():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS notes(
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, body BLOB,
            tags TEXT, created TEXT DEFAULT (datetime('now')))""")
        c.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v BLOB)")
    if not os.path.exists(SALT_FILE):
        with open(SALT_FILE, "wb") as f:
            f.write(os.urandom(16))


def salt():
    with open(SALT_FILE, "rb") as f:
        return f.read()


def derive(password):
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt(), iterations=200_000)
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))


def fernet():
    key = session.get("key")
    return Fernet(key.encode()) if key else None


BASE = """<!doctype html><html lang=tr><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Bulut Notu</title><style>
body{font-family:system-ui,sans-serif;max-width:760px;margin:0 auto;padding:1rem;background:#0f172a;color:#e2e8f0}
h1{color:#38bdf8}a{color:#38bdf8;text-decoration:none}
input,textarea{width:100%;padding:.6rem;border:1px solid #334155;border-radius:8px;background:#1e293b;color:#e2e8f0;font:inherit;margin:.3rem 0}
button{background:#0ea5e9;color:#fff;border:0;padding:.55rem 1.1rem;border-radius:8px;cursor:pointer}
.note{background:#1e293b;border-radius:10px;padding:1rem;margin:.6rem 0}
.tag{display:inline-block;background:#0c4a6e;color:#7dd3fc;padding:.1rem .5rem;border-radius:99px;font-size:.78rem;margin:.1rem}
.flash{background:#7f1d1d;padding:.6rem;border-radius:6px;margin:.5rem 0}
.lock{max-width:340px;margin:4rem auto;text-align:center;background:#1e293b;padding:2rem;border-radius:14px}</style></head><body>
<h1>🔐 Bulut Notu</h1>
{% with m=get_flashed_messages() %}{% for x in m %}<div class=flash>{{x}}</div>{% endfor %}{% endwith %}
{{body|safe}}</body></html>"""


@app.route("/unlock", methods=["GET", "POST"])
def unlock():
    with db() as c:
        row = c.execute("SELECT v FROM meta WHERE k='check'").fetchone()
    if request.method == "POST":
        pw = request.form["password"]
        key = derive(pw)
        f = Fernet(key)
        if row is None:  # ilk kurulum: parolayı ayarla
            with db() as c:
                c.execute("INSERT INTO meta(k,v) VALUES('check',?)", (f.encrypt(CHECK),))
            session["key"] = key.decode()
            return redirect(url_for("index"))
        try:
            if f.decrypt(row["v"]) == CHECK:
                session["key"] = key.decode()
                return redirect(url_for("index"))
        except InvalidToken:
            pass
        flash("Yanlış parola.")
    new = row is None
    body = f"""<div class=lock><p>{'Bir ana parola belirle (notlar bununla şifrelenir).' if new
              else 'Notlarını açmak için ana parolanı gir.'}</p>
    <form method=post><input type=password name=password placeholder="Ana parola" autofocus required>
    <button>{'Belirle' if new else 'Aç'}</button></form></div>"""
    return render_template_string(BASE, body=body)


@app.route("/")
def index():
    if "key" not in session:
        return redirect(url_for("unlock"))
    f = fernet()
    q = request.args.get("q", "").strip().lower()
    tag = request.args.get("tag", "")
    with db() as c:
        rows = c.execute("SELECT * FROM notes ORDER BY created DESC").fetchall()
        alltags = set()
    notes = []
    for r in rows:
        try:
            text = f.decrypt(r["body"]).decode()
        except InvalidToken:
            text = "[çözülemedi]"
        tags = [t.strip() for t in (r["tags"] or "").split(",") if t.strip()]
        alltags.update(tags)
        if tag and tag not in tags:
            continue
        if q and q not in r["title"].lower() and q not in text.lower() and q not in " ".join(tags).lower():
            continue
        notes.append((r["id"], r["title"], text, tags, r["created"]))
    tagbar = " ".join(f'· <a href="/?tag={t}">#{t}</a>' for t in sorted(alltags))
    body = f"""<form method=get style=display:flex;gap:.5rem>
    <input name=q placeholder="🔍 ara" value="{q}"><button>Ara</button></form>
    <p><a href="/">tümü</a> {tagbar} | <a href="/new">+ Yeni Not</a> · <a href="/lock">🔒 Kilitle</a></p>"""
    for nid, title, text, tags, created in notes:
        tg = "".join(f'<span class=tag>#{t}</span>' for t in tags)
        body += f"""<div class=note><b>{title}</b> <small>{created}</small><br>
        <div style="white-space:pre-wrap;margin:.4rem 0">{text}</div>{tg}
        <div><a href="/del/{nid}">sil</a></div></div>"""
    if not notes:
        body += "<p>Not yok.</p>"
    return render_template_string(BASE, body=body)


@app.route("/new", methods=["GET", "POST"])
def new():
    if "key" not in session:
        return redirect(url_for("unlock"))
    if request.method == "POST":
        f = fernet()
        d = request.form
        with db() as c:
            c.execute("INSERT INTO notes(title,body,tags) VALUES(?,?,?)",
                      (d["title"], f.encrypt(d["body"].encode()), d["tags"]))
        return redirect(url_for("index"))
    body = """<h3>Yeni Not</h3><form method=post>
    <input name=title placeholder=Başlık required>
    <textarea name=body rows=8 placeholder="İçerik (şifreli saklanır)..."></textarea>
    <input name=tags placeholder="etiketler, virgülle"><button>Kaydet</button></form>"""
    return render_template_string(BASE, body=body)


@app.route("/del/<int:nid>")
def delete(nid):
    with db() as c:
        c.execute("DELETE FROM notes WHERE id=?", (nid,))
    return redirect(url_for("index"))


@app.route("/lock")
def lock():
    session.pop("key", None)
    return redirect(url_for("unlock"))



# --- hardened ---
@app.errorhandler(404)
def _err_404(e):
    return "404 - Sayfa bulunamadı", 404


@app.errorhandler(500)
def _err_500(e):
    return "500 - Sunucu hatası", 500


if __name__ == "__main__":
    init()
    port = int(os.environ.get("PORT", "5000"))
    host = os.environ.get("HOST", "127.0.0.1")
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug)
