"""Speaker 0.3 — simple Windows graphical interface."""
import subprocess
import sys
import threading
import queue
import re
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

BG="#0d1727"; CARD="#17283b"; FG="#f8fafc"; DIM="#b5c5d5"; GREEN="#5ee0b4"; BLUE="#9ac3ff"
IP_PATTERN=re.compile(r"^IP (\d{1,3}(?:\.\d{1,3}){3}) \[(.*)\]$")
FONT="Segoe UI"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Speaker — ลำโพงมือถือ")
        self.geometry("730x620")
        self.minsize(670,565)
        self.configure(bg=BG)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.proc=None
        self.events=queue.Queue()
        self.ips=[]
        self.pin=tk.StringVar(value="กำลังเริ่ม...")
        self.status=tk.StringVar(value="กำลังเปิดระบบ")
        self.address=tk.StringVar(value="กำลังตรวจหา...")
        self._build()
        self.after(140,self._poll)
        self.after(300,self.start)

    def _label(self,parent,text,size=11,color=FG,bold=False):
        return tk.Label(parent,text=text,bg=parent.cget("bg"),fg=color,
                        font=(FONT,size,"bold" if bold else "normal"),anchor="w",
                        justify="left")

    def _build(self):
        container=tk.Frame(self,bg=BG,padx=24,pady=20)
        container.pack(fill="both",expand=True)
        self._label(container,"Speaker",26,FG,True).pack(anchor="w")
        self._label(container,"ใช้มือถือเป็นลำโพงสำหรับคอมพิวเตอร์",12,DIM).pack(anchor="w",pady=(1,18))
        top=tk.Frame(container,bg=CARD,padx=19,pady=16)
        top.pack(fill="x")
        self._label(top,"สถานะการเชื่อมต่อ",11,DIM).pack(anchor="w")
        tk.Label(top,textvariable=self.status,bg=CARD,fg=GREEN,
                 font=(FONT,16,"bold"),anchor="w",wraplength=625).pack(fill="x",pady=(3,10))
        self._label(top,"หลังเสียบ USB และเปิด USB Tethering โปรแกรมจะตรวจหา IP ให้",10,DIM).pack(anchor="w")
        mids=tk.Frame(container,bg=BG)
        mids.pack(fill="x",pady=(16,15))
        for col in range(2): mids.grid_columnconfigure(col,weight=1,uniform="same")
        left=tk.Frame(mids,bg=CARD,padx=16,pady=16)
        left.grid(row=0,column=0,sticky="nsew",padx=(0,6))
        right=tk.Frame(mids,bg=CARD,padx=16,pady=16)
        right.grid(row=0,column=1,sticky="nsew",padx=(6,0))
        self._label(left,"IP ของคอมพิวเตอร์",12,DIM,True).pack(anchor="w")
        tk.Label(left,textvariable=self.address,bg=CARD,fg=FG,
                 font=(FONT,17,"bold"),anchor="w").pack(fill="x",pady=(13,14))
        ttk.Button(left,text="คัดลอก IP",command=lambda:self.copy(self.address.get())).pack(anchor="w")
        self._label(right,"PIN สำหรับจับคู่ครั้งแรก",12,DIM,True).pack(anchor="w")
        tk.Label(right,textvariable=self.pin,bg=CARD,fg=FG,
                 font=("Consolas",24,"bold"),anchor="w").pack(fill="x",pady=(5,8))
        ttk.Button(right,text="คัดลอก PIN",command=lambda:self.copy(self.pin.get())).pack(anchor="w")
        actions=tk.Frame(container,bg=BG)
        actions.pack(fill="x",pady=(0,15))
        ttk.Button(actions,text="เริ่มใหม่ / ค้นหา USB",command=self.start).pack(side="left")
        ttk.Button(actions,text="หยุดส่งเสียง",command=self.stop).pack(side="left",padx=9)
        ttk.Button(actions,text="ดูข้อมูลทางเทคนิค",command=self.debug).pack(side="right")
        helpbox=tk.Frame(container,bg=CARD,padx=18,pady=14)
        helpbox.pack(fill="x")
        self._label(helpbox,"วิธีใช้งาน",14,FG,True).pack(anchor="w")
        for line in [
            "1   เปิดแอป Speaker บนมือถือ",
            "2   ต่อสาย USB แล้วเปิด 'แชร์อินเทอร์เน็ตผ่าน USB' ที่มือถือ",
            "3   ครั้งแรกกรอก PIN เพื่อจับคู่ จากนั้นครั้งต่อไปแอปจะจำคอมให้",
            "4   กดค้นหาและเชื่อมต่อในมือถือ แล้วเปิดเพลงจากคอม"
        ]: self._label(helpbox,line,11,DIM).pack(anchor="w",pady=4)
        self._label(container,"ใช้เฉพาะเครือข่ายส่วนตัว • ไม่รองรับ Bluetooth • เสียงยังไม่เข้ารหัส",
                    9,DIM).pack(anchor="w",pady=(14,0))

    def copy(self,text):
        if not text or text in ("กำลังเริ่ม...","กำลังตรวจหา...","ไม่พบเครือข่าย"): return
        self.clipboard_clear()
        self.clipboard_append(text)

    def start(self):
        self.stop(quiet=True)
        self.ips=[]
        self.address.set("กำลังตรวจหา...")
        self.pin.set("กำลังเริ่ม...")
        self.status.set("กำลังเริ่มระบบ...")
        python=Path(sys.executable).with_name("python.exe")
        source=Path(__file__).resolve().parent/"server.py"
        try:
            self.proc=subprocess.Popen([str(python),"-u",str(source)],
                cwd=str(source.parent),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                text=True,encoding="utf-8",errors="replace",
                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            proc=self.proc
            threading.Thread(target=self.reader,args=(proc,),daemon=True).start()
        except Exception as exc:
            self.status.set("เริ่มโปรแกรมไม่สำเร็จ: "+str(exc))

    def reader(self,proc):
        try:
            for line in proc.stdout:
                self.events.put((proc,line.strip()))
        except Exception as exc:
            self.events.put((proc,"FATAL "+str(exc)))
        self.events.put((proc,"PROCESS_EXIT"))

    def _poll(self):
        for _ in range(100):
            try: proc,line=self.events.get_nowait()
            except queue.Empty: break
            if proc is not self.proc: continue
            if line.startswith("IP "):
                match=IP_PATTERN.match(line)
                if match:
                    ip,label=match.groups()
                    if not ip.startswith("169.254."): self.ips.append((ip,label))
                    self.choose_ip()
            elif line.startswith("PIN "): self.pin.set(line[4:])
            elif line=="READY": self.status.set("พร้อมใช้งาน • รอมือถือเชื่อมต่อ")
            elif line.startswith("PAIRED "): self.status.set("จับคู่มือถือสำเร็จแล้ว")
            elif line.startswith("STREAMING "): self.status.set("เชื่อมต่อแล้ว • กำลังส่งเสียง")
            elif line=="DISCONNECTED": self.status.set("รอมือถือเชื่อมต่ออีกครั้ง")
            elif line.startswith("AUTH_FAILED"): self.status.set("รหัสจับคู่ไม่ถูกต้อง")
            elif line.startswith("STREAM_ERROR"): self.status.set("ส่งเสียงไม่สำเร็จ • ตรวจสอบรายละเอียด")
            elif line.startswith("FATAL"): self.status.set(line)
            elif line=="PROCESS_EXIT": self.status.set("โปรแกรมหยุดทำงาน")
            if line!="PROCESS_EXIT":
                if not hasattr(self,"history"): self.history=[]
                self.history.append(line)
                self.history=self.history[-160:]
        self.after(140,self._poll)

    def choose_ip(self):
        def priority(x):
            ip,label=x
            l=label.lower()
            return (-int("usb" in l or "rndis" in l or "ethernet" in l),-int("wi-fi" in l),ip)
        if self.ips:
            self.ips.sort(key=priority)
            self.address.set(self.ips[0][0])
        else: self.address.set("ไม่พบเครือข่าย")

    def debug(self):
        win=tk.Toplevel(self)
        win.title("Speaker — ข้อมูลทางเทคนิค")
        win.geometry("670x420")
        text=tk.Text(win,bg=BG,fg=FG,font=("Consolas",10),wrap="word")
        text.pack(fill="both",expand=True)
        text.insert("1.0","\n".join(getattr(self,"history",[]) or ["ยังไม่มีข้อมูล"]))
        text.configure(state="disabled")

    def stop(self,quiet=False):
        proc=self.proc
        self.proc=None
        if proc and proc.poll() is None:
            proc.terminate()
        if not quiet: self.status.set("หยุดส่งเสียงแล้ว")

    def close(self):
        self.stop(quiet=True)
        self.destroy()

if __name__=="__main__":
    App().mainloop()
