"""Een kleine pagina op je eigen computer om per scène beelden aan te vinken."""

import html
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from .project import Project
from .search import load_candidates, load_selection, save_selection

STYLE = """
body{font:15px/1.5 system-ui,sans-serif;background:#f4efe4;color:#1d1b17;margin:0;padding:24px 32px 96px}
h1{font:600 1.6rem Georgia,serif}h2{font:600 1.1rem Georgia,serif;margin:2em 0 .2em}
.txt{color:#4a4438;max-width:60em;margin:0 0 .8em}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:12px}
label{background:#fff;border:2px solid #ddd3bf;border-radius:8px;padding:6px;cursor:pointer;display:block}
label:has(input:checked){border-color:#8a6a2f;box-shadow:0 0 0 2px #8a6a2f}
img{width:100%;height:130px;object-fit:cover;border-radius:4px;background:#ddd}
.meta{font-size:12px;color:#6b6355;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.kind{font-size:11px;font-weight:600;color:#8a6a2f;text-transform:uppercase}
.bar{position:fixed;left:0;right:0;bottom:0;background:#1d1b17;padding:14px 32px;display:flex;gap:16px;align-items:center}
button{background:#8a6a2f;color:#fff;border:0;border-radius:6px;padding:10px 22px;font-size:15px;cursor:pointer}
.bar span{color:#f4efe4}
"""

SCRIPT = """
document.querySelector('button').onclick = async () => {
  const sel = {};
  document.querySelectorAll('section').forEach(s => {
    sel[s.dataset.scene] = [...s.querySelectorAll('input:checked')].map(i => i.value);
  });
  await fetch('save', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(sel)});
  document.querySelector('.bar span').textContent = 'Opgeslagen. Je kunt dit tabblad sluiten.';
};
"""


def build_page(p: Project) -> str:
    script = p.load_script()
    cands = load_candidates(p)
    chosen = load_selection(p)
    e = html.escape
    parts = [f"<!DOCTYPE html><html lang='nl'><meta charset='utf-8'><title>Tuby: beelden kiezen</title>"
             f"<style>{STYLE}</style><h1>{e(script.title)}</h1>"
             "<p class='txt'>Vink per scène één of meer beelden aan. Klik onderaan op Opslaan.</p>"]
    for i, scene in enumerate(script.scenes):
        parts.append(f"<section data-scene='{i}'><h2>Scène {i + 1}</h2><p class='txt'>{e(scene.text)}</p><div class='grid'>")
        for c in cands.get(i, []):
            checked = " checked" if c.id in chosen.get(i, []) else ""
            parts.append(
                f"<label><input type='checkbox' value='{e(c.id)}'{checked}> <span class='kind'>{c.kind}</span>"
                f"<img loading='lazy' src='{e(c.preview_url)}' alt=''>"
                f"<div class='meta' title='{e(c.title)}'>{e(c.title)}</div>"
                f"<div class='meta'>{e(c.source)} · {e(c.license)} · <a href='{e(c.page_url)}' target='_blank'>bron</a></div></label>")
        if not cands.get(i):
            parts.append("<p class='meta'>Geen beelden gevonden. Pas de zoektermen in script.md aan en draai <code>tuby zoek</code> opnieuw.</p>")
        parts.append("</div></section>")
    parts.append(f"<div class='bar'><button>Opslaan</button><span></span></div><script>{SCRIPT}</script></html>")
    return "".join(parts)


def serve_picker(p: Project, port: int = 8765, open_browser: bool = True,
                 on_ready: Callable[[str], None] | None = None) -> None:
    """Start de pagina en wacht tot je op Opslaan klikt."""
    done = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = build_page(p).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            save_selection(p, data)
            self.send_response(204)
            self.end_headers()
            done.set()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        if on_ready:
            on_ready(url)
        if open_browser:
            webbrowser.open(url)
        done.wait()
    finally:
        server.shutdown()
        server.server_close()
