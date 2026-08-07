#!/usr/bin/env python3
"""
preview.py — browse this repository the way GitHub renders it, locally.

    python preview.py                 # serve this repo on http://127.0.0.1:8899
    python preview.py --port 9000
    python preview.py --no-open       # don't launch a browser

Gives you a sidebar of every markdown file grouped by track, GitHub-flavoured dark
styling, mermaid diagram rendering, syntax highlighting, and working challenge-to-
challenge navigation — so you can check the whole thing reads properly before pushing.

Standard library only. Nothing to install.
"""

from __future__ import annotations

import argparse
import html
import http.server
import json
import pathlib
import socketserver
import threading
import urllib.parse
import webbrowser

ROOT = pathlib.Path(__file__).resolve().parent

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>{title}</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/github-markdown-css/5.5.1/github-markdown-dark.min.css">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/github-dark.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/marked/12.0.0/marked.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"></script>
<script type="module">
  import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
  window.__mermaid = mermaid;
  mermaid.initialize({{ startOnLoad: false, theme: 'dark' }});
</script>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin:0; display:flex; height:100vh; font-family:-apple-system,Segoe UI,sans-serif;
         background:#0d1117; color:#c9d1d9; }}
  #side {{ width:350px; min-width:350px; overflow:auto; border-right:1px solid #30363d;
           background:#010409; padding:14px 0; }}
  #side h2 {{ font-size:11px; text-transform:uppercase; letter-spacing:.09em; color:#7d8590;
              margin:18px 16px 6px; }}
  #side a {{ display:block; padding:5px 16px 5px 22px; color:#c9d1d9; text-decoration:none;
             font-size:13px; border-left:2px solid transparent; }}
  #side a:hover {{ background:#161b22; }}
  #side a.active {{ background:#161b22; border-left-color:#2f81f7; color:#79c0ff; }}
  #side .brand {{ padding:8px 16px 16px; border-bottom:1px solid #21262d; margin-bottom:8px; }}
  #side .brand b {{ display:block; font-size:14px; color:#e6edf3; }}
  #side .brand span {{ font-size:11px; color:#7d8590; }}
  #main {{ flex:1; overflow:auto; padding:32px 48px 120px; }}
  .markdown-body {{ max-width:1040px; background:transparent; }}
  .markdown-body img {{ max-width:100%; }}
  .mermaid {{ background:#161b22; padding:16px; border-radius:6px; margin:16px 0; }}
  .mermaid svg {{ max-width:100%; height:auto; }}
  .mermaid svg, .mermaid svg * {{ line-height:normal; }}
  .mermaid foreignObject div {{ line-height:1.3 !important; white-space:normal !important; }}
  #path {{ font-size:12px; color:#7d8590; margin-bottom:16px; font-family:ui-monospace,monospace; }}
</style></head>
<body>
<div id="side">
  <div class="brand"><b>{repo}</b><span>local preview &middot; not GitHub</span></div>
  {nav}
</div>
<div id="main"><div id="path"></div><article class="markdown-body" id="content">loading&hellip;</article></div>
<script>
const files = {files};
function pick(p) {{
  document.querySelectorAll('#side a').forEach(a => a.classList.toggle('active', a.dataset.p === p));
  document.getElementById('path').textContent = p;
  fetch('/raw?p=' + encodeURIComponent(p)).then(r => r.text()).then(md => {{
    marked.setOptions({{ gfm:true, breaks:false }});
    const blocks = [];
    md = md.replace(/```mermaid\\n([\\s\\S]*?)```/g, (m, code) => {{
      blocks.push(code); return `<div class="mermaid-ph" data-i="${{blocks.length-1}}"></div>`;
    }});
    document.getElementById('content').innerHTML = marked.parse(md);
    document.querySelectorAll('.mermaid-ph').forEach(async (el) => {{
      const code = blocks[el.dataset.i];
      try {{
        const {{ svg }} = await window.__mermaid.render('m'+Math.random().toString(36).slice(2), code);
        el.innerHTML = svg; el.className = 'mermaid';
      }} catch (e) {{ el.innerHTML = '<pre style="color:#f85149">mermaid error: '+e.message+'</pre>'; }}
    }});
    document.querySelectorAll('pre code').forEach(b => hljs.highlightElement(b));
    // rewrite relative image sources so they load from the server
    const dir = p.split('/').slice(0,-1);
    document.querySelectorAll('#content img').forEach(img => {{
      const src = img.getAttribute('src') || '';
      if (src.startsWith('http') || src.startsWith('data:')) return;
      const base = dir.slice();
      decodeURIComponent(src).split('/').forEach(seg => {{
        if (seg === '..') base.pop(); else if (seg !== '.') base.push(seg);
      }});
      img.src = '/' + base.map(encodeURIComponent).join('/');
    }});
    document.querySelectorAll('#content a').forEach(a => {{
      const href = a.getAttribute('href') || '';
      if (href.startsWith('http') || href.startsWith('#')) {{ a.target='_blank'; return; }}
      a.onclick = ev => {{
        ev.preventDefault();
        const base = p.split('/').slice(0,-1);
        decodeURIComponent(href).split('/').forEach(seg => {{
          if (seg === '..') base.pop(); else if (seg !== '.') base.push(seg);
        }});
        const target = base.join('/').split('#')[0];
        if (files.includes(target)) pick(target);
        else window.open('/' + target.split('/').map(encodeURIComponent).join('/'), '_blank');
      }};
    }});
    document.getElementById('main').scrollTop = 0;
  }});
}}
document.querySelectorAll('#side a').forEach(a => a.onclick = e => {{ e.preventDefault(); pick(a.dataset.p); }});
pick('README.md');
</script></body></html>"""


def collect() -> list[str]:
    out = [
        str(p.relative_to(ROOT)).replace("\\", "/")
        for p in ROOT.rglob("*.md")
        if ".git" not in p.parts
    ]
    order = {"README.md": 0, "ARCHITECTURE.md": 1, "DATA.md": 2,
             "COSTS.md": 3, "Prerequisites.md": 4}
    return sorted(out, key=lambda s: (order.get(s, 3), s))


def nav_html(files: list[str]) -> str:
    groups: dict[str, list[str]] = {}
    for f in files:
        parts = f.split("/")
        groups.setdefault("Root" if len(parts) == 1 else parts[0], []).append(f)
    preferred = ["Root", "01-Data_Platform", "02-Data_Agent", "03-Agent_Platform"]
    order = preferred + [g for g in sorted(groups) if g not in preferred]
    chunks = []
    for g in order:
        if g not in groups:
            continue
        chunks.append(f"<h2>{html.escape(g)}</h2>")
        for f in groups[g]:
            label = f.split("/")[-1] if g == "Root" else " / ".join(f.split("/")[1:])
            chunks.append(f'<a href="#" data-p="{html.escape(f)}">{html.escape(label)}</a>')
    return "\n".join(chunks)


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/raw":
            rel = urllib.parse.parse_qs(parsed.query).get("p", [""])[0]
            target = (ROOT / rel).resolve()
            if not str(target).startswith(str(ROOT)) or not target.exists():
                self.send_error(404)
                return
            body = target.read_text(encoding="utf-8").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path in ("/", "/index.html"):
            files = collect()
            page = PAGE.format(
                title=ROOT.name, repo=html.escape(ROOT.name),
                nav=nav_html(files), files=json.dumps(files),
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            return
        return super().do_GET()

    def translate_path(self, path):
        rel = urllib.parse.unquote(urllib.parse.urlparse(path).path).lstrip("/")
        return str((ROOT / rel).resolve())


class ThreadedServer(socketserver.ThreadingTCPServer):
    """Threaded on purpose: a single-threaded server blocks while the browser is
    still fetching an asset, which looks exactly like a hang."""

    allow_reuse_address = True
    daemon_threads = True


def main() -> None:
    ap = argparse.ArgumentParser(description="Preview this repo as rendered markdown.")
    ap.add_argument("--port", type=int, default=8899)
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()

    url = f"http://127.0.0.1:{args.port}"
    files = collect()
    print(f"  {ROOT.name}")
    print(f"  {len(files)} markdown files")
    print(f"\n  {url}\n")
    print("  Ctrl-C to stop")

    if not args.no_open:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    with ThreadedServer(("127.0.0.1", args.port), Handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n  stopped")


if __name__ == "__main__":
    main()
