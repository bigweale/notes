#!/usr/bin/env python3
"""mdnotes: a tiny local web app for organizing thoughts in plain Markdown files.

Storage is just a folder of .md files (and subfolders). Point it at a folder
inside Google Drive for desktop, Dropbox, iCloud, or a git repo and you get
sync and backup for free.

Usage:
    python3 notes.py [NOTES_DIR] [--port 8765]

Needs only Python 3.8+ (no packages to install).
"""
import argparse
import json
import os
import re
import shutil
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
TRASH = ".trash"
IGNORED = {TRASH, ".git", ".obsidian", "node_modules"}
NOTES: Path = Path.cwd()


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def resolve(rel: str) -> Path:
    """Map a client path to a real path, refusing anything outside NOTES."""
    rel = (rel or "").replace("\\", "/").strip("/")
    p = (NOTES / rel).resolve()
    if p != NOTES and NOTES not in p.parents:
        raise ApiError(400, "Path is outside the notes folder")
    if any(part in IGNORED for part in Path(rel).parts):
        raise ApiError(400, "That folder is reserved")
    return p


def rel_of(p: Path) -> str:
    return p.relative_to(NOTES).as_posix()


def visible(p: Path) -> bool:
    return not p.name.startswith(".") and p.name not in IGNORED


def tree(folder: Path):
    items = []
    try:
        entries = sorted(folder.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))
    except OSError:
        return items
    for e in entries:
        if not visible(e):
            continue
        if e.is_dir():
            items.append({"type": "dir", "name": e.name, "path": rel_of(e), "children": tree(e)})
        elif e.suffix.lower() in (".md", ".markdown", ".txt"):
            items.append({"type": "file", "name": e.name, "path": rel_of(e),
                          "mtime": e.stat().st_mtime})
    return items


def all_notes():
    for root, dirs, files in os.walk(NOTES):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in IGNORED]
        for f in files:
            if f.lower().endswith((".md", ".markdown", ".txt")) and not f.startswith("."):
                yield Path(root) / f


def search(q: str, limit=100):
    q = q.strip().lower()
    if not q:
        return []
    terms = q.split()
    results = []
    for p in all_notes():
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        hay = (rel_of(p) + "\n" + text).lower()
        if all(t in hay for t in terms):
            idx = text.lower().find(terms[0])
            start = max(0, idx - 60)
            snippet = text[start:start + 180].replace("\n", " ") if idx >= 0 else text[:180].replace("\n", " ")
            score = sum(hay.count(t) for t in terms) + (10 if terms[0] in p.name.lower() else 0)
            results.append({"path": rel_of(p), "snippet": snippet, "score": score,
                            "mtime": p.stat().st_mtime})
    results.sort(key=lambda r: (-r["score"], -r["mtime"]))
    return results[:limit]


def backlinks(rel: str):
    stem = Path(rel).stem.lower()
    no_ext = rel.rsplit(".", 1)[0].lower()
    pat = re.compile(r"\[\[([^\]|#]+)")
    out = []
    for p in all_notes():
        if rel_of(p) == rel:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in pat.finditer(text):
            target = m.group(1).strip().lower()
            if target in (stem, no_ext):
                out.append(rel_of(p))
                break
    return sorted(out)


def recent(limit=15):
    notes = sorted(all_notes(), key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"path": rel_of(p), "mtime": p.stat().st_mtime} for p in notes[:limit]]


def unique(p: Path) -> Path:
    if not p.exists():
        return p
    stem, suf, i = p.stem, p.suffix, 2
    while (p.parent / f"{stem} {i}{suf}").exists():
        i += 1
    return p.parent / f"{stem} {i}{suf}"


class Handler(BaseHTTPRequestHandler):
    server_version = "mdnotes/1.0"

    def log_message(self, fmt, *args):  # quieter console
        if os.environ.get("MDNOTES_VERBOSE"):
            super().log_message(fmt, *args)

    # ---------- helpers ----------
    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def guard(self):
        # Block other websites from calling this local API (CSRF / DNS rebinding).
        host = (self.headers.get("Host") or "").split(":")[0]
        if host not in ("127.0.0.1", "localhost"):
            raise ApiError(403, "Bad host")
        if self.command != "GET":
            origin = self.headers.get("Origin")
            if origin and urlparse(origin).hostname not in ("127.0.0.1", "localhost"):
                raise ApiError(403, "Bad origin")
            if self.headers.get("X-Mdnotes") != "1":
                raise ApiError(403, "Missing header")

    def dispatch(self, fn):
        try:
            self.guard()
            fn()
        except ApiError as e:
            self.send_json({"error": str(e)}, e.status)
        except (OSError, ValueError) as e:
            self.send_json({"error": str(e)}, 500)

    # ---------- routes ----------
    def do_GET(self):
        self.dispatch(self._get)

    def do_POST(self):
        self.dispatch(self._post)

    def _get(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/api/tree":
            return self.send_json({"root": str(NOTES), "tree": tree(NOTES), "recent": recent()})
        if url.path == "/api/note":
            p = resolve(q.get("path", ""))
            if not p.is_file():
                raise ApiError(404, "Note not found")
            return self.send_json({"path": rel_of(p), "content": p.read_text(encoding="utf-8", errors="replace"),
                                   "mtime": p.stat().st_mtime, "backlinks": backlinks(rel_of(p))})
        if url.path == "/api/search":
            return self.send_json({"results": search(q.get("q", ""))})
        if url.path == "/api/resolve":
            # find a note by [[wiki link]] name
            name = q.get("name", "").strip().lower()
            for p in all_notes():
                r = rel_of(p).lower()
                if p.stem.lower() == name or r.rsplit(".", 1)[0] == name or r == name:
                    return self.send_json({"path": rel_of(p)})
            return self.send_json({"path": None})
        # static files
        name = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
        f = (STATIC_DIR / name).resolve()
        if STATIC_DIR not in f.parents or not f.is_file():
            raise ApiError(404, "Not found")
        ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript",
                 ".css": "text/css"}.get(f.suffix, "application/octet-stream")
        data = f.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _post(self):
        url = urlparse(self.path)
        b = self.body()
        if url.path == "/api/save":
            p = resolve(b["path"])
            if p.suffix.lower() not in (".md", ".markdown", ".txt"):
                raise ApiError(400, "Only .md, .markdown or .txt files")
            base = b.get("baseMtime")
            if p.exists() and base is not None and not b.get("force") and abs(p.stat().st_mtime - base) > 0.001:
                raise ApiError(409, "This note changed on disk (maybe synced from another device).")
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name("." + p.name + ".tmp")
            tmp.write_text(b.get("content", ""), encoding="utf-8")
            os.replace(tmp, p)
            return self.send_json({"path": rel_of(p), "mtime": p.stat().st_mtime})
        if url.path == "/api/new":
            folder = resolve(b.get("folder", ""))
            name = (b.get("name") or "Untitled").strip().replace("/", "-")
            if b.get("kind") == "dir":
                p = unique(folder / name)
                p.mkdir(parents=True)
                return self.send_json({"path": rel_of(p)})
            if not name.lower().endswith((".md", ".markdown", ".txt")):
                name += ".md"
            p = folder / name
            if b.get("openIfExists") and p.exists():
                return self.send_json({"path": rel_of(p)})
            p = unique(p)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(b.get("content", f"# {Path(name).stem}\n\n"), encoding="utf-8")
            return self.send_json({"path": rel_of(p)})
        if url.path == "/api/move":
            src, dst = resolve(b["from"]), resolve(b["to"])
            if not src.exists():
                raise ApiError(404, "Not found")
            if src.is_file() and not dst.suffix:
                dst = dst.with_suffix(src.suffix)
            if dst.exists():
                raise ApiError(409, "Something with that name already exists")
            if src.is_dir() and (dst == src or src in dst.parents):
                raise ApiError(400, "Can't move a folder into itself")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            return self.send_json({"path": rel_of(dst)})
        if url.path == "/api/delete":
            p = resolve(b["path"])
            if p == NOTES or not p.exists():
                raise ApiError(400, "Nothing to delete")
            trash = NOTES / TRASH / time.strftime("%Y%m%d-%H%M%S")
            target = trash / rel_of(p)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(target))
            return self.send_json({"trashed": rel_of(target)})
        raise ApiError(404, "Unknown endpoint")


def main():
    global NOTES
    ap = argparse.ArgumentParser(description="Markdown notes in a plain folder")
    ap.add_argument("notes_dir", nargs="?", default=os.environ.get("MDNOTES_DIR", "~/Notes"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("MDNOTES_PORT", 8765)))
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    NOTES = Path(a.notes_dir).expanduser().resolve()
    NOTES.mkdir(parents=True, exist_ok=True)
    if not any(all_notes()):
        (NOTES / "Inbox.md").write_text(
            "# Inbox\n\nDump raw thoughts here, then move them into topic notes.\n\n"
            "- Link notes with [[Note name]]\n- Press **Ctrl/Cmd+K** to search, **Ctrl/Cmd+S** to save\n"
            "- The **Today** button makes a dated journal note\n", encoding="utf-8")
    url = f"http://127.0.0.1:{a.port}/"
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"mdnotes: serving {NOTES}\n         open {url}  (Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    sys.exit(main())
