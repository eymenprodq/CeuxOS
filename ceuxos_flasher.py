import os, sys, json, time, zipfile, urllib.request, subprocess, threading, webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP_VERSION = "v8.0-Pro"
GITHUB_REPO = "eymenprodq/CeuxOS"
API_LATEST = f"https://github.com{GITHUB_REPO}/releases/latest"
RELEASES_URL = f"https://github.com{GITHUB_REPO}/releases"
GROQ_URL = "https://groq.com"
GROQ_MODEL = "openai/gpt-oss-120b"

BASE_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "CeuxOS_FlashTool")
CFG_FILE = os.path.join(BASE_DIR, "config.json")
TOOLS_DIR = os.path.join(BASE_DIR, "platform-tools")
ADB_EXE = os.path.join(TOOLS_DIR, "adb.exe")
FASTBOOT_EXE = os.path.join(TOOLS_DIR, "fastboot.exe")
PT_URL = "https://google.com"

def run_cmd(cmd_list, timeout=25):
    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        p = subprocess.run(cmd_list, capture_output=True, text=True, timeout=timeout, startupinfo=si)
        return p.returncode, (p.stdout + "\n" + p.stderr).strip()
    except Exception as e:
        return -1, str(e)

class CeuxOSProApp:
    def __init__(self, root):
        self.root = root
        self.root.title("CeuxOS Flash Tool v8.0 Pro")
        self.root.geometry("1120x700")
        self.root.configure(bg="#090d0b")
        self.devices = []
        self.chat_history = []
        self.latest_url = RELEASES_URL
        self.api_key_var = tk.StringVar(value=self._load_key())
        self._build_ui()
        threading.Thread(target=self._bootstrap, daemon=True).start()
        threading.Thread(target=self._check_update, daemon=True).start()

    def _load_key(self):
        try:
            if os.path.exists(CFG_FILE):
                with open(CFG_FILE, "r", encoding="utf-8") as f:
                    return json.load(f).get("groq_key", "")
        except Exception:
            pass
        return os.environ.get("GROQ_API_KEY", "")

    def _save_key(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        with open(CFG_FILE, "w", encoding="utf-8") as f:
            json.dump({"groq_key": self.api_key_var.get().strip()}, f)
        self.log("[SİSTEM] API anahtarı kaydedildi.")

    def _build_ui(self):
        self.update_bar = tk.Frame(self.root, bg="#00c853", height=34)
        self.update_lbl = tk.Label(self.update_bar, text="", bg="#00c853", fg="#04130a", font=("Segoe UI", 9, "bold"))
        self.update_lbl.pack(side="left", padx=12, pady=5)
        self.update_btn = tk.Button(self.update_bar, text="Şimdi İndir", bg="#04130a", fg="#00ff73", font=("Segoe UI", 8, "bold"), relief="flat", padx=10, command=lambda: webbrowser.open(self.latest_url))
        self.update_btn.pack(side="right", padx=12, pady=4)

        top = tk.Frame(self.root, bg="#0e1612", pady=12, padx=16)
        top.pack(fill="x")
        tk.Label(top, text="CeuxOS Flash Tool", bg="#0e1612", fg="#f1f5f9", font=("Segoe UI", 16, "bold")).pack(side="left")
        tk.Label(top, text="  v8.0 Pro", bg="#0e1612", fg="#00ff73", font=("Segoe UI", 11, "bold")).pack(side="left", pady=(4, 0))
        tk.Button(top, text="Cihazları Yenile", bg="#16241d", fg="#00ff73", font=("Segoe UI", 9, "bold"), relief="flat", padx=12, pady=5, command=self.refresh_devices).pack(side="right")

        key_bar = tk.Frame(self.root, bg="#0c1310", padx=16, pady=6)
        key_bar.pack(fill="x", padx=16, pady=(6, 0))
        tk.Label(key_bar, text="API Key:", bg="#0c1310", fg="#94a3b8", font=("Segoe UI", 8)).pack(side="left")
        tk.Entry(key_bar, textvariable=self.api_key_var, show="*", bg="#050807", fg="#00ff73", insertbackground="#00ff73", relief="flat", width=46).pack(side="left", padx=8, ipady=3)
        tk.Button(key_bar, text="Kaydet", bg="#16241d", fg="#e2e8f0", font=("Segoe UI", 8), relief="flat", padx=10, pady=2, command=self._save_key).pack(side="left")

        body = tk.Frame(self.root, bg="#090d0b")
        body.pack(fill="both", expand=True, padx=12, pady=8)

        left = tk.Frame(body, bg="#090d0b")
        left.pack(side="left", fill="both", expand=True, padx=(4, 8))

        cols = ("serial", "mode", "model", "ram", "super", "tier")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", height=4)
        for c, h, w in [("serial", "Seri No", 110), ("mode", "Mod", 80), ("model", "Cihaz", 130), ("ram", "RAM", 65), ("super", "Bölüm", 105), ("tier", "Önerilen", 170)]:
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w, anchor="center")
        self.tree.pack(fill="x")

        ctrl = tk.Frame(left, bg="#0e1612", padx=10, pady=10)
        ctrl.pack(fill="x", pady=6)
        self.img_var = tk.StringVar()
        tk.Entry(ctrl, textvariable=self.img_var, bg="#090d0b", fg="#e2e8f0", insertbackground="#00ff73", relief="flat", width=36).pack(side="left", padx=4, ipady=4)
        tk.Button(ctrl, text="Dosya Seç", bg="#1e293b", fg="#f8fafc", relief="flat", padx=8, pady=4, command=self.pick_file).pack(side="left", padx=3)
        tk.Button(ctrl, text="Akıllı Onar", bg="#f59e0b", fg="#090d0b", font=("Segoe UI", 8, "bold"), relief="flat", padx=10, pady=4, command=self.auto_repair).pack(side="right")

        modes = tk.Frame(left, bg="#090d0b", pady=4)
        modes.pack(fill="x")
        tk.Button(modes, text="Bootloader", bg="#16241d", fg="#e2e8f0", relief="flat", padx=8, pady=5, command=lambda: self.switch_mode("bootloader")).pack(side="left", padx=2)
        tk.Button(modes, text="Recovery", bg="#16241d", fg="#e2e8f0", relief="flat", padx=8, pady=5, command=lambda: self.switch_mode("recovery")).pack(side="left", padx=2)
        tk.Button(modes, text="Başlat", bg="#16241d", fg="#e2e8f0", relief="flat", padx=8, pady=5, command=lambda: self.switch_mode("system")).pack(side="left", padx=2)
        tk.Button(modes, text="CEUXOS KUR", bg="#00e676", fg="#04130a", font=("Segoe UI", 9, "bold"), relief="flat", padx=14, pady=5, command=self.start_flash).pack(side="right")

        self.log_box = tk.Text(left, bg="#050807", fg="#a7f3d0", font=("Consolas", 8), relief="flat", wrap="word")
        self.log_box.pack(fill="both", expand=True, pady=(6, 0))

        right = tk.Frame(body, bg="#0e1612", width=360, padx=10, pady=10)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)
        tk.Label(right, text="CeuxOS Canlı Asistan", bg="#0e1612", fg="#00ff73", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.chat_box = tk.Text(right, bg="#050807", fg="#e2e8f0", font=("Segoe UI", 9), relief="flat", wrap="word")
        self.chat_box.pack(fill="both", expand=True, pady=8)
        self.chat_box.insert("end", "Asistan: Merhaba! Telefonunla ilgili her şeyi sorabilir veya 'Fastboota al', 'Onar' gibi komutlar verebilirsin.\n\n")

        inp_row = tk.Frame(right, bg="#0e1612")
        inp_row.pack(fill="x")
        self.chat_entry = tk.Entry(inp_row, bg="#050807", fg="#f8fafc", insertbackground="#00ff73", relief="flat")
        self.chat_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))
        self.chat_entry.bind("<Return>", lambda e: self.send_chat())
        tk.Button(inp_row, text="Gönder", bg="#00e676", fg="#04130a", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, pady=4, command=self.send_chat).pack(side="right")

    def log(self, msg):
        ts = time.strftime("%H:%M:%S")
        self.root.after(0, lambda: (self.log_box.insert("end", f"[{ts}] {msg}\n"), self.log_box.see("end")))

    def append_chat(self, sender, text):
        self.root.after(0, lambda: (self.chat_box.insert("end", f"{sender}: {text}\n\n"), self.chat_box.see("end")))

    def send_chat(self):
        msg = self.chat_entry.get().strip()
        if not msg:
            return
        self.chat_entry.delete(0, "end")
        self.append_chat("Sen", msg)
        threading.Thread(target=self._chat_worker, args=(msg,), daemon=True).start()

    def _chat_worker(self, user_msg):
        dev_info = str(self.devices[0]) if self.devices else "Bağlı cihaz yok"
        reply = self._ask_groq(f"Bağlı cihaz: {dev_info}\nKullanıcı mesajı: {user_msg}", is_chat=True)
        if not reply:
            self.append_chat("Asistan", "Üstteki kutucuğa geçerli bir API anahtarı girip Kaydet'e bastığında sohbet ve otonom yönetim aktif olur.")
            return
        clean = reply
        for tag, fn in [
            ("[FIX:ADB_RESTART]", self.auto_repair),
            ("[FIX:VBMETA]", self.auto_repair),
            ("[FIX:REBOOT_BOOTLOADER]", lambda: self.switch_mode("bootloader")),
            ("[FIX:REBOOT_RECOVERY]", lambda: self.switch_mode("recovery")),
            ("[FIX:REBOOT_SYSTEM]", lambda: self.switch_mode("system"))
        ]:
            if tag in clean:
                clean = clean.replace(tag, "").strip()
                self.root.after(100, fn)
        self.append_chat("Asistan", clean)

    def _ask_groq(self, prompt_text, is_chat=False):
        key = self.api_key_var.get().strip()
        if not key:
            return None
        try:
            sys_prompt = (
                "Sen CeuxOS Flash Tool v8.0 Pro içinde çalışan akıllı sistem asistanısın. "
                "Kullanıcıyla samimi, net ve kısa Türkçe sohbet et. Eğer kullanıcı cihazı yeniden başlatmanı, "
                "Fastboot/Bootloader'a almanı, Recovery'ye geçmeni veya hatayı onarmanı isterse cevabının en sonuna "
                "uygun etiketi ekle: [FIX:ADB_RESTART], [FIX:VBMETA], [FIX:REBOOT_BOOTLOADER], [FIX:REBOOT_RECOVERY], [FIX:REBOOT_SYSTEM]."
            )
            messages = [{"role": "system", "content": sys_prompt}]
            if is_chat:
                messages.extend(self.chat_history[-6:])
            messages.append({"role": "user", "content": prompt_text[:1500]})
            payload = json.dumps({
                "model": GROQ_MODEL,
                "messages": messages,
                "temperature": 0.4,
                "max_tokens": 300
            }).encode("utf-8")
            req = urllib.request.Request(GROQ_URL, data=payload, headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "User-Agent": "CeuxOS-Pro/8.0"
            })
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                ans = data["choices"][0]["message"]["content"].strip()
                if is_chat:
                    self.chat_history.append({"role": "user", "content": prompt_text})
                    self.chat_history.append({"role": "assistant", "content": ans})
                return ans
        except Exception as e:
            self.log(f"[SİSTEM] Bağlantı hatası: {e}")
            return None

    def _bootstrap(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        if not os.path.exists(ADB_EXE):
            self.log("[SİSTEM] Dahili Google ADB & Fastboot araçları indiriliyor...")
            try:
                zpath = os.path.join(BASE_DIR, "pt.zip")
                urllib.request.urlretrieve(PT_URL, zpath)
                with zipfile.ZipFile(zpath, "r") as zf:
                    zf.extractall(BASE_DIR)
                os.remove(zpath)
                self.log("[BAŞARILI] ADB ve Fastboot hazır.")
            except Exception as e:
                self.log(f"[HATA] Araçlar indirilemedi: {e}")
                return
        self.refresh_devices()

    def _check_update(self):
        try:
            req = urllib.request.Request(API_LATEST, headers={"User-Agent": "CeuxOS-Flasher"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.loads(r.read().decode("utf-8"))
                tag = data.get("tag_name", "").strip()
                self.latest_url = data.get("html_url", RELEASES_URL)
                if tag and tag != APP_VERSION:
                    self.root.after(0, lambda: (
                        self.update_lbl.config(text=f"Yeni sürüm mevcut: {tag} (Mevcut: {APP_VERSION})"),
                        self.update_bar.pack(fill="x", before=self.root.winfo_children()[1])
                    ))
                    self.log(f"[GÜNCELLEME] Yeni sürüm yayınlandı: {tag}")
        except Exception:
            pass

    def _recommend_tier(self, ram_gb):
        if ram_gb <= 1.0: return "CeuxOS 0.5 Nano (Android 8.1/9 Go)"
        if ram_gb <= 2.0: return "CeuxOS 1.0 Lite (Android 10)"
        if ram_gb <= 3.0: return "CeuxOS 1.5 Classic (Android 11)"
        if ram_gb <= 4.0: return "CeuxOS 2.0 Core (Android 12L)"
        if ram_gb <= 6.0: return "CeuxOS 2.5 Plus (Android 13)"
        if ram_gb <= 8.0: return "CeuxOS 3.0 Pro (Android 14)"
        return "CeuxOS 4.0 Ultra (Android 15+)"

    def refresh_devices(self):
        threading.Thread(target=self._scan_worker, daemon=True).start()

    def _scan_worker(self):
        if not os.path.exists(ADB_EXE): return
        found = []
        _, out_adb = run_cmd([ADB_EXE, "devices"])
        for line in out_adb.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] in ("device", "recovery", "sideload"):
                sn, st = parts[0], parts[1].upper()
                _, model = run_cmd([ADB_EXE, "-s", sn, "shell", "getprop ro.product.model"])
                _, code = run_cmd([ADB_EXE, "-s", sn, "shell", "getprop ro.product.device"])
                _, mem = run_cmd([ADB_EXE, "-s", sn, "shell", "grep MemTotal /proc/meminfo"])
                _, dyn = run_cmd([ADB_EXE, "-s", sn, "shell", "getprop ro.boot.dynamic_partitions"])
                ram_gb = 4.0
                try:
                    kb = int([x for x in mem.split() if x.isdigit()][0])
                    ram_gb = round(kb / 1048576.0, 1)
                except Exception:
                    pass
                sup = "Super (Dinamik)" if "true" in dyn.lower() else "Klasik (System)"
                found.append((sn, st, f"{model.strip()} ({code.strip()})", f"{ram_gb} GB", sup, self._recommend_tier(ram_gb)))

        _, out_fb = run_cmd([FASTBOOT_EXE, "devices"])
        for line in out_fb.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                sn = parts[0]
                _, prod = run_cmd([FASTBOOT_EXE, "-s", sn, "getvar", "product"])
                _, has_sup = run_cmd([FASTBOOT_EXE, "-s", sn, "getvar", "is-logical:super"])
                pcode = prod.split(":")[-1].splitlines()[0].strip() if ":" in prod else "fastboot"
                sup = "Super (Dinamik)" if "yes" in has_sup.lower() else "Klasik (System)"
                found.append((sn, "FASTBOOT", pcode, "Bilinmiyor", sup, "Analiz Hazır"))

        self.devices = found
        self.root.after(0, self._update_tree)

    def _update_tree(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        for d in self.devices: self.tree.insert("", "end", values=d)
        self.log(f"[TARAMA] {len(self.devices)} cihaz algılandı.")

    def _selected(self):
        sel = self.tree.selection()
        if not sel:
            return self.devices[0] if self.devices else None
        return self.tree.item(sel[0], "values")

    def pick_file(self):
        p = filedialog.askopenfilename(filetypes=[("Sistem İmajları", "*.img *.zip")])
        if p: self.img_var.set(p)

    def switch_mode(self, target):
        dev = self._selected()
        if not dev:
            self.log("[UYARI] Önce bağlı bir cihaz seçin.")
            return
        sn, mode = dev[0], dev[1]
        def work():
            tool = ADB_EXE if mode in ("DEVICE", "RECOVERY") else FASTBOOT_EXE
            cmd = [tool, "-s", sn, "reboot"] if target == "system" else [tool, "-s", sn, "reboot", target]
            rc, out = run_cmd(cmd)
            self.log(f"[MOD] {target} komutu gönderildi. {out}")
            time.sleep(3)
            self.refresh_devices()
        threading.Thread(target=work, daemon=True).start()

    def auto_repair(self, error_context=""):
        def work():
            self.log("[ONARIM] Sistem analizi ve otomatik onarım başlatıldı...")
            if error_context:
                advice = self._ask_groq(f"Hata günlüğü: {error_context}")
                if advice:
                    self.append_chat("Asistan", advice)
            run_cmd([ADB_EXE, "kill-server"])
            time.sleep(1)
            run_cmd([ADB_EXE, "start-server"])
            for dev in self.devices:
                if dev[1] == "FASTBOOT":
                    vb = os.path.join(BASE_DIR, "vbmeta_disabled.img")
                    buf = bytearray(4096); buf[0:4] = b"AVB0"; buf[123] = 3
                    with open(vb, "wb") as f: f.write(buf)
                    rc, out = run_cmd([FASTBOOT_EXE, "-s", dev[0], "--disable-verity", "--disable-verification", "flash", "vbmeta", vb])
                    self.log(f"[ONARIM] vbmeta doğrulama kilidi kapatıldı: {out}")
            self.refresh_devices()
            self.log("[ONARIM] İşlem tamamlandı.")
        threading.Thread(target=work, daemon=True).start()

    def start_flash(self):
        dev = self._selected()
        img = self.img_var.get().strip()
        if not dev or not img or not os.path.exists(img):
            messagebox.showwarning("Eksik Bilgi", "Lütfen bağlı bir cihaz ve geçerli bir .img / .zip dosyası seçin.")
            return
        sn, mode, model, _, sup, _ = dev
        if "Klasik" in sup and img.lower().endswith(".img") and ("ginkgo" in model.lower() or "redmi" in model.lower()):
            if not messagebox.askyesno("Akıllı Koruma Uyarısı", "Bu cihazda dinamik 'super' bölümü bulunmuyor (Klasik System). Doğrudan .img yazmak 'System has been destroyed' hatasına yol açabilir; TWRP üzerinden .zip paketi kurmanız önerilir. Yine de devam edilsin mi?"):
                return
        def work():
            self.log(f"[KURULUM] {sn} ({mode}) için kurulum başlatılıyor...")
            if mode == "RECOVERY":
                rc, out = run_cmd([ADB_EXE, "-s", sn, "push", img, "/sdcard/"], timeout=300)
                self.log(f"[AKTARIM] {out}")
                if rc != 0:
                    self.auto_repair(out)
                else:
                    self.log("[BAŞARILI] Dosya /sdcard/ dizinine gönderildi. TWRP > Install menüsünden onaylayın.")
            elif mode == "FASTBOOT":
                vb = os.path.join(BASE_DIR, "vbmeta_disabled.img")
                buf = bytearray(4096); buf[0:4] = b"AVB0"; buf[123] = 3
                with open(vb, "wb") as f: f.write(buf)
                run_cmd([FASTBOOT_EXE, "-s", sn, "--disable-verity", "--disable-verification", "flash", "vbmeta", vb])
                rc, out = run_cmd([FASTBOOT_EXE, "-s", sn, "flash", "system", img], timeout=300)
                self.log(f"[FASTBOOT] {out}")
                if rc == 0:
                    run_cmd([FASTBOOT_EXE, "-s", sn, "reboot"])
                    self.log("[BAŞARILI] Kurulum tamamlandı, cihaz yeniden başlatılıyor.")
                else:
                    self.auto_repair(out)
            else:
                self.log("[BİLGİ] Cihaz önce Bootloader moduna alınıyor...")
                run_cmd([ADB_EXE, "-s", sn, "reboot", "bootloader"])
        threading.Thread(target=work, daemon=True).start()

if __name__ == "__main__":
    root = tk.Tk()
    CeuxOSProApp(root)
    root.mainloop()
