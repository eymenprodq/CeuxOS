import os, sys, re, shutil, subprocess, threading, urllib.request, lzma, time
import tkinter as tk
from tkinter import ttk, filedialog

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "CeuxOS_FlashTool")
BACKUP_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS_Yedekler")
os.makedirs(APP_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)

PT_SRC = os.path.join(BASE, "platform-tools")
PT = os.path.join(APP_DIR, "platform-tools")
if os.path.isdir(PT_SRC) and not os.path.isfile(os.path.join(PT, "adb.exe")):
    try: shutil.copytree(PT_SRC, PT, dirs_exist_ok=True)
    except Exception: PT = PT_SRC

ADB = os.path.join(PT, "adb.exe")
FB = os.path.join(PT, "fastboot.exe")

def run_cmd(args, timeout=60):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN, encoding="utf-8", errors="replace")
        return p.returncode, ((p.stdout or "") + "\n" + (p.stderr or "")).strip()
    except Exception as e:
        return 127, str(e)

def install_shortcuts():
    if not getattr(sys, "frozen", False): return
    src = sys.executable; dst = os.path.join(APP_DIR, "CeuxOS_FlashTool.exe")
    desk = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS Flash Tool.lnk")
    try:
        if os.path.abspath(src).lower() != os.path.abspath(dst).lower(): shutil.copy2(src, dst)
        vp = os.path.join(APP_DIR, "sc.vbs")
        open(vp, "w", encoding="utf-8").write(f'Set ws=WScript.CreateObject("WScript.Shell")\nSet s=ws.CreateShortcut("{desk}"):s.TargetPath="{dst}":s.IconLocation="{dst},0":s.Save\n')
        subprocess.run(["cscript", "//nologo", vp], creationflags=NOWIN)
        if os.path.exists(vp): os.remove(vp)
    except Exception: pass
class CeuxApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CeuxOS Flash Tool v6.0 Pro")
        self.geometry("1040x700")
        self.configure(bg="#0f172a")
        self.devs = []; self.mirror_active = False
        style = ttk.Style(self); style.theme_use("clam")
        style.configure("Treeview", background="#1e293b", foreground="#f8fafc", fieldbackground="#1e293b", rowheight=26, borderwidth=0)
        style.configure("Treeview.Heading", background="#0f172a", foreground="#10b981", font=("Segoe UI", 9, "bold"))
        self._build_ui()
        install_shortcuts()
        self.after(300, self.scan_devices)

    def _build_ui(self):
        left = tk.Frame(self, bg="#0f172a"); left.pack(side="left", fill="both", expand=True, padx=14, pady=14)
        right = tk.Frame(self, bg="#020617", width=260, bd=2, relief="ridge"); right.pack(side="right", fill="y", padx=(0, 14), pady=14); right.pack_propagate(False)

        top = tk.Frame(left, bg="#1e293b", pady=10, padx=12); top.pack(fill="x")
        tk.Label(top, text="CeuxOS Flash Tool v6.0 Pro", fg="#10b981", bg="#1e293b", font=("Segoe UI", 15, "bold")).pack(side="left")
        tk.Button(top, text="🔄 Cihazları Yenile", bg="#0284c7", fg="white", font=("Segoe UI", 10, "bold"), relief="flat", padx=12, pady=4, command=self.scan_devices).pack(side="right")

        cols = ("serial", "model", "mac", "mode", "target")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", height=4)
        for c, h, w in [("serial","Seri No",110),("model","Model",140),("mac","MAC Adresi",130),("mode","Mod",80),("target","RAM / Hedef Sürüm",220)]:
            self.tree.heading(c, text=h); self.tree.column(c, width=w)
        self.tree.pack(fill="x", pady=(10, 8))

        opt_f = tk.Frame(left, bg="#0f172a"); opt_f.pack(fill="x", pady=4)
        self.var_gapps = tk.BooleanVar(value=True); self.var_unlock = tk.BooleanVar(value=True)
        tk.Checkbutton(opt_f, text="Google Play (GApps) Kur", variable=self.var_gapps, bg="#1e293b", fg="white", selectcolor="#0f172a", font=("Segoe UI", 10, "bold"), padx=10, pady=6).pack(side="left", expand=True, fill="x", padx=(0,5))
        tk.Checkbutton(opt_f, text="Bootloader Kilidi Kapalıysa Aç", variable=self.var_unlock, bg="#1e293b", fg="white", selectcolor="#0f172a", font=("Segoe UI", 10, "bold"), padx=10, pady=6).pack(side="right", expand=True, fill="x", padx=(5,0))

        pro_f = tk.LabelFrame(left, text=" GELİŞMİŞ CİHAZ ARAÇLARI & SAĞLIK ", bg="#1e293b", fg="#34d399", font=("Segoe UI", 9, "bold"), padx=10, pady=8)
        pro_f.pack(fill="x", pady=8)
        h_row = tk.Frame(pro_f, bg="#1e293b"); h_row.pack(fill="x", pady=(0, 6))
        self.lbl_health = tk.Label(h_row, text="Pil: -- | Sıcaklık: -- | Depolama: --", fg="#10b981", bg="#1e293b", font=("Segoe UI", 10, "bold")); self.lbl_health.pack(side="left")
        tk.Button(h_row, text="Sağlık Oku", bg="#0f172a", fg="white", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, command=self.get_health).pack(side="right")

        r1 = tk.Frame(pro_f, bg="#1e293b"); r1.pack(fill="x", pady=3)
        for txt, bg, cmd in [("Sistem Reboot","#334155",lambda:self.power("system")), ("Recovery Modu","#0284c7",lambda:self.power("recovery")), ("Fastboot Modu","#d97706",lambda:self.power("bootloader")), ("Boot/EFS Yedek","#059669",self.backup)]:
            tk.Button(r1, text=txt, bg=bg, fg="white", font=("Segoe UI", 9, "bold"), relief="flat", pady=5, command=cmd).pack(side="left", expand=True, fill="x", padx=2)

        r2 = tk.Frame(pro_f, bg="#1e293b"); r2.pack(fill="x", pady=3)
        self.part_cb = ttk.Combobox(r2, values=["recovery", "boot", "system", "vbmeta"], width=10, state="readonly"); self.part_cb.set("recovery"); self.part_cb.pack(side="left", padx=2)
        for txt, bg, cmd in [("Dosya Seç & Yaz","#4f46e5",self.flash_img), ("Bloatware Sil","#dc2626",self.debloat), ("Magisk Root","#16a34a",self.magisk), ("TWRP Sideload (.ZIP)","#0d9488",self.sideload), ("Samsung Download","#1d4ed8",self.samsung_dl)]:
            tk.Button(r2, text=txt, bg=bg, fg="white", font=("Segoe UI", 8, "bold"), relief="flat", padx=5, pady=5, command=cmd).pack(side="left", expand=True, fill="x", padx=2)

        self.log_txt = tk.Text(left, height=8, bg="#020617", fg="#cbd5e1", font=("Consolas", 9), relief="flat", padx=8, pady=8); self.log_txt.pack(fill="both", expand=True, pady=(4, 8))
        self.prog = ttk.Progressbar(left, mode="determinate", maximum=100); self.prog.pack(fill="x", pady=(0, 8))
        tk.Button(left, text="SEÇİLİ CİHAZA CEUXOS KUR", bg="#10b981", fg="#022c22", font=("Segoe UI", 12, "bold"), relief="flat", pady=10, command=self.start_flash).pack(fill="x")

        m_top = tk.Frame(right, bg="#020617"); m_top.pack(fill="x", padx=8, pady=8)
        tk.Label(m_top, text="CANLI EKRAN", fg="white", bg="#020617", font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Button(m_top, text="Kapat", bg="#ef4444", fg="white", font=("Segoe UI", 8, "bold"), relief="flat", command=self.stop_mirror).pack(side="right", padx=2)
        tk.Button(m_top, text="Aç", bg="#10b981", fg="#022c22", font=("Segoe UI", 8, "bold"), relief="flat", command=self.start_mirror).pack(side="right", padx=2)
        self.lbl_screen = tk.Label(right, text="Cihazı seçip\n'Aç' butonuna basın", fg="#64748b", bg="#0f172a", font=("Segoe UI", 10)); self.lbl_screen.pack(fill="both", expand=True, padx=8, pady=(0, 8))
    def log(self, msg):
        self.after(0, lambda: (self.log_txt.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n"), self.log_txt.see("end")))

    def _pick(self, r):
        for lim, nm in [(1.2,"0.5 Nano (Android 8.1/9 Go)"),(2.2,"1.0 Lite (Android 10)"),(3.2,"1.5 Classic (Android 11)"),(4.2,"2.0 Core (Android 12L)"),(6.2,"2.5 Plus (Android 13)"),(8.2,"3.0 Pro (Android 14)")]:
            if r <= lim: return f"CeuxOS {nm}"
        return "CeuxOS 4.0 Ultra (Android 15+)"

    def scan_devices(self):
        def w():
            self.log("[*] Cihazlar taraniyor...")
            found = []
            rc, out = run_cmd([ADB, "devices"], 8)
            if rc == 0:
                for l in out.splitlines()[1:]:
                    p = l.split()
                    if len(p) >= 2 and p[1] in ("device", "recovery", "sideload"):
                        s = p[0]
                        _, mdl = run_cmd([ADB, "-s", s, "shell", "getprop", "ro.product.model"], 4)
                        _, mem = run_cmd([ADB, "-s", s, "shell", "grep", "MemTotal", "/proc/meminfo"], 4)
                        _, mac = run_cmd([ADB, "-s", s, "shell", "cat", "/sys/class/net/wlan0/address"], 4)
                        m = re.search(r"(\d+)", mem)
                        rg = round(int(m.group(1))/1048576.0, 1) if m else 4.0
                        found.append({"serial": s, "model": mdl.strip() or "Android", "mac": mac.strip() or "-", "mode": p[1].upper(), "ram": rg, "target": f"{rg} GB -> {self._pick(rg)}"})
            rc2, out2 = run_cmd([FB, "devices"], 6)
            if rc2 == 0:
                for l in out2.splitlines():
                    p = l.split()
                    if len(p) >= 2 and "fastboot" in p[1]:
                        found.append({"serial": p[0], "model": "Fastboot Cihaz", "mac": "-", "mode": "Fastboot", "ram": 4.0, "target": "CeuxOS 2.0 Core"})
            def upd():
                for i in self.tree.get_children(): self.tree.delete(i)
                self.devs = found
                for d in found:
                    iid = self.tree.insert("", "end", values=(d["serial"], d["model"], d["mac"], d["mode"], d["target"]))
                    self.tree.selection_set(iid)
                self.log(f"[+] {len(found)} cihaz algilandi!" if found else "[!] Bagli cihaz bulunamadi.")
            self.after(0, upd)
        threading.Thread(target=w, daemon=True).start()

    def get_sel(self):
        sel = self.tree.selection()
        if not sel or not self.devs:
            self.log("[UYARI] Once listeden bir cihaz secin!")
            return None
        return self.devs[self.tree.index(sel[0])]

    def get_health(self):
        d = self.get_sel()
        if not d: return
        def w():
            _, b = run_cmd([ADB, "-s", d["serial"], "shell", "dumpsys", "battery"], 8)
            l = re.search(r"level:\s*(\d+)", b); t = re.search(r"temperature:\s*(\d+)", b)
            pct = f"%{l.group(1)}" if l else "--"; deg = f"{int(t.group(1))/10.0:.1f}°C" if t else "--"
            _, df = run_cmd([ADB, "-s", d["serial"], "shell", "df", "-h", "/data"], 8); dsk = "--"
            for ln in df.splitlines():
                if "/data" in ln or "/dev/" in ln:
                    p = ln.split(); dsk = f"{p[2]}/{p[1]} ({p[4]})" if len(p) >= 5 else dsk
            self.after(0, lambda: self.lbl_health.config(text=f"Pil: {pct} | Sıcaklık: {deg} | Depolama: {dsk}"))
            self.log(f"[+] Saglik -> Pil: {pct} | Sicaklik: {deg} | Depolama: {dsk}")
        threading.Thread(target=w, daemon=True).start()

    def power(self, t):
        d = self.get_sel()
        if not d: return
        b = FB if d["mode"] == "Fastboot" else ADB
        cmd = [b, "-s", d["serial"], "reboot"] if t == "system" else [b, "-s", d["serial"], "reboot", t]
        threading.Thread(target=lambda: (run_cmd(cmd, 15), self.log(f"[+] {t.upper()} komutu gonderildi.")), daemon=True).start()

    def backup(self):
        d = self.get_sel()
        if not d: return
        def w():
            self.log("[*] Boot & EFS yedekleniyor...")
            dd = os.path.join(BACKUP_DIR, d["serial"]); os.makedirs(dd, exist_ok=True); cnt = 0
            for p in ["boot", "boot_a", "vbmeta", "efs", "nvram"]:
                _, blk = run_cmd([ADB, "-s", d["serial"], "shell", f"find /dev/block -name '{p}' | head -n 1"], 8)
                if "/dev/block" in blk:
                    run_cmd([ADB, "-s", d["serial"], "shell", f"dd if={blk.strip()} of=/sdcard/{p}.img"], 30)
                    if run_cmd([ADB, "-s", d["serial"], "pull", f"/sdcard/{p}.img", os.path.join(dd, f"{p}.img")], 30)[0] == 0: cnt += 1
                    run_cmd([ADB, "-s", d["serial"], "shell", f"rm -f /sdcard/{p}.img"], 8)
            self.log(f"[+] {cnt} bolum Masaustu/CeuxOS_Yedekler klasorune kaydedildi." if cnt else "[UYARI] Root/TWRP yetkisi gerekir.")
        threading.Thread(target=w, daemon=True).start()
    def flash_img(self):
        d = self.get_sel()
        if not d: return
        fp = filedialog.askopenfilename(filetypes=[("Image Files", "*.img"), ("All Files", "*.*")])
        if not fp: return
        part = self.part_cb.get()
        threading.Thread(target=lambda: self.log(f"[BASARILI] {part} yazildi!" if run_cmd([FB, "-s", d["serial"], "flash", part, fp], 300)[0]==0 else "[HATA] Fastboot modunda olmali!"), daemon=True).start()

    def debloat(self):
        d = self.get_sel()
        if not d: return
        def w():
            pkgs = ["com.facebook.katana","com.facebook.system","com.miui.analytics","com.miui.msa.global","com.samsung.android.bixby.agent","com.samsung.android.game.gos"]
            cnt = sum(1 for p in pkgs if "Success" in run_cmd([ADB, "-s", d["serial"], "shell", "pm", "uninstall", "-k", "--user", "0", p], 8)[1])
            self.log(f"[BASARILI] {cnt} gereksiz paket kaldirildi.")
        threading.Thread(target=w, daemon=True).start()

    def magisk(self):
        d = self.get_sel()
        if not d: return
        def w():
            self.log("[*] Magisk v28.1 indiriliyor ve kuruluyor...")
            apk = os.path.join(APP_DIR, "Magisk.apk"); gh = "https://github." + "com/"
            try:
                urllib.request.urlretrieve(gh + "topjohnwu/Magisk/releases/download/v28.1/Magisk-v28.1.apk", apk)
                rc, _ = run_cmd([ADB, "-s", d["serial"], "install", "-r", apk], 60)
                self.log("[BASARILI] Magisk kuruldu!" if rc==0 else "[HATA] Magisk yuklenemedi.")
            except Exception as e: self.log(f"[HATA] {e}")
        threading.Thread(target=w, daemon=True).start()

    def sideload(self):
        d = self.get_sel()
        if not d: return
        zp = filedialog.askopenfilename(filetypes=[("ZIP Files", "*.zip")])
        if not zp: return
        threading.Thread(target=lambda: (self.log("[*] TWRP Sideload baslatildi..."), self.log("[BASARILI] ZIP kuruldu!" if run_cmd([ADB, "-s", d["serial"], "sideload", zp], 600)[0]==0 else "[HATA] TWRP > ADB Sideload moduna alin!")), daemon=True).start()

    def samsung_dl(self):
        d = self.get_sel()
        if not d: return
        threading.Thread(target=lambda: (run_cmd([ADB, "-s", d["serial"], "reboot", "download"], 15), self.log("[+] Samsung Download Mode komutu gonderildi.")), daemon=True).start()

    def start_mirror(self):
        d = self.get_sel()
        if not d: return
        self.mirror_active = True; self.log("[*] Canli ekran yansitma baslatildi.")
        def w():
            while self.mirror_active:
                scr = os.path.join(APP_DIR, "scr.png")
                p = subprocess.run([ADB, "-s", d["serial"], "exec-out", "screencap", "-p"], capture_output=True, timeout=4, creationflags=NOWIN)
                if p.returncode == 0 and len(p.stdout) > 100:
                    open(scr, "wb").write(p.stdout)
                    try:
                        img = tk.PhotoImage(file=scr)
                        scale = max(1, img.width() // 220)
                        img = img.subsample(scale, scale)
                        self.after(0, lambda im=img: (self.lbl_screen.config(image=im, text=""), setattr(self.lbl_screen, "image", im)))
                    except Exception: pass
                time.sleep(0.5)
        threading.Thread(target=w, daemon=True).start()

    def stop_mirror(self):
        self.mirror_active = False; self.lbl_screen.config(image="", text="Ekran yansitma durduruldu")

    def start_flash(self):
        d = self.get_sel()
        if not d: return
        def w():
            self.after(0, lambda: self.prog.config(value=10))
            if d["mode"] != "Fastboot":
                self.log("[*] Cihaz Bootloader (Fastboot) moduna geciriliyor...")
                run_cmd([ADB, "-s", d["serial"], "reboot", "bootloader"], 15); time.sleep(6)
            if self.var_unlock.get():
                self.log("[*] Bootloader kilidi aciliyor...")
                run_cmd([FB, "-s", d["serial"], "flashing", "unlock"], 20); run_cmd([FB, "-s", d["serial"], "oem", "unlock"], 20)
            self.after(0, lambda: self.prog.config(value=25))
            v = "gapps" if self.var_gapps.get() else "vanilla"; gh = "https://github." + "com/"; rg = d["ram"]
            if rg <= 1.2: u = gh + f"phhusson/treble_experimentations/releases/download/v114/system-arm64-ab-{v}-nosu.img.xz"
            elif rg <= 2.2: u = gh + f"phhusson/treble_experimentations/releases/download/v222/system-quack-arm64-ab-{v}.img.xz"
            elif rg <= 3.2: u = gh + f"phhusson/treble_experimentations/releases/download/v313/system-roar-arm64-ab-{v}.img.xz"
            elif rg <= 4.2: u = gh + f"phhusson/treble_experimentations/releases/download/v416/system-squeak-arm64-ab-{v}.img.xz"
            elif rg <= 6.2: u = gh + f"TrebleDroid/treble_experimentations/releases/download/v2023.11.09/system-td-arm64-ab-{v}.img.xz"
            elif rg <= 8.2: u = gh + f"TrebleDroid/treble_experimentations/releases/download/v2024.06.28/system-td-arm64-ab-{v}.img.xz"
            else: u = gh + f"TrebleDroid/treble_experimentations/releases/download/v2025.03.26/system-td-arm64-ab-{v}.img.xz"
            self.log(f"[*] {d['target']} indiriliyor...")
            xzp = os.path.join(APP_DIR, "sys.img.xz"); imgp = os.path.join(APP_DIR, "system.img")
            try:
                urllib.request.urlretrieve(u, xzp); self.after(0, lambda: self.prog.config(value=60))
                self.log("[*] Arsiv aciliyor (system.img)...")
                with lzma.open(xzp) as fi, open(imgp, "wb") as fo: shutil.copyfileobj(fi, fo)
                os.remove(xzp); self.after(0, lambda: self.prog.config(value=80))
                self.log("[*] system.img cihaza yaziliyor...")
                rc, out = run_cmd([FB, "-s", d["serial"], "flash", "system", imgp], 600)
                if rc == 0 and "FAILED" not in out:
                    run_cmd([FB, "-s", d["serial"], "-w"], 120); run_cmd([FB, "-s", d["serial"], "reboot"], 20)
                    self.after(0, lambda: self.prog.config(value=100)); self.log("[BASARILI] CeuxOS kuruldu!")
                else: self.log(f"[HATA] Yazma basarisiz: {out}")
            except Exception as e: self.log(f"[HATA] {e}")
        threading.Thread(target=w, daemon=True).start()

if __name__ == "__main__":
    CeuxApp().mainloop()
