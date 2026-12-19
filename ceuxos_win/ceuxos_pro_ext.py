import os, re, shutil, subprocess, threading, urllib.request, json

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BACKUP_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS_Yedekler")
os.makedirs(BACKUP_DIR, exist_ok=True)

def _run(args, timeout=60):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN, encoding="utf-8", errors="replace")
        return p.returncode, ((p.stdout or "") + "\n" + (p.stderr or "")).strip()
    except Exception as e:
        return 127, str(e)

class ProFeatures:
    def __init__(self, adb_fn, fb_fn, log_fn, js_fn):
        self.adb = adb_fn
        self.fb = fb_fn
        self.log = log_fn
        self.js = js_fn

    def get_health(self, serial):
        def worker():
            rc, bat = _run([self.adb(), "-s", serial, "shell", "dumpsys", "battery"], 10)
            lvl = re.search(r"level:\s*(\d+)", bat)
            tmp = re.search(r"temperature:\s*(\d+)", bat)
            pct = f"%{lvl.group(1)}" if lvl else "--"
            deg = f"{int(tmp.group(1))/10.0:.1f}°C" if tmp else "--"

            _, df_out = _run([self.adb(), "-s", serial, "shell", "df", "-h", "/data"], 10)
            lines = [l for l in df_out.splitlines() if "/data" in l or "/dev/" in l]
            disk = "--"
            if lines:
                parts = lines[-1].split()
                if len(parts) >= 5:
                    disk = f"{parts[2]}/{parts[1]} ({parts[4]})"

            self.js(f"updateHealth({json.dumps({'bat': pct, 'temp': deg, 'disk': disk})})")
            self.log(f"[+] Saglik Raporu -> Pil: {pct} | Sicaklik: {deg} | Depolama: {disk}", "ok")
        threading.Thread(target=worker, daemon=True).start()

    def power_action(self, serial, mode, target):
        def worker():
            self.log(f"[*] Guc komutu gonderiliyor: {target.upper()}...")
            if mode == "Fastboot":
                cmd = [self.fb(), "-s", serial, "reboot"] if target == "system" else [self.fb(), "-s", serial, "reboot", target]
            else:
                cmd = [self.adb(), "-s", serial, "reboot"] if target == "system" else [self.adb(), "-s", serial, "reboot", target]
            rc, out = _run(cmd, 20)
            if rc == 0:
                self.log(f"[+] Cihaz {target.upper()} moduna yonlendirildi.", "ok")
            else:
                self.log(f"[HATA] Guc komutu basarisiz: {out}", "err")
        threading.Thread(target=worker, daemon=True).start()

    def backup_partitions(self, serial):
        def worker():
            self.log("[*] Kritik bolumler (Boot & EFS/IMEI) yedekleniyor...")
            dev_dir = os.path.join(BACKUP_DIR, serial)
            os.makedirs(dev_dir, exist_ok=True)
            _run([self.adb(), "-s", serial, "root"], 10)
            parts = ["boot", "boot_a", "vbmeta", "efs", "nvram", "modemst1", "modemst2"]
            saved = 0
            for p in parts:
                rc, blk = _run([self.adb(), "-s", serial, "shell", f"find /dev/block -name '{p}' | head -n 1"], 10)
                blk = blk.strip()
                if blk and "/dev/block" in blk:
                    tmp_p = f"/sdcard/{p}_backup.img"
                    _run([self.adb(), "-s", serial, "shell", f"dd if={blk} of={tmp_p}"], 30)
                    rc2, _ = _run([self.adb(), "-s", serial, "pull", tmp_p, os.path.join(dev_dir, f"{p}.img")], 30)
                    _run([self.adb(), "-s", serial, "shell", f"rm -f {tmp_p}"], 10)
                    if rc2 == 0:
                        saved += 1
                        self.log(f"[+] Yedeklendi: {p}.img", "ok")
            if saved > 0:
                self.log(f"[BASARILI] {saved} bolum Masaustu/CeuxOS_Yedekler/{serial} klasorune kaydedildi!", "ok")
            else:
                self.log("[UYARI] Yedekleme icin cihazda Root/ADB yetkisi veya TWRP modu gerekli.", "err")
        threading.Thread(target=worker, daemon=True).start()

    def flash_custom_img(self, serial, partition, file_path):
        def worker():
            if not file_path or not os.path.isfile(file_path):
                self.log("[HATA] Gecerli bir .img dosyasi secilmedi!", "err")
                return
            self.log(f"[*] {os.path.basename(file_path)} -> '{partition}' bolumune yaziliyor...")
            rc, out = _run([self.fb(), "-s", serial, "flash", partition, file_path], 300)
            if rc == 0 and "FAILED" not in out:
                self.log(f"[BASARILI] {partition} bolumu basariyla guncellendi!", "ok")
            else:
                self.log(f"[HATA] Yazma hatasi (Cihaz Fastboot modunda olmali): {out}", "err")
        threading.Thread(target=worker, daemon=True).start()

    def debloat_device(self, serial):
        def worker():
            self.log("[*] Gereksiz sistem ve reklam uygulamalari (Bloatware) temizleniyor...")
            bloat_pkgs = [
                "com.facebook.katana", "com.facebook.system", "com.facebook.appmanager", "com.facebook.services",
                "com.miui.analytics", "com.miui.msa.global", "com.xiaomi.joyose", "com.xiaomi.mipicks",
                "com.samsung.android.bixby.agent", "com.samsung.android.game.gos", "com.microsoft.appmanager",
                "com.netflix.partner.activation", "com.spotify.music"
            ]
            removed = 0
            for pkg in bloat_pkgs:
                rc, out = _run([self.adb(), "-s", serial, "shell", "pm", "uninstall", "-k", "--user", "0", pkg], 10)
                if "Success" in out:
                    removed += 1
                    self.log(f"  [-] Kaldirildi: {pkg}")
            self.log(f"[BASARILI] Temizlik tamamlandi! Toplam {removed} gereksiz paket kaldirildi.", "ok")
        threading.Thread(target=worker, daemon=True).start()

    def install_magisk(self, serial):
        def worker():
            self.log("[*] Resmi Magisk Root (v28.1) indiriliyor ve cihaza kuruluyor...")
            apk_path = os.path.join(BACKUP_DIR, "Magisk_v28.1.apk")
            gh = "https://github." + "com/"
            url = gh + "topjohnwu/Magisk/releases/download/v28.1/Magisk-v28.1.apk"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as r, open(apk_path, "wb") as f:
                    shutil.copyfileobj(r, f)
                rc, out = _run([self.adb(), "-s", serial, "install", "-r", apk_path], 60)
                if rc == 0 and "Success" in out:
                    self.log("[BASARILI] Magisk uygulamasi telefona kuruldu! Acip kurulumu tamamlayin.", "ok")
                else:
                    self.log(f"[HATA] Magisk yuklenemedi (USB Hata Ayiklama acik olmali): {out}", "err")
            except Exception as e:
                self.log(f"[HATA] Magisk indirme hatasi: {e}", "err")
        threading.Thread(target=worker, daemon=True).start()

    def start_screen_mirror(self, serial):
        self._mirror_active = True
        def worker():
            import base64, time
            self.log("[*] Canli telefon ekrani yansitma baslatildi.", "ok")
            while getattr(self, "_mirror_active", False):
                try:
                    p = subprocess.run([self.adb(), "-s", serial, "exec-out", "screencap", "-p"], capture_output=True, timeout=4, creationflags=NOWIN)
                    if p.returncode == 0 and len(p.stdout) > 100:
                        b64 = base64.b64encode(p.stdout).decode("ascii")
                        self.js(f"updatePhoneScreen('data:image/png;base64,{b64}')")
                    else:
                        self.js("updatePhoneScreen('FASTBOOT')")
                        time.sleep(1.5)
                except Exception:
                    self.js("updatePhoneScreen('FASTBOOT')")
                    time.sleep(1.5)
                time.sleep(0.35)
        threading.Thread(target=worker, daemon=True).start()

    def stop_screen_mirror(self):
        self._mirror_active = False
        self.log("[*] Canli ekran yansitma durduruldu.")

    def send_tap(self, serial, x, y):
        def worker():
            _run([self.adb(), "-s", serial, "shell", "input", "tap", str(int(x)), str(int(y))], 5)
        threading.Thread(target=worker, daemon=True).start()
