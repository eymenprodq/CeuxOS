import os, sys, re, shutil, subprocess, threading, urllib.request, lzma, time, ctypes
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

import customtkinter as ctk
from tkinter import ttk, filedialog
from PIL import Image

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "CeuxOS_FlashTool")
BACKUP_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS_Yedekler")
os.makedirs(APP_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)

PT_SRC = os.path.join(BASE, "platform-tools")
PT = os.path.join(APP_DIR, "platform-tools")
if os.path.isdir(PT_SRC) and not os.path.isfile(os.path.join(PT, "adb.exe")):
    try:
        shutil.copytree(PT_SRC, PT, dirs_exist_ok=True)
    except Exception:
        PT = PT_SRC

ADB = os.path.join(PT, "adb.exe")
FB = os.path.join(PT, "fastboot.exe")

def run_cmd(args, timeout=60):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN, encoding="utf-8", errors="replace")
        return p.returncode, ((p.stdout or "") + "\n" + (p.stderr or "")).strip()
    except Exception as e:
        return 127, str(e)

class CeuxApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("CeuxOS Flash Tool v7.0 Ultimate")
        self.geometry("1120x740")
        self.configure(fg_color="#070d0a")
        self.devs = []
        self.mirror_active = False
        self._build_ui()
        self.after(300, self.scan_devices)

    def _build_ui(self):
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=16, pady=16)

        right = ctk.CTkFrame(self, fg_color="#0d1612", width=270, corner_radius=20, border_width=1, border_color="#1e3a2f")
        right.pack(side="right", fill="y", padx=(0, 16), pady=16)
        right.pack_propagate(False)

        top = ctk.CTkFrame(left, fg_color="#0d1612", corner_radius=14, border_width=1, border_color="#1e3a2f")
        top.pack(fill="x")
        ctk.CTkLabel(top, text="CeuxOS", text_color="#00ff66", font=("Segoe UI", 22, "bold")).pack(side="left", padx=(16, 4), pady=12)
        ctk.CTkLabel(top, text="Flash Tool v7.0 Ultimate", text_color="#94a3b8", font=("Segoe UI", 13)).pack(side="left", pady=12)
        ctk.CTkButton(top, text="Cihazlari Yenile", fg_color="#0284c7", hover_color="#0369a1", corner_radius=10, font=("Segoe UI", 12, "bold"), command=self.scan_devices).pack(side="right", padx=14)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", background="#0d1612", foreground="#f8fafc", fieldbackground="#0d1612", rowheight=30, borderwidth=0, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background="#13221c", foreground="#00ff66", font=("Segoe UI", 10, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", "#065f46")])

        t_box = ctk.CTkFrame(left, fg_color="#0d1612", corner_radius=14, border_width=1, border_color="#1e3a2f")
        t_box.pack(fill="x", pady=10)
        self.tree = ttk.Treeview(t_box, columns=("serial","model","mac","mode","target"), show="headings", height=3)
        for c, h, w in [("serial","Seri No",110),("model","Model",140),("mac","MAC Adresi",135),("mode","Mod",80),("target","RAM / Hedef Surum",240)]:
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w)
        self.tree.pack(fill="x", padx=8, pady=8)

        opt_f = ctk.CTkFrame(left, fg_color="transparent")
        opt_f.pack(fill="x", pady=2)
        self.var_gapps = ctk.BooleanVar(value=True)
        self.var_unlock = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(opt_f, text="Google Play (GApps) Kur", variable=self.var_gapps, fg_color="#00ff66", text_color="#f8fafc", font=("Segoe UI", 12, "bold")).pack(side="left", padx=(4, 24))
        ctk.CTkCheckBox(opt_f, text="Bootloader Kilidi Kapaliysa Ac", variable=self.var_unlock, fg_color="#00ff66", text_color="#f8fafc", font=("Segoe UI", 12, "bold")).pack(side="left")

        pro_f = ctk.CTkFrame(left, fg_color="#0d1612", corner_radius=14, border_width=1, border_color="#1e3a2f")
        pro_f.pack(fill="x", pady=10)
        h_row = ctk.CTkFrame(pro_f, fg_color="transparent")
        h_row.pack(fill="x", padx=12, pady=(10, 6))
        self.lbl_health = ctk.CTkLabel(h_row, text="Pil: --  |  Sicaklik: --  |  Depolama: --", text_color="#00ff66", font=("Segoe UI", 12, "bold"))
        self.lbl_health.pack(side="left")
        ctk.CTkButton(h_row, text="Saglik Oku", width=95, height=28, fg_color="#1e293b", hover_color="#334155", corner_radius=8, font=("Segoe UI", 11, "bold"), command=self.get_health).pack(side="right")

        r1 = ctk.CTkFrame(pro_f, fg_color="transparent")
        r1.pack(fill="x", padx=10, pady=4)
        for txt, fg, hov, cmd in [("Sistem Reboot","#334155","#475569",lambda:self.power("system")), ("Recovery Modu","#0284c7","#0369a1",lambda:self.power("recovery")), ("Fastboot Modu","#d97706","#b45309",lambda:self.power("bootloader")), ("Boot/EFS Yedek","#059669","#047857",self.backup)]:
            ctk.CTkButton(r1, text=txt, fg_color=fg, hover_color=hov, corner_radius=8, height=32, font=("Segoe UI", 11, "bold"), command=cmd).pack(side="left", expand=True, fill="x", padx=3)

        r2 = ctk.CTkFrame(pro_f, fg_color="transparent")
        r2.pack(fill="x", padx=10, pady=(4, 10))
        self.part_cb = ctk.CTkComboBox(r2, values=["recovery", "boot", "system", "vbmeta"], width=115, height=32, corner_radius=8)
        self.part_cb.set("recovery")
        self.part_cb.pack(side="left", padx=3)
        for txt, fg, hov, cmd in [("Dosya Sec & Yaz","#4f46e5","#4338ca",self.flash_img), ("Bloatware Sil","#dc2626","#b91c1c",self.debloat), ("Magisk Root","#16a34a","#15803d",self.magisk), ("TWRP Sideload (.ZIP)","#0d9488","#0f766e",self.sideload), ("Samsung Download","#1d4ed8","#1e40af",self.samsung_dl)]:
            ctk.CTkButton(r2, text=txt, fg_color=fg, hover_color=hov, corner_radius=8, height=32, font=("Segoe UI", 11, "bold"), command=cmd).pack(side="left", expand=True, fill="x", padx=3)

        self.log_txt = ctk.CTkTextbox(left, fg_color="#050907", text_color="#cbd5e1", font=("Consolas", 11), corner_radius=12, border_width=1, border_color="#1e3a2f")
        self.log_txt.pack(fill="both", expand=True, pady=(0, 8))

        self.prog = ctk.CTkProgressBar(left, height=10, corner_radius=99, progress_color="#00ff66")
        self.prog.set(0)
        self.prog.pack(fill="x", pady=(0, 10))
        self.btn_flash = ctk.CTkButton(left, text="SECILI CIHAZA CEUXOS KUR", fg_color="#00ff66", hover_color="#00cc52", text_color="#022c22", height=44, corner_radius=12, font=("Segoe UI", 14, "bold"), command=self.start_flash)
        self.btn_flash.pack(fill="x")

        m_top = ctk.CTkFrame(right, fg_color="transparent")
        m_top.pack(fill="x", padx=12, pady=(12, 6))
        ctk.CTkLabel(m_top, text="CANLI EKRAN", text_color="#f8fafc", font=("Segoe UI", 11, "bold")).pack(side="left")
        ctk.CTkButton(m_top, text="Kapat", width=48, height=24, fg_color="#ef4444", hover_color="#dc2626", corner_radius=6, font=("Segoe UI", 10, "bold"), command=self.stop_mirror).pack(side="right", padx=2)
        ctk.CTkButton(m_top, text="Ac", width=42, height=24, fg_color="#00ff66", hover_color="#00cc52", text_color="#022c22", corner_radius=6, font=("Segoe UI", 10, "bold"), command=self.start_mirror).pack(side="right", padx=2)
        self.lbl_screen = ctk.CTkLabel(right, text="Cihazi secip\n'Ac' butonuna basin", text_color="#64748b", fg_color="#050907", corner_radius=14, font=("Segoe UI", 11))
        self.lbl_screen.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.lbl_screen.bind("<Button-1>", self.on_screen_click)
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
            pct = f"%{l.group(1)}" if l else "--"; deg = f"{int(t.group(1))/10.0:.1f} C" if t else "--"
            _, df = run_cmd([ADB, "-s", d["serial"], "shell", "df", "-h", "/data"], 8); dsk = "--"
            for ln in df.splitlines():
                if "/data" in ln or "/dev/" in ln:
                    p = ln.split(); dsk = f"{p[2]}/{p[1]} ({p[4]})" if len(p) >= 5 else dsk
            self.after(0, lambda: self.lbl_health.configure(text=f"Pil: {pct}  |  Sicaklik: {deg}  |  Depolama: {dsk}"))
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
        self.mirror_active = True
        self._mirror_serial = d["serial"]
        self._orig_size = (1080, 2400)
        self._disp_size = (230, 500)
        self.log("[*] Canli ekran yansitma baslatildi (Ekrana tiklayarak kontrol edebilirsiniz).")
        def w():
            scr = os.path.join(APP_DIR, "scr.png")
            while self.mirror_active:
                try:
                    run_cmd([ADB, "-s", d["serial"], "shell", "screencap", "-p", "/sdcard/.ceux_sc.png"], 5)
                    rc, _ = run_cmd([ADB, "-s", d["serial"], "pull", "/sdcard/.ceux_sc.png", scr], 5)
                    if rc == 0 and os.path.isfile(scr) and os.path.getsize(scr) > 200:
                        pil_img = Image.open(scr)
                        pil_img.load()
                        self._orig_size = (pil_img.width, pil_img.height)
                        ratio = min(240 / pil_img.width, 550 / pil_img.height)
                        nw, nh = max(1, int(pil_img.width * ratio)), max(1, int(pil_img.height * ratio))
                        self._disp_size = (nw, nh)
                        c_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(nw, nh))
                        self.after(0, lambda im=c_img: self.lbl_screen.configure(image=im, text=""))
                except Exception:
                    pass
                time.sleep(0.35)
            run_cmd([ADB, "-s", d["serial"], "shell", "rm", "-f", "/sdcard/.ceux_sc.png"], 5)
        threading.Thread(target=w, daemon=True).start()

    def stop_mirror(self):
        self.mirror_active = False
        self.lbl_screen.configure(image=None, text="Ekran yansitma durduruldu")

    def on_screen_click(self, event):
        if not self.mirror_active or not hasattr(self, "_mirror_serial"): return
        ow, oh = self._orig_size
        dw, dh = self._disp_size
        lbl_w, lbl_h = self.lbl_screen.winfo_width(), self.lbl_screen.winfo_height()
        off_x = max(0, (lbl_w - dw) // 2)
        off_y = max(0, (lbl_h - dh) // 2)
        rx = int(((event.x - off_x) / max(1, dw)) * ow)
        ry = int(((event.y - off_y) / max(1, dh)) * oh)
        if 0 <= rx <= ow and 0 <= ry <= oh:
            threading.Thread(target=lambda: run_cmd([ADB, "-s", self._mirror_serial, "shell", "input", "tap", str(rx), str(ry)], 5), daemon=True).start()

    def start_flash(self):
        d = self.get_sel()
        if not d: return
        self.btn_flash.configure(state="disabled", text="KURULUM DEVAM EDIYOR...")
        def w():
            try:
                self.after(0, lambda: self.prog.set(0.1))
                if d["mode"] == "RECOVERY":
                    self.log("[*] Cihaz TWRP Recovery modunda algilandi.")
                elif d["mode"] != "Fastboot":
                    self.log("[*] Cihaz Bootloader (Fastboot) moduna geciriliyor...")
                    run_cmd([ADB, "-s", d["serial"], "reboot", "bootloader"], 15)
                    time.sleep(6)

                if d["mode"] != "RECOVERY" and self.var_unlock.get():
                    self.log("[*] Bootloader kilidi kontrol ediliyor...")
                    run_cmd([FB, "-s", d["serial"], "flashing", "unlock"], 15)
                    run_cmd([FB, "-s", d["serial"], "oem", "unlock"], 15)

                self.after(0, lambda: self.prog.set(0.25))
                v = "gapps" if self.var_gapps.get() else "vanilla"
                gh = "https://github." + "com/"
                rg = d["ram"]
                if rg <= 1.2: u = gh + f"phhusson/treble_experimentations/releases/download/v114/system-arm64-ab-{v}-nosu.img.xz"
                elif rg <= 2.2: u = gh + f"phhusson/treble_experimentations/releases/download/v222/system-quack-arm64-ab-{v}.img.xz"
                elif rg <= 3.2: u = gh + f"phhusson/treble_experimentations/releases/download/v313/system-roar-arm64-ab-{v}.img.xz"
                elif rg <= 4.2: u = gh + f"phhusson/treble_experimentations/releases/download/v416/system-squeak-arm64-ab-{v}.img.xz"
                elif rg <= 6.2: u = gh + f"TrebleDroid/treble_experimentations/releases/download/v2023.11.09/system-td-arm64-ab-{v}.img.xz"
                elif rg <= 8.2: u = gh + f"TrebleDroid/treble_experimentations/releases/download/v2024.06.28/system-td-arm64-ab-{v}.img.xz"
                else: u = gh + f"TrebleDroid/treble_experimentations/releases/download/v2025.03.26/system-td-arm64-ab-{v}.img.xz"

                xzp = os.path.join(APP_DIR, "sys.img.xz")
                imgp = os.path.join(APP_DIR, "system.img")
                self.log(f"[*] {d['target']} indiriliyor...")
                urllib.request.urlretrieve(u, xzp)
                self.after(0, lambda: self.prog.set(0.6))

                self.log("[*] Arsiv aciliyor (system.img)...")
                with lzma.open(xzp) as fi, open(imgp, "wb") as fo:
                    shutil.copyfileobj(fi, fo)
                os.remove(xzp)
                self.after(0, lambda: self.prog.set(0.75))

                # TWRP Recovery modundaysa doğrudan telefona push et
                if d["mode"] == "RECOVERY":
                    self.log("[*] TWRP modunda system.img telefon hafizasina aktariliyor...")
                    rc_p, out_p = run_cmd([ADB, "-s", d["serial"], "push", imgp, "/sdcard/ceuxos_system.img"], 300)
                    if rc_p == 0:
                        self.after(0, lambda: self.prog.set(1.0))
                        self.log("[BASARILI] Dosya /sdcard/ceuxos_system.img olarak atildi! TWRP > Install Image > System Image secip kurun.")
                    else:
                        self.log(f"[HATA] TWRP dosya aktarimi basarisiz: {out_p}")
                    return

                # vbmeta dogrulamasini otomatik kapat ('system has been destroyed' onleyici)
                self.log("[*] vbmeta dogrulama kilidi devre disi birakiliyor...")
                vbp = os.path.join(APP_DIR, "vbmeta_disabled.img")
                vb = bytearray(4096)
                vb[0:4] = b"AVB0"
                vb[123] = 3
                open(vbp, "wb").write(vb)
                run_cmd([FB, "-s", d["serial"], "--disable-verity", "--disable-verification", "flash", "vbmeta", vbp], 20)

                # Dinamik super bolumu kontrolu
                _, sup_chk = run_cmd([FB, "-s", d["serial"], "getvar", "is-logical:system"], 10)
                if "yes" not in sup_chk.lower():
                    self.log("[UYARI] Bu cihazda dinamik 'super' bolumu yok (eski tip bolumleme).")
                    self.log("[BILGI] Cihaza TWRP yukleyip Recovery modunda 'Cihazlari Yenile' diyerek tek tikla kurabilirsiniz!")
                    self.log(f"[BILGI] Hazir imaj dosyasi: {imgp}")
                    return

                self.after(0, lambda: self.prog.set(0.85))
                self.log("[*] system.img cihaza yaziliyor...")
                rc, out = run_cmd([FB, "-s", d["serial"], "flash", "system", imgp], 600)
                if rc == 0 and "FAILED" not in out:
                    run_cmd([FB, "-s", d["serial"], "-w"], 120)
                    run_cmd([FB, "-s", d["serial"], "reboot"], 20)
                    self.after(0, lambda: self.prog.set(1.0))
                    self.log("[BASARILI] CeuxOS kuruldu ve cihaz yeniden baslatildi!")
                else:
                    self.log(f"[HATA] Yazma basarisiz: {out}")
            except Exception as e:
                self.log(f"[HATA] {e}")
            finally:
                self.after(0, lambda: self.btn_flash.configure(state="normal", text="SECILI CIHAZA CEUXOS KUR"))
        threading.Thread(target=w, daemon=True).start()

if __name__ == "__main__":
    CeuxApp().mainloop()
