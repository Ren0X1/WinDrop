"""WinDrop - send photos, videos and files from an iPhone to a Windows PC over Wi-Fi.

Run it, scan the QR code with the iPhone camera, pick files, done.
"""
import argparse
import io
import json
import os
import re
import secrets
import socket
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import qrcode
import qrcode.image.svg

APP = "WinDrop"
VERSION = "1.0.0"
DEFAULT_DEST = os.path.join(os.path.expanduser("~"), "Pictures", APP)
DEST = DEFAULT_DEST
TOKEN = secrets.token_urlsafe(6)
PORTS = [8080, 8000, 8888, 9000, 0]
CHUNK = 1024 * 1024


def lan_ip():
    """IP of the interface used to reach the local network (no packet is sent)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.168.1.1", 1))
        ip = s.getsockname()[0]
        s.close()
        if not ip.startswith("127."):
            return ip
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127."):
                return ip
    except OSError:
        pass
    return "127.0.0.1"


def safe_name(name):
    """Strip folders and characters Windows doesn't allow in file names."""
    name = os.path.basename(name.replace("\\", "/")) or "file"
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .") or "file"
    return name[:180]


def unique_path(folder, name):
    """IMG_0001.JPG -> IMG_0001 (1).JPG if it already exists."""
    base, ext = os.path.splitext(name)
    path = os.path.join(folder, name)
    i = 1
    while os.path.exists(path):
        path = os.path.join(folder, f"{base} ({i}){ext}")
        i += 1
    return path


def qr_svg(text):
    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=12, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue()


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def log(msg):
    """Print without ever crashing on consoles that can't show emoji."""
    try:
        print(msg, flush=True)
    except (UnicodeEncodeError, OSError):
        try:
            print(msg.encode("ascii", "replace").decode(), flush=True)
        except OSError:
            pass


received = []  # (name, size, time)
lock = threading.Lock()


PHONE_HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0f172a"><title>WinDrop</title><style>
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,system-ui,sans-serif;background:#0f172a;color:#f1f5f9;
min-height:100vh;display:flex;flex-direction:column;align-items:center;padding:32px 20px}
h1{font-size:28px;margin:8px 0 4px}p.sub{color:#94a3b8;margin:0 0 28px;text-align:center}
label.big{display:flex;align-items:center;justify-content:center;width:100%;max-width:420px;height:150px;border-radius:28px;
background:linear-gradient(135deg,#2563eb,#7c3aed);font-size:24px;font-weight:700;color:#fff;cursor:pointer;
box-shadow:0 10px 30px rgba(37,99,235,.4)}label.big:active{transform:scale(.97)}
input{display:none}#st{margin-top:28px;width:100%;max-width:420px}
.bar{height:14px;background:#1e293b;border-radius:8px;overflow:hidden;margin:10px 0}
.bar div{height:100%;width:0;background:#22c55e;transition:width .2s}
.msg{font-size:18px;text-align:center}.ok{color:#22c55e;font-size:22px;font-weight:700}.err{color:#f87171}
ul{list-style:none;padding:0;margin:16px 0 0;font-size:14px;color:#94a3b8}li{padding:4px 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
</style></head><body>
<div style="font-size:56px">📲➡️💻</div><h1>Send to PC</h1>
<p class="sub">Photos, videos or any file</p>
<label class="big">Choose files<input id="f" type="file" multiple></label>
<div id="st"></div>
<script>
const key=new URLSearchParams(location.search).get('k')||'';
const st=document.getElementById('st'),f=document.getElementById('f');
const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
f.onchange=async()=>{
  const files=[...f.files]; if(!files.length)return;
  const total=files.reduce((a,b)=>a+b.size,0); const done=new Array(files.length).fill(0); let ok=0,bad=0;
  st.innerHTML='<div class="msg" id="m"></div><div class="bar"><div id="b"></div></div><ul id="l"></ul>';
  const m=document.getElementById('m'),b=document.getElementById('b'),l=document.getElementById('l');
  const upd=()=>{const s=done.reduce((a,c)=>a+c,0),p=total?Math.round(s/total*100):100;b.style.width=p+'%';
    m.textContent=`Sending ${ok+bad}/${files.length}… ${p}%`;};
  const fin=(file,i,g)=>{done[i]=file.size;g?ok++:bad++;l.insertAdjacentHTML('afterbegin',`<li>${g?'✅':'❌'} ${esc(file.name)}</li>`);upd();};
  const send=(file,i)=>new Promise(res=>{
    const x=new XMLHttpRequest();
    x.open('PUT','/upload?name='+encodeURIComponent(file.name)+'&t='+(file.lastModified||0));
    x.setRequestHeader('X-Key',key);
    x.upload.onprogress=e=>{done[i]=e.loaded;upd();};
    x.onload=()=>{fin(file,i,x.status==200);res();};
    x.onerror=()=>{fin(file,i,false);res();};
    x.send(file);});
  let next=0; const worker=async()=>{while(next<files.length){const i=next++;await send(files[i],i);}};
  upd(); await Promise.all([worker(),worker(),worker()]);
  m.innerHTML = bad ? `<span class="err">${ok} sent, ${bad} failed${key?'':' — scan the QR code again'}</span>`
                    : `<span class="ok">✅ Done! ${ok} file${ok>1?'s':''} on the PC</span>`;
  b.style.width='100%'; f.value='';
};
</script></body></html>"""

PC_HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>WinDrop</title><style>
body{margin:0;font-family:Segoe UI,system-ui,sans-serif;background:#0f172a;color:#f1f5f9;display:flex;gap:48px;
justify-content:center;align-items:flex-start;padding:48px;flex-wrap:wrap}
.card{background:#1e293b;border-radius:24px;padding:32px;text-align:center}
.qr{background:#fff;border-radius:16px;padding:12px;width:320px;height:320px;margin:0 auto}.qr svg{width:100%;height:100%}
h1{margin:0 0 6px}p{color:#94a3b8;margin:6px 0}code{color:#93c5fd;font-size:15px;word-break:break-all}
button{margin-top:18px;background:#2563eb;color:#fff;border:0;border-radius:12px;padding:12px 22px;font-size:16px;cursor:pointer}
.list{min-width:360px;max-width:520px;text-align:left}ul{list-style:none;padding:0;margin:12px 0 0;max-height:60vh;overflow:auto}
li{padding:8px 0;border-bottom:1px solid #334155;display:flex;justify-content:space-between;gap:16px}
li span:last-child{color:#94a3b8;white-space:nowrap}.empty{color:#64748b}
</style></head><body>
<div class="card"><h1>📲 Scan with your iPhone</h1><p>Open the <b>Camera</b>, point it at the code and tap the link</p>
<div class="qr">__QR__</div><p>or type this in Safari:<br><code>__URL__</code></p>
<p style="font-size:13px">The iPhone and the PC must be on the same Wi-Fi</p></div>
<div class="card list"><h1>📁 Received</h1><p><code>__DEST__</code></p>
<button onclick="fetch('/api/open',{method:'POST'})">Open folder</button>
<ul id="l"><li class="empty">Nothing yet…</li></ul></div>
<script>
const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
async function poll(){try{const r=await (await fetch('/api/files')).json();
 if(r.length) document.getElementById('l').innerHTML=r.map(x=>`<li><span>✅ ${esc(x.n)}</span><span>${x.s} · ${x.t}</span></li>`).join('');}catch(e){}
 setTimeout(poll,1500);} poll();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = APP

    def log_message(self, *a):
        pass

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _drain(self, left):
        while left > 0:
            chunk = self.rfile.read(min(CHUNK, left))
            if not chunk:
                break
            left -= len(chunk)

    def _local(self):
        return self.client_address[0] in ("127.0.0.1", "::1")

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, PHONE_HTML.encode(), "text/html; charset=utf-8")
        elif path == "/pc" and self._local():
            html = (PC_HTML.replace("__QR__", self.server.qr.decode())
                    .replace("__URL__", self.server.url).replace("__DEST__", DEST))
            self._send(200, html.encode(), "text/html; charset=utf-8")
        elif path == "/api/files" and self._local():
            with lock:
                data = [{"n": n, "s": human(s), "t": t} for n, s, t in reversed(received)]
            self._send(200, json.dumps(data).encode(), "application/json")
        else:
            self._send(404, b"not found")

    def do_POST(self):
        if urlparse(self.path).path == "/api/open" and self._local():
            if hasattr(os, "startfile"):
                os.startfile(DEST)
            self._send(200, b"ok")
        else:
            self._send(404, b"not found")

    def do_PUT(self):
        u = urlparse(self.path)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.close_connection = True
            return self._send(411, b"length required")
        if u.path != "/upload" or self.headers.get("X-Key") != TOKEN:
            self._drain(length)
            return self._send(403, b"scan the QR code again")
        q = parse_qs(u.query)
        name = safe_name(q.get("name", ["file"])[0])
        with lock:
            path = unique_path(DEST, name)
            open(path, "wb").close()  # reserve the name
        tmp = path + ".part"
        try:
            left = length
            with open(tmp, "wb") as fh:
                while left > 0:
                    chunk = self.rfile.read(min(CHUNK, left))
                    if not chunk:
                        raise ConnectionError("connection lost")
                    fh.write(chunk)
                    left -= len(chunk)
            os.replace(tmp, path)
            try:
                ms = int(q.get("t", ["0"])[0])
                if ms > 0:
                    os.utime(path, (ms / 1000, ms / 1000))  # keep the original date
            except (ValueError, OSError):
                pass
        except Exception:
            for p in (tmp, path):
                try:
                    os.remove(p)
                except OSError:
                    pass
            log(f"  ❌ Failed: {name}")
            self.close_connection = True
            return self._send(500, b"error")
        final = os.path.basename(path)
        with lock:
            received.append((final, length, time.strftime("%H:%M")))
        log(f"  ✅ {final}  ({human(length)})")
        self._send(200, b"ok")


def make_server(port=None):
    for p in ([port] if port is not None else PORTS):
        try:
            httpd = ThreadingHTTPServer(("0.0.0.0", p), Handler)
            httpd.daemon_threads = True
            return httpd
        except OSError:
            continue
    raise SystemExit(f"Port {port} is already in use.")


def main(argv=None):
    global DEST
    ap = argparse.ArgumentParser(prog="WinDrop", description="Send photos, videos and files from an iPhone to this PC over Wi-Fi.")
    ap.add_argument("--port", type=int, help="port to listen on (default: first free of 8080, 8000, 8888, 9000)")
    ap.add_argument("--dir", default=DEFAULT_DEST, help="folder where received files are saved (default: %(default)s)")
    ap.add_argument("--no-browser", action="store_true", help="don't open the QR page on the PC")
    ap.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = ap.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    DEST = os.path.abspath(args.dir)
    os.makedirs(DEST, exist_ok=True)
    httpd = make_server(args.port)
    port = httpd.server_address[1]
    url = f"http://{lan_ip()}:{port}/?k={TOKEN}"
    httpd.url = url
    httpd.qr = qr_svg(url)

    print("=" * 56)
    print(f"  📲 {APP} {VERSION} - iPhone -> PC")
    print("=" * 56)
    try:
        q = qrcode.QRCode(border=1)
        q.add_data(url)
        q.print_ascii(invert=True)
    except Exception:
        pass
    print(f"\n  Scan the QR code with the iPhone camera or open in Safari:\n  {url}\n")
    print(f"  Files are saved to: {DEST}")
    print("  Close this window to stop WinDrop.\n")

    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(f"http://localhost:{port}/pc")).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
