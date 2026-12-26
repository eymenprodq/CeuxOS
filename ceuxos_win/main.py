import os, sys, re, json, shutil, subprocess, threading, urllib.request, lzma, time, ctypes, webbrowser
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

import customtkinter as ctk
from tkinter import ttk, filedialog, messagebox
from PIL import Image

try:
    import ceux_vault
    LOCKED_KEY = ceux_vault.get_key()
except Exception:
    LOCKED_KEY = ""

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

APP_VERSION = "v8.0-Pro"
REPO_API = "https://github.com"
RELEASES_PAGE = "https://github.com"
GROQ_API_URL = "https://groq.com"
GROQ_MODEL_NAME = "openai/gpt-oss-120b"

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
        self.title("CeuxOS Flash Tool v8.0 Pro")
        self.geometry("1360x750")
        self.configure(fg_color="#070d0a")
        self.devs = []
        self.chat_history = []
        self.latest_url = RELEASES_PAGE
        self.mirror_active = False
        self._build_ui()
        self.after(300, self.scan_devices)
        threading.Thread(target=self._check_update, daemon=True).start()

    def _build_ui(self):
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=16, pady=16)

        chat_col = ctk.CTkFrame(self, fg_color="#0d1612", width=310, corner_radius=20, border_width=1, border_color="#1e3a2f")
        chat_col.pack(side="right", fill="y", padx=(0, 16), pady=16)
        chat_col.pack_propagate(False)

        c_top = ctk.CTkFrame(chat_col, fg_color="transparent")
        c_top.pack(fill="x", padx=12, pady=(12, 4))
        ctk.CTkLabel(c_top, text="CEUXOS ASISTAN", text_color="#00ff66", font=("Segoe UI", 12, "bold")).pack(side="left")

        self.chat_box = ctk.CTkTextbox(chat_col, fg_color="#050907", text_color="#e2e8f0", font=("Segoe UI", 11), corner_radius=12, border_width=1, border_color="#1e3a2f", wrap="word")
        self.chat_box.pack(fill="both", expand=True, padx=10, pady=4)
        self.chat_box.insert("end", "Asistan: Merhaba! Telefonunla ilgili her seyi sorabilir veya 'Fastboota al', 'Recovery ac', 'Saglik oku' diyebilirsin.\n\n")

        c_inp = ctk.CTkFrame(chat_col, fg_color="transparent")
        c_inp.pack(fill="x", padx=10, pady=(4, 10))
        self.ent_chat = ctk.CTkEntry(c_inp, placeholder_text="Mesaj veya komut yaz...", height=32, fg_color="#050907", border_color="#1e3a2f", font=("Segoe UI", 11))
        self.ent_chat.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.ent_chat.bind("<Return>", lambda e: self.send_chat())
        ctk.CTkButton(c_inp, text="Gonder", width=62, height=32, fg_color="#00ff66", hover_color="#00cc52", text_color="#022c22", font=("Segoe UI", 11, "bold"), command=self.send_chat).pack(side="right")

        right = ctk.CTkFrame(self, fg_color="#0d1612", width=250, corner_radius=20, border_width=1, border_color="#1e3a2f")
        right.pack(side="right", fill="y", padx=(0, 12), pady=16)
        right.pack_propagate(False)

        top = ctk.CTkFrame(left, fg_color="#0d1612", corner_radius=14, border_width=1, border_color="#1e3a2f")
        top.pack(fill="x")
        ctk.CTkLabel(top, text="CeuxOS", text_color="#00ff66", font=("Segoe UI", 22, "bold")).pack(side="left", padx=(16, 4), pady=12)
        ctk.CTkLabel(top, text="Flash Tool v8.0 Pro", text_color="#94a3b8", font=("Segoe UI", 13)).pack(side="left", pady=12)
        ctk.CTkButton(top, text="Cihazlari Yenile", fg_color="#0284c7", hover_color="#0369a1", corner_radius=10, font=("Segoe UI", 12, "bold"), command=self.scan_devices).pack(side="right", padx=14)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", background="#0d1612", foreground="#f8fafc", fieldbackground="#0d1612", rowheight=30, borderwidth=0, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background="#13221c", foreground="#00ff66", font=("Segoe UI", 10, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", "#065f46")])

        t_box = ctk.CTkFrame(left, fg_color="#0d1612", corner_radius=14, border_width=1, border_color="#1e3a2f")
        t_box.pack(fill="x", pady=10)
        self.tree = ttk.Treeview(t_box, columns=("serial","model","mac","mode","target"), show="headings", height=3)
        for c, h, w in [("serial","Seri No",105),("model","Model",130),("mac","MAC Adresi",125),("mode","Mod",75),("target","RAM / Hedef Surum",220)]:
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
        self.part_cb = ctk.CTkComboBox(r2, values=["recovery", "boot", "system", "vbmeta"], width=110, height=32, corner_radius=8)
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

    def _check_update(self):
        try:
            req = urllib.request.Request(REPO_API, headers={"User-Agent": "CeuxOS-Pro"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.loads(r.read().decode("utf-8"))
                tag = data.get("tag_name", "").strip()
                self.latest_url = data.get("html_url", RELEASES_PAGE)
                if tag and tag != APP_VERSION:
                    def show_upd():
                        bar = ctk.CTkFrame(self, fg_color="#00ff66", height=32, corner_radius=0)
                        bar.pack(side="top", fill="x", before=self.winfo_children()[0])
                        ctk.CTkLabel(bar, text=f"Yeni CeuxOS Flash Tool surumu yayinlandi: {tag} (Mevcut: {APP_VERSION})", text_color="#022c22", font=("Segoe UI", 11, "bold")).pack(side="left", padx=14)
                        ctk.CTkButton(bar, text="Simdi Indir", width=85, height=24, fg_color="#022c22", text_color="#00ff66", font=("Segoe UI", 10, "bold"), command=lambda: webbrowser.open(self.latest_url)).pack(side="right", padx=14, pady=4)
                    self.after(0, show_upd)
        except Exception:
            pass

    def _chat_append(self, who, msg):
        self.after(0, lambda: (self.chat_box.insert("end", f"{who}: {msg}\n\n"), self.chat_box.see("end")))

    def _query_assistant(self, user_prompt, is_error=False):
        k = LOCKED_KEY or os.environ.get("GROQ_API_KEY", "")
        if not k:
            return None
        try:
            sys_msg = (
                "Sen CeuxOS Flash Tool v8.0 Pro icinde calisan akilli sistem yoneticisisin. "
                "Kisa, net ve samimi Turkce cevap ver. Eger kullanici cihaz modunu degistirmeni, "
                "yeniden baslatmani, saglik okumani veya baglantiyi onarmani isterse cevabin sonuna "
                "su etiketlerden uygun olani ekle: [CMD:FASTBOOT], [CMD:RECOVERY], [CMD:REBOOT], [CMD:HEALTH], [CMD:SCAN]."
            )
            msgs = [{"role": "system", "content": sys_msg}]
            if not is_error:
                msgs.extend(self.chat_history[-6:])
            msgs.append({"role": "user", "content": user_prompt[:1500]})
            body = json.dumps({"model": GROQ_MODEL_NAME, "messages": msgs, "temperature": 0.3, "max_tokens": 280}).encode("utf-8")
            req = urllib.request.Request(GROQ_API_URL, data=body, headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json", "User-Agent": "CeuxOS-Pro/8.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                ans = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()
                if not is_error:
                    self.chat_history.append({"role": "user", "content": user_prompt})
                    self.chat_history.append({"role": "assistant", "content": ans})
                return ans
        except Exception as e:
            self.log(f"[!] Asistan baglanti uyarisi: {e}")
            return None

    def send_chat(self):
        txt = self.ent_chat.get().strip()
        if not txt:
            return
        self.ent_chat.delete(0, "end")
        self._chat_append("Sen", txt)
        def w():
            dev_ctx = str(self.devs[0]) if self.devs else "Bagli cihaz yok"
            ans = self._query_assistant(f"Cihaz durumu: {dev_ctx}\nIstek: {txt}")
            if not ans:
                self._chat_append("Asistan", "Su an baglanti kurulamadi, internet baglantini kontrol et.")
                return
            clean = ans
            for tag, fn in [
                ("[CMD:FASTBOOT]", lambda: self.power("bootloader")),
                ("[CMD:RECOVERY]", lambda: self.power("recovery")),
                ("[CMD:REBOOT]", lambda: self.power("system")),
                ("[CMD:HEALTH]", self.get_health),
                ("[CMD:SCAN]", self.scan_devices),
            ]:
                if tag in clean:
                    clean = clean.replace(tag, "").strip()
                    self.after(100, fn)
            self._chat_append("Asistan", clean)
        threading.Thread(target=w, daemon=True).start()

    def log(self, msg):
        self.after(0, lambda: (self.log_box.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n"), self.log_box.see("end")))
        if "[HATA]" in msg:
            threading.Thread(target=lambda: self._auto_diagnose(msg), daemon=True).start()

    def _auto_diagnose(self, err_line):
        adv = self._query_assistant(f"Sistem hatasi algilandi: {err_line}", is_error=True)
        if adv:
            self._chat_append("Asistan (Otomatik Teshis)", adv)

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
                        mac_s = mac.strip() if (mac.strip() and "denied" not in mac.lower()) else "Korumali"
                        found.append({"serial": s, "model": mdl.strip() or "Android", "mac": mac_s, "mode": p[1].upper(), "ram": rg, "target": f"{rg} GB -> {self._pick(rg)}"})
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

    def _sel(self):
        s = self.tree.selection()
        if not s:
            if self.devs: return self.devs[0]
            self.log("[!] Lutfen listeden bir cihaz secin.")
            return None
        sn = str(self.tree.item(s[0], "values")[0])
        for d in self.devs:
            if d["serial"] == sn: return d
        return self.devs[0] if self.devs else None

    def get_health(self):
        d = self._sel()
        if not d or d["mode"] == "Fastboot":
            self.log("[!] Saglik okuma icin cihaz ADB modunda bagli olmalidir.")
            return
        def w():
            _, b = run_cmd([ADB, "-s", d["serial"], "shell", "dumpsys", "battery"], 5)
            _, df = run_cmd([ADB, "-s", d["serial"], "shell", "df", "-h", "/data"], 5)
            lvl = re.search(r"level:\s*(\d+)", b)
            tmp = re.search(r"temperature:\s*(\d+)", b)
            st = df.splitlines()[-1].split() if len(df.splitlines()) > 1 else []
            p_s = f"%{lvl.group(1)}" if lvl else "--"
            t_s = f"{int(tmp.group(1))/10:.1f}C" if tmp else "--"
            d_s = f"{st[3]} bos / {st[1]}" if len(st) >= 4 else "--"
            self.after(0, lambda: self.lbl_health.configure(text=f"Pil: {p_s}  |  Sicaklik: {t_s}  |  Depolama: {d_s}"))
            self.log(f"[+] Saglik -> Pil: {p_s}, Sicaklik: {t_s}, Depolama: {d_s}")
        threading.Thread(target=w, daemon=True).start()

    def power(self, m):
        d = self._sel()
        if not d: return
        def w():
            tool = FB if d["mode"] == "Fastboot" else ADB
            cmd = [tool, "-s", d["serial"], "reboot"] if m == "system" else [tool, "-s", d["serial"], "reboot", m]
            run_cmd(cmd, 15)
            self.log(f"[*] {m} komutu gonderildi.")
            time.sleep(3)
            self.scan_devices()
        threading.Thread(target=w, daemon=True).start()

    def backup(self):
        d = self._sel()
        if not d or d["mode"] == "Fastboot": return
        def w():
            self.log("[*] Boot ve EFS yedegi aliniyor...")
            for p in ["boot", "efs"]:
                run_cmd([ADB, "-s", d["serial"], "shell", "su", "-c", f"dd if=/dev/block/by-name/{p} of=/sdcard/{p}.img"], 20)
                run_cmd([ADB, "-s", d["serial"], "pull", f"/sdcard/{p}.img", os.path.join(BACKUP_DIR, f"{d['serial']}_{p}.img")], 20)
            self.log(f"[+] Yedekler Masaustu/CeuxOS_Yedekler klasorune kaydedildi.")
        threading.Thread(target=w, daemon=True).start()

    def flash_img(self):
        d = self._sel()
        if not d: return
        fp = filedialog.askopenfilename(filetypes=[("IMG Dosyasi", "*.img")])
        if not fp: return
        part = self.part_cb.get()
        def w():
            self.log(f"[*] {part} bolumune yaziliyor...")
            rc, out = run_cmd([FB, "-s", d["serial"], "flash", part, fp], 120)
            self.log(f"[+] {part} yazildi!" if rc == 0 else f"[HATA] {out}")
        threading.Thread(target=w, daemon=True).start()

    def debloat(self):
        d = self._sel()
        if not d or d["mode"] == "Fastboot": return
        def w():
            for pkg in ["com.miui.analytics", "com.miui.msa.global", "com.facebook.services", "com.facebook.system"]:
                run_cmd([ADB, "-s", d["serial"], "shell", "pm", "uninstall", "-k", "--user", "0", pkg], 8)
            self.log("[+] Gereksiz sistem uygulamalari temizlendi.")
        threading.Thread(target=w, daemon=True).start()

    def magisk(self):
        d = self._sel()
        if not d: return
        def w():
            self.log("[*] Magisk indiriliyor...")
            mp = os.path.join(APP_DIR, "Magisk.zip")
            urllib.request.urlretrieve("https://github.com", mp)
            run_cmd([ADB, "-s", d["serial"], "push", mp, "/sdcard/Magisk.zip"], 30)
            self.log("[+] Magisk.zip /sdcard/ dizinine atildi. TWRP > Install ile kurabilirsiniz.")
        threading.Thread(target=w, daemon=True).start()

    def sideload(self):
        d = self._sel()
        if not d: return
        fp = filedialog.askopenfilename(filetypes=[("ZIP Paketi", "*.zip")])
        if not fp: return
        def w():
            self.log("[*] ZIP paketi telefona gonderiliyor...")
            rc, out = run_cmd([ADB, "-s", d["serial"], "push", fp, "/sdcard/"], 180)
            self.log("[+] ZIP /sdcard/ icine atildi!" if rc == 0 else f"[HATA] {out}")
        threading.Thread(target=w, daemon=True).start()

    def samsung_dl(self):
        self.log("[BILGI] Samsung Download modu icin telefonu kapatip Ses Acma + Ses Kisma basili tutarak USB baglayin.")

    def start_mirror(self):
        d = self._sel()
        if not d or d["mode"] == "Fastboot": return
        self.mirror_active = True
        def w():
            sp = os.path.join(APP_DIR, "scr.png")
            while self.mirror_active:
                rc, _ = run_cmd([ADB, "-s", d["serial"], "exec-out", "screencap", "-p"], 5)
                try:
                    p = subprocess.run([ADB, "-s", d["serial"], "exec-out", "screencap", "-p"], capture_output=True, timeout=5, creationflags=NOWIN)
                    if p.returncode == 0 and p.stdout:
                        with open(sp, "wb") as f: f.write(p.stdout)
                        im = Image.open(sp)
                        ctk_im = ctk.CTkImage(light_image=im, dark_image=im, size=(220, 460))
                        self.after(0, lambda i=ctk_im: self.lbl_screen.configure(image=i, text=""))
                except Exception:
                    pass
                time.sleep(0.6)
        threading.Thread(target=w, daemon=True).start()

    def stop_mirror(self):
        self.mirror_active = False
        self.lbl_screen.configure(image=None, text="Canli ekran durduruldu")

    def on_screen_click(self, ev):
        d = self._sel()
        if d and self.mirror_active:
            x = int(ev.x * (1080 / 220))
            y = int(ev.y * (2340 / 460))
            threading.Thread(target=lambda: run_cmd([ADB, "-s", d["serial"], "shell", "input", "tap", str(x), str(y)], 3), daemon=True).start()

    def start_flash(self):
        d = self._sel()
        if not d: return
        self.btn_flash.configure(state="disabled", text="KURULUYOR...")
        def w():
            try:
                if d["mode"] not in ("Fastboot", "RECOVERY"):
                    self.log("[*] Cihaz Bootloader moduna geciriliyor...")
                    run_cmd([ADB, "-s", d["serial"], "reboot", "bootloader"], 15)
                    time.sleep(6)

                if d["mode"] != "RECOVERY" and self.var_unlock.get():
                    run_cmd([FB, "-s", d["serial"], "flashing", "unlock"], 15)
                    run_cmd([FB, "-s", d["serial"], "oem", "unlock"], 15)

                self.after(0, lambda: self.prog.set(0.25))
                v = "gapps" if self.var_gapps.get() else "vanilla"
                gh = "https://github.com/"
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

                with lzma.open(xzp) as fi, open(imgp, "wb") as fo:
                    shutil.copyfileobj(fi, fo)
                os.remove(xzp)
                self.after(0, lambda: self.prog.set(0.75))

                if d["mode"] == "RECOVERY":
                    rc_p, out_p = run_cmd([ADB, "-s", d["serial"], "push", imgp, "/sdcard/ceuxos_system.img"], 300)
                    if rc_p == 0:
                        self.after(0, lambda: self.prog.set(1.0))
                        self.log("[BASARILI] /sdcard/ceuxos_system.img atildi! TWRP > Install Image ile kurun.")
                    else:
                        self.log(f"[HATA] TWRP aktarim hatasi: {out_p}")
                    return

                vbp = os.path.join(APP_DIR, "vbmeta_disabled.img")
                vb = bytearray(4096); vb[0:4] = b"AVB0"; vb[123] = 3
                open(vbp, "wb").write(vb)
                run_cmd([FB, "-s", d["serial"], "--disable-verity", "--disable-verification", "flash", "vbmeta", vbp], 20)

                _, sup_chk = run_cmd([FB, "-s", d["serial"], "getvar", "is-logical:system"], 10)
                if "yes" not in sup_chk.lower():
                    self.log("[UYARI] Bu cihazda dinamik 'super' bolumu yok. TWRP uzerinden cihaza ozel .zip ROM kurmaniz onerilir.")
                    return

                self.after(0, lambda: self.prog.set(0.85))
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
