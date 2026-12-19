"""Speaker: Windows user interface shown in default browser (localhost only)."""
from __future__ import annotations
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = 48752
IP_LINE = re.compile(r"^IP (\d{1,3}(?:\.\d{1,3}){3}) \[(.*)\]$")
STATE = {"status":"กำลังเปิดโปรแกรม...", "ip":"", "pin":"", "ips":[], "logs":[],
         "ready":False,"connected":False}
LOCK = threading.Lock()
PROCESS = None

def rank(row):
    ip, label = row
    text = label.lower()
    return (int(ip.startswith("169.254.")), -int("usb" in text or "rndis" in text),
            -int("wi-fi" in text or "ethernet" in text), ip)

def update_line(line):
    with LOCK:
        STATE["logs"].append(line)
        STATE["logs"] = STATE["logs"][-150:]
        match = IP_LINE.fullmatch(line)
        if match:
            row = [match.group(1),match.group(2)]
            STATE["ips"].append(row)
            STATE["ips"].sort(key=rank)
            available = [item for item in STATE["ips"] if not item[0].startswith("169.254.")]
            STATE["ip"] = available[0][0] if available else ""
        elif line.startswith("PIN "):
            STATE["pin"] = line[4:]
        elif line == "READY":
            STATE["status"] = "พร้อมใช้งาน • กำลังรอมือถือเชื่อมต่อ"
            STATE["ready"] = True
        elif line.startswith("CLIENT "):
            STATE["status"] = "มือถือกำลังเชื่อมต่อ..."
        elif line.startswith("PAIRED "):
            STATE["status"] = "จับคู่มือถือเรียบร้อย"
        elif line.startswith("STREAMING "):
            STATE["status"] = "เชื่อมต่อแล้ว • กำลังส่งเสียงไปยังมือถือ"
            STATE["connected"] = True
        elif line == "DISCONNECTED":
            STATE["status"] = "กำลังรอมือถือเชื่อมต่อ"
            STATE["connected"] = False
        elif line == "AUTH_FAILED":
            STATE["status"] = "PIN ไม่ถูกต้อง • ตรวจสอบรหัสบนหน้าจอ"
        elif line.startswith("STREAM_ERROR "):
            STATE["status"] = "ส่งเสียงไม่สำเร็จ • เปิดรายละเอียดเพื่อตรวจสอบ"
            STATE["connected"] = False
        elif line.startswith("FATAL "):
            STATE["status"] = "เปิดระบบรับเสียงไม่ได้: " + line[6:]
            STATE["ready"] = False

def monitor(proc):
    try:
        for line in proc.stdout:
            update_line(line.strip())
    except Exception as exc:
        update_line("FATAL " + str(exc))
    finally:
        with LOCK:
            if PROCESS is proc:
                STATE["ready"] = False
                STATE["connected"] = False
                STATE["status"] = "โปรแกรมส่งเสียงหยุดทำงาน"

def start_sender():
    global PROCESS
    if PROCESS and PROCESS.poll() is None:
        PROCESS.terminate()
        try: PROCESS.wait(timeout=3)
        except subprocess.TimeoutExpired: PROCESS.kill()
    with LOCK:
        STATE.update({"status":"กำลังค้นหา USB / Wi-Fi...", "ip":"", "pin":"",
                      "ips":[], "ready":False, "connected":False})
    python = Path(sys.executable).with_name("python.exe")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.Popen([str(python), "-u", str(ROOT/"server.py")],
            cwd=str(ROOT),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            text=True,encoding="utf-8",errors="replace",creationflags=flags)
        PROCESS = proc
        threading.Thread(target=monitor,args=(proc,),daemon=True).start()
    except Exception as exc:
        update_line("FATAL " + str(exc))

def stop_sender():
    global PROCESS
    proc = PROCESS
    PROCESS = None
    if proc and proc.poll() is None:
        proc.terminate()
    with LOCK:
        STATE.update({"status":"หยุดการส่งเสียงแล้ว", "ready":False,"connected":False})

PAGE = r'''<!doctype html>
<html lang="th"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Speaker • ลำโพงมือถือ</title>
<style>
:root{font-family:system-ui,"Segoe UI",Tahoma,sans-serif;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:#0c1625;color:#f5f9fc}
main{max-width:850px;margin:0 auto;padding:30px 22px}
header{display:flex;align-items:center;gap:12px;margin-bottom:24px}
.logo{display:grid;place-items:center;background:#163c3c;color:#72efc2;border-radius:19px;width:60px;height:60px;font-size:30px}
h1{font-size:29px;margin:0}h2{font-size:18px;margin:0 0 10px}
.sub{font-size:14px;color:#aabbd2;margin:5px 0 0}
.card{border:1px solid #2d4058;border-radius:18px;padding:22px;background:#19283b;margin-bottom:16px}
.status{font-size:19px;font-weight:700;color:#73e6b6;margin:10px 0}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.number{font-size:32px;font-weight:750;letter-spacing:.5px;margin:8px 0 18px;overflow-wrap:anywhere}
.secondary{font-size:14px;color:#b5c5d7}
button{background:#70e5bd;color:#09201b;border:0;border-radius:11px;padding:12px 18px;font:700 14px inherit;cursor:pointer;font-weight:700;min-height:44px}
button:hover{filter:brightness(1.09)}button.other{background:#32465d;color:#f8fafc}
.actions{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0 20px}
.step{display:flex;gap:15px;margin:14px 0;align-items:flex-start;line-height:1.45}
.step b{display:grid;place-items:center;min-width:30px;height:30px;background:#273e56;border-radius:9px;color:#89efd0}
details{font-size:13px}pre{white-space:pre-wrap;font-size:12px;line-height:1.6;max-height:220px;overflow:auto;background:#0c1625;padding:12px;border-radius:12px}
.warning{font-size:12px;color:#9cb1ca}
@media(max-width:600px){.grid{grid-template-columns:1fr}.number{font-size:27px}main{padding:20px 14px}}
</style></head><body><main>
<header><div class="logo">♫</div><div><h1>Speaker</h1><p class="sub">ใช้มือถือ Android เป็นลำโพงคอมพิวเตอร์</p></div></header>
<section class="card">
<div class="secondary">สถานะการเชื่อมต่อ</div><div class="status" id="status">กำลังเริ่ม...</div>
<div class="secondary">เปิดโปรแกรมนี้ไว้ แล้วใช้แอป Speaker บนมือถือค้นหาคอมพิวเตอร์</div>
</section>
<div class="grid">
<section class="card"><div class="secondary">IP ของคอม (เมื่อจำเป็น)</div>
<div class="number" id="ip">กำลังค้นหา...</div><button class="other" onclick="copyText('ip')">คัดลอก IP</button></section>
<section class="card"><div class="secondary">รหัสจับคู่ PIN • ใช้แค่ครั้งแรก</div>
<div class="number" id="pin">------</div><button class="other" onclick="copyText('pin')">คัดลอก PIN</button></section>
</div>
<div class="actions"><button onclick="act('restart')">↻ เริ่มใหม่ / ตรวจหา USB</button>
<button class="other" onclick="act('stop')">หยุดการส่งเสียง</button></div>
<section class="card"><h2>วิธีใช้ ง่าย ๆ 4 ขั้นตอน</h2>
<div class="step"><b>1</b><span>เปิดแอป <strong>Speaker</strong> บนมือถือ</span></div>
<div class="step"><b>2</b><span>เสียบสาย USB แล้วเปิด <strong>แชร์อินเทอร์เน็ตผ่าน USB</strong> ในการตั้งค่ามือถือ</span></div>
<div class="step"><b>3</b><span>แอปบนมือถือจะค้นหาคอมให้อัตโนมัติ • ครั้งแรกกรอก PIN เพื่อจับคู่</span></div>
<div class="step"><b>4</b><span>ต่อไปเปิดทั้งสองฝั่ง แล้วให้แอปเชื่อมต่อคอมที่จดจำไว้โดยอัตโนมัติ</span></div>
</section>
<details class="card"><summary>รายละเอียดทางเทคนิค (สำหรับแก้ปัญหา)</summary>
<pre id="logs">ไม่มีข้อมูล</pre></details>
<p class="warning">ระบบต้องเปิด USB Tethering ด้วยตนเอง • เสียงไม่เข้ารหัส • ใช้เฉพาะเครือข่ายส่วนตัว • ไม่รองรับ Bluetooth</p>
</main><script>
async function refresh(){
 try{const r=await fetch('/api/status',{cache:'no-store'});const s=await r.json();
 for(const key of ['status','pin','ip'])document.getElementById(key).textContent=s[key] || (key==='ip'?'ยังไม่พบ IP':'------');
 document.getElementById('logs').textContent=(s.logs||[]).join('\n');
 }catch(e){document.getElementById('status').textContent='ไม่สามารถติดต่อโปรแกรมบนคอมได้';}
}
async function act(name){try{await fetch('/api/'+name,{method:'POST',headers:{'X-Speaker-Action':'true'}});await refresh()}catch(e){alert('สั่งงานไม่ได้: '+e.message)}}
async function copyText(id){const value=document.getElementById(id).textContent;try{await navigator.clipboard.writeText(value)}catch(e){alert('ไม่สามารถคัดลอกอัตโนมัติได้')}}
refresh();setInterval(refresh,1200);
</script></body></html>'''

class Handler(BaseHTTPRequestHandler):
    def send_data(self, content, content_type):
        data=content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type",content_type)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            return self.send_data(PAGE,"text/html; charset=utf-8")
        if self.path == "/api/status":
            with LOCK: output=json.dumps(STATE,ensure_ascii=False)
            return self.send_data(output,"application/json; charset=utf-8")
        self.send_error(404)

    def do_POST(self):
        if self.headers.get("X-Speaker-Action") != "true":
            return self.send_error(403)
        if self.headers.get("Origin") not in (None,"http://127.0.0.1:"+str(PORT)):
            return self.send_error(403)
        if self.path == "/api/restart":
            start_sender()
        elif self.path == "/api/stop":
            stop_sender()
        else:
            return self.send_error(404)
        self.send_data('{"ok":true}',"application/json")

    def log_message(self,*args):
        pass

def main():
    start_sender()
    try:
        httpd=ThreadingHTTPServer((HOST,PORT),Handler)
    except OSError as exc:
        print("Cannot open Speaker interface:",exc,file=sys.stderr)
        stop_sender()
        return 1
    webbrowser.open("http://127.0.0.1:"+str(PORT)+"/")
    try:
        httpd.serve_forever()
    finally:
        stop_sender()
        httpd.server_close()
    return 0

if __name__=="__main__":
    sys.exit(main())
