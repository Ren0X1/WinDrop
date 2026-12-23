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
VERSION = "1.1.0"
DEFAULT_DEST = os.path.join(os.path.expanduser("~"), "Pictures", APP)
DEST = DEFAULT_DEST
TOKEN = secrets.token_urlsafe(6)
PORTS = [8080, 8000, 8888, 9000, 0]
CHUNK = 1024 * 1024
# Bundled files (anime.js, Geist font): next to the script, or inside the .exe
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
VENDOR = {
    "/vendor/anime.min.js": "application/javascript; charset=utf-8",
    "/vendor/geist.woff2": "font/woff2",
}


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
    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=12, border=0)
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
    """Print without ever crashing on consoles that can't show some characters."""
    try:
        print(msg, flush=True)
    except (UnicodeEncodeError, OSError):
        try:
            print(msg.encode("ascii", "replace").decode(), flush=True)
        except OSError:
            pass


received = []  # (name, size, time)
active = [0]   # uploads in progress
lock = threading.Lock()


# ---------------------------------------------------------------- shared look
STYLE = r"""
@font-face{font-family:Geist;src:url(/vendor/geist.woff2) format("woff2");font-weight:100 900;font-display:swap}
:root{color-scheme:light dark;
--bg:light-dark(#f3f4f6,#0a0c0f);--sf:light-dark(#ffffff,#14171c);--sf2:light-dark(#f7f8fa,#1a1e24);
--ink:light-dark(#0d1117,#eef1f5);--mut:light-dark(#5b6472,#8d95a3);--line:light-dark(#e1e4e9,#262b33);
--ac:light-dark(#1f56f5,#5b85ff);--acs:light-dark(#e8eeff,#16213f);--bad:light-dark(#c4262e,#ff6b72)}
*{box-sizing:border-box;min-width:0}
html,body{margin:0}
body{background:var(--bg);color:var(--ink);font:16px/1.5 Geist,-apple-system,"Segoe UI Variable","Segoe UI",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
.mono{font-family:ui-monospace,"SF Mono","Cascadia Mono",Consolas,monospace}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:17px}
.brand svg{width:28px;height:28px;flex:none}
button,.btn{font:inherit;font-weight:600;font-size:15px;min-height:44px;padding:0 18px;border-radius:10px;border:1px solid var(--line);
background:var(--sf);color:var(--ink);cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:8px}
button:focus-visible,.btn:focus-within{outline:3px solid var(--ac);outline-offset:2px}
.ico{width:36px;height:36px;border-radius:8px;background:var(--acs);color:var(--ac);display:grid;place-items:center;flex:none}
.ico svg{width:18px;height:18px}
ul{list-style:none;margin:0;padding:0}
"""

LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="var(--ac)"/>'
        '<path d="M16 6c3.6 4.6 7 8.5 7 12.3a7 7 0 0 1-14 0C9 14.5 12.4 10.6 16 6z" fill="#fff"/>'
        '<path d="M16 13v8m-3.2-3.2L16 21l3.2-3.2" stroke="var(--ac)" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>')

FAVICON = ('<link rel="icon" href="data:image/svg+xml,'
           '%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 32 32%22%3E'
           '%3Crect width=%2232%22 height=%2232%22 rx=%228%22 fill=%22%231f56f5%22/%3E'
           '%3Cpath d=%22M16 6c3.6 4.6 7 8.5 7 12.3a7 7 0 0 1-14 0C9 14.5 12.4 10.6 16 6z%22 fill=%22white%22/%3E%3C/svg%3E">')

# file-type icons, shared by both pages
ICONS_JS = r"""
const ICONS={
 img:'<path d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/><path d="m4 16 4.5-4.5 4 4 2.5-2.5L20 18"/><circle cx="15.5" cy="8.5" r="1.5"/>',
 vid:'<rect x="3" y="6" width="13" height="12" rx="2"/><path d="m16 10 5-3v10l-5-3"/>',
 doc:'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>'
};
const kind=n=>/\.(jpe?g|heic|heif|png|gif|webp|dng|tiff?|bmp)$/i.test(n)?'img':/\.(mov|mp4|m4v|avi|mkv|webm|3gp)$/i.test(n)?'vid':'doc';
const icon=n=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[kind(n)]}</svg>`;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const A=p=>{if(!window.anime||reduce){return null}return anime(p)};
"""


# ---------------------------------------------------------------- iPhone page
PHONE_HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#14171c" media="(prefers-color-scheme: dark)">
<title>WinDrop</title>__FAVICON__<style>__STYLE__
body{background:var(--sf);min-height:100vh;min-height:100dvh;display:flex;justify-content:center;
padding:max(28px,env(safe-area-inset-top)) max(20px,env(safe-area-inset-right)) max(24px,env(safe-area-inset-bottom)) max(20px,env(safe-area-inset-left))}
main{width:100%;max-width:440px;display:flex;flex-direction:column}
h1{font-size:28px;line-height:1.1;margin:22px 0 6px;letter-spacing:-.01em}
.sub{color:var(--mut);margin:0 0 26px}
.pick{width:100%;min-height:150px;border-radius:20px;border:1.5px dashed var(--ac);background:var(--acs);color:var(--ac);
display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;font-weight:600;font-size:18px;cursor:pointer}
.pick svg{width:34px;height:34px}.pick input{position:absolute;opacity:0;width:1px;height:1px}
.pick:focus-within{outline:3px solid var(--ac);outline-offset:3px}
.hint{color:var(--mut);font-size:14px;margin-top:14px;text-align:center}
.ring{display:flex;align-items:center;gap:16px;margin:22px 0 14px}
.ring svg{width:72px;height:72px;flex:none}
.ring .t{font-weight:600;font-size:18px}.ring .s{font-size:14px;color:var(--mut)}
#list li{display:grid;grid-template-columns:36px minmax(0,1fr);gap:12px;align-items:center;padding:10px 0;border-bottom:1px solid var(--line)}
.l1{display:flex;justify-content:space-between;gap:8px;font-size:15px}
.l1 span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500}
.l1 span:last-child{color:var(--mut);font-size:13px;white-space:nowrap}
.track{height:4px;border-radius:4px;background:var(--line);margin-top:7px;overflow:hidden}
.track i{display:block;height:100%;width:0;background:var(--ac);border-radius:4px;transition:width .15s linear}
li.bad .track i{background:var(--bad)}li.bad .l1 span:last-child{color:var(--bad)}
.end{margin-top:22px;display:none;flex-direction:column;gap:12px;align-items:stretch}
.end p{margin:0;text-align:center;font-weight:600}
.pri{background:var(--ac);border-color:var(--ac);color:#fff}
.hide{display:none!important}
</style></head><body><main>
<div class="brand">__LOGO__WinDrop</div>
<section id="v1">
  <h1>Send to this PC</h1>
  <p class="sub">Photos, videos or any file. They go straight over your Wi-Fi.</p>
  <label class="pick"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4m-5 5 5-5 5 5"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/></svg>Choose files<input id="f" type="file" multiple></label>
  <p class="hint">Photo Library for pictures and videos, Choose File for anything else.</p>
</section>
<section id="v2" class="hide">
  <div class="ring">
    <svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="27" fill="none" stroke="var(--line)" stroke-width="5"/>
    <circle id="arc" cx="32" cy="32" r="27" fill="none" stroke="var(--ac)" stroke-width="5" stroke-linecap="round" stroke-dasharray="169.65" stroke-dashoffset="169.65" transform="rotate(-90 32 32)" style="transition:stroke-dashoffset .2s linear"/>
    <path id="chk" d="M22 33l7 7 14-15" fill="none" stroke="var(--ac)" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="32" stroke-dashoffset="32"/></svg>
    <div><div class="t" id="pt">Sending</div><div class="s" id="ps">0 %</div></div>
  </div>
  <ul id="list"></ul>
  <div class="end" id="end"><p id="msg"></p><label class="btn pri">Send more<input id="f2" type="file" multiple class="hide"></label></div>
</section>
</main>
<script src="/vendor/anime.min.js"></script>
<script>
{__ICONS__
const $=id=>document.getElementById(id);
const key=new URLSearchParams(location.search).get('k')||'';
const C=169.65;

async function go(input){
  const files=[...input.files]; if(!files.length)return;
  $('v1').classList.add('hide');$('v2').classList.remove('hide');$('end').style.display='none';
  $('arc').style.opacity=1;$('arc').style.strokeDashoffset=C;$('chk').style.strokeDashoffset=32;
  const total=files.reduce((a,b)=>a+b.size,0)||1, done=files.map(()=>0); let ok=0,bad=0;
  const fmt=n=>n<1048576?(n/1024).toFixed(0)+' KB':n<1073741824?(n/1048576).toFixed(1)+' MB':(n/1073741824).toFixed(2)+' GB';
  $('list').innerHTML=files.map((f,i)=>`<li id="r${i}"><span class="ico">${icon(f.name)}</span><div><div class="l1"><span>${esc(f.name)}</span><span id="s${i}">${fmt(f.size)}</span></div><div class="track"><i id="b${i}"></i></div></div></li>`).join('');
  A({targets:'#list li',opacity:[0,1],translateY:[8,0],delay:window.anime?anime.stagger(40,{to:12}):0,duration:320,easing:'easeOutCubic'});
  const upd=()=>{const s=done.reduce((a,c)=>a+c,0),p=Math.min(100,Math.round(s/total*100));
    $('arc').style.strokeDashoffset=C*(1-p/100);$('ps').textContent=p+' %';
    $('pt').textContent=`Sending ${Math.min(ok+bad+1,files.length)} of ${files.length}`;};
  const send=(f,i)=>new Promise(res=>{
    const x=new XMLHttpRequest();
    x.open('PUT','/upload?name='+encodeURIComponent(f.name)+'&t='+(f.lastModified||0));
    x.setRequestHeader('X-Key',key);
    x.upload.onprogress=e=>{done[i]=e.loaded;$('b'+i).style.width=(e.total?e.loaded/e.total*100:0)+'%';upd();};
    const fin=g=>{done[i]=f.size;g?ok++:bad++;$('b'+i).style.width='100%';
      if(!g){$('r'+i).classList.add('bad');$('s'+i).textContent='Failed';}upd();res();};
    x.onload=()=>fin(x.status==200);x.onerror=()=>fin(false);
    x.send(f);});
  let next=0;const worker=async()=>{while(next<files.length){const i=next++;await send(files[i],i);}};
  upd();await Promise.all([worker(),worker(),worker()]);
  $('arc').style.strokeDashoffset=0;
  if(!bad){
    $('pt').textContent='Done';$('ps').textContent=`${ok} file${ok>1?'s':''}, ${fmt(total)}`;
    $('msg').textContent=ok>1?`All ${ok} files are on the PC`:'The file is on the PC';
    if(!A({targets:'#arc',opacity:[1,.25],duration:250,easing:'linear',complete:()=>A({targets:'#chk',strokeDashoffset:[32,0],duration:450,easing:'easeOutQuad'})})){
      $('arc').style.opacity=.25;$('chk').style.strokeDashoffset=0;}
  }else{
    $('pt').textContent=`${bad} failed`;$('ps').textContent=`${ok} of ${files.length} sent`;
    $('msg').textContent=key?'Check the Wi-Fi and send the failed ones again':'Scan the QR code on the PC again';
  }
  $('end').style.display='flex';
  A({targets:'#end',opacity:[0,1],translateY:[6,0],duration:350,easing:'easeOutCubic'});
  input.value='';
}
$('f').onchange=e=>go(e.target);$('f2').onchange=e=>go(e.target);
}
</script></body></html>"""


# ---------------------------------------------------------------- PC page
PC_HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>WinDrop</title>__FAVICON__<style>__STYLE__
body{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:32px 16px}
.win{width:100%;max-width:980px;background:var(--sf);border:1px solid var(--line);border-radius:16px;overflow:hidden;
display:grid;grid-template-columns:minmax(0,340px) minmax(0,1fr);min-height:520px;box-shadow:0 24px 60px -30px rgba(10,20,40,.35)}
@media(max-width:720px){.win{grid-template-columns:minmax(0,1fr)}}
.pane{padding:32px}.pane+.pane{border-left:1px solid var(--line)}
@media(max-width:720px){.pane+.pane{border-left:0;border-top:1px solid var(--line)}}
.status{display:inline-flex;align-items:center;gap:8px;font-size:14px;color:var(--mut);margin:22px 0 18px}
.status b{width:8px;height:8px;border-radius:50%;background:var(--ac);display:inline-block}
.qrbox{position:relative;width:100%;max-width:260px;aspect-ratio:1;margin:0 auto 18px;padding:18px;background:#fff;border-radius:12px}
.qrbox svg{width:100%;height:100%;display:block}
.corner{position:absolute;width:28px;height:28px;border:3px solid var(--ac)}
.c1{top:-7px;left:-7px;border-right:0;border-bottom:0;border-radius:9px 0 0 0}.c2{top:-7px;right:-7px;border-left:0;border-bottom:0;border-radius:0 9px 0 0}
.c3{bottom:-7px;left:-7px;border-right:0;border-top:0;border-radius:0 0 0 9px}.c4{bottom:-7px;right:-7px;border-left:0;border-top:0;border-radius:0 0 9px 0}
.hint{font-size:15px;color:var(--mut);text-align:center;margin:0}.hint strong{color:var(--ink);font-weight:600}
.addr{display:block;text-align:center;font-size:13px;color:var(--ac);margin-top:10px;overflow-wrap:anywhere}
.same{font-size:13px;color:var(--mut);text-align:center;margin-top:18px}
.rh{display:flex;justify-content:space-between;align-items:center;gap:12px}
h2{margin:0;font-size:22px;letter-spacing:-.01em}
.count{font-size:13px;color:var(--mut)}
.path{font-size:13px;color:var(--mut);margin:4px 0 16px;overflow-wrap:anywhere}
.sbtn{min-height:38px;font-size:14px;padding:0 14px}.sbtn svg{width:16px;height:16px}
#list{margin-top:14px;max-height:60vh;overflow:auto}
#list li{display:grid;grid-template-columns:36px minmax(0,1fr) auto;gap:12px;align-items:center;padding:10px 0;border-bottom:1px solid var(--line)}
.nm{font-weight:500;font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.meta{font-size:13px;color:var(--mut);white-space:nowrap}
.empty{color:var(--mut);font-size:14px;padding:36px 16px;text-align:center;border:1px dashed var(--line);border-radius:10px;margin-top:14px}
</style></head><body>
<div class="win">
  <div class="pane">
    <div class="brand">__LOGO__WinDrop</div>
    <div class="status"><b></b><span id="st">Ready on Wi-Fi</span></div>
    <div class="qrbox">__QR__<i class="corner c1"></i><i class="corner c2"></i><i class="corner c3"></i><i class="corner c4"></i></div>
    <p class="hint">Open the <strong>Camera</strong> on the iPhone and point it at the code.</p>
    <span class="addr mono">__URL__</span>
    <p class="same">The iPhone and this PC must be on the same Wi-Fi.</p>
  </div>
  <div class="pane">
    <div class="rh"><h2>Received</h2><span class="count" id="cnt">0 files</span></div>
    <div class="path mono">__DEST__</div>
    <button class="sbtn" id="open"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>Open folder</button>
    <div class="empty" id="empty">Files you send from the iPhone appear here.</div>
    <ul id="list"></ul>
  </div>
</div>
<script src="/vendor/anime.min.js"></script>
<script>
{__ICONS__
const $=id=>document.getElementById(id);
$('open').onclick=()=>fetch('/api/open',{method:'POST'});
A({targets:'.corner',scale:[1,1.12],opacity:[1,.55],duration:1100,direction:'alternate',loop:true,easing:'easeInOutSine'});
let shown=0;
async function poll(){
  try{
    const r=await (await fetch('/api/files')).json();
    $('st').textContent=r.active?'Receiving from iPhone':'Ready on Wi-Fi';
    const fresh=r.files.slice(shown);
    if(fresh.length){
      $('empty').style.display='none';
      for(const x of fresh){
        const li=document.createElement('li');
        li.innerHTML=`<span class="ico">${icon(x.n)}</span><div><div class="nm">${esc(x.n)}</div><div class="meta">${esc(x.s)}</div></div><span class="meta">${esc(x.t)}</span>`;
        $('list').prepend(li);
        A({targets:li,translateY:[-14,0],opacity:[0,1],duration:450,easing:'easeOutCubic'});
      }
      shown=r.files.length;
      $('cnt').textContent=shown+(shown==1?' file':' files');
    }
  }catch(e){}
  setTimeout(poll,1000);
}
poll();
}
</script></body></html>"""


def render(html, **values):
    html = html.replace("__FAVICON__", FAVICON).replace("__STYLE__", STYLE).replace("__LOGO__", LOGO).replace("__ICONS__", ICONS_JS)
    for k, v in values.items():
        html = html.replace(f"__{k}__", v)
    return html.encode()


class Handler(BaseHTTPRequestHandler):
    server_version = APP

    def log_message(self, *a):
        pass

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8", cache=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=86400" if cache else "no-store")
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
            self._send(200, render(PHONE_HTML), "text/html; charset=utf-8")
        elif path in VENDOR:
            try:
                with open(os.path.join(BASE, path.lstrip("/")), "rb") as fh:
                    self._send(200, fh.read(), VENDOR[path], cache=True)
            except OSError:
                self._send(404, b"not found")
        elif path == "/pc" and self._local():
            esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")
            self._send(200, render(PC_HTML, QR=self.server.qr.decode(), URL=esc(self.server.url), DEST=esc(DEST)),
                       "text/html; charset=utf-8")
        elif path == "/api/files" and self._local():
            with lock:
                data = {"files": [{"n": n, "s": human(s), "t": t} for n, s, t in received], "active": active[0]}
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
            active[0] += 1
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
            with lock:
                active[0] -= 1
            log(f"  Failed   {name}")
            self.close_connection = True
            return self._send(500, b"error")
        final = os.path.basename(path)
        with lock:
            received.append((final, length, time.strftime("%H:%M")))
            active[0] -= 1
        log(f"  Received {final}  ({human(length)})")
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

    log("=" * 56)
    log(f"  {APP} {VERSION}  -  iPhone to PC over Wi-Fi")
    log("=" * 56)
    try:
        q = qrcode.QRCode(border=1)
        q.add_data(url)
        q.print_ascii(invert=True)
    except Exception:
        pass
    log(f"\n  Scan the QR code with the iPhone camera or open in Safari:\n  {url}\n")
    log(f"  Files are saved to: {DEST}")
    log("  Close this window to stop WinDrop.\n")

    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(f"http://localhost:{port}/pc")).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
