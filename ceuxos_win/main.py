import os, sys, re, json, shutil, subprocess, threading, urllib.request, lzma, base64, time, queue, traceback
os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--disable-gpu --disable-software-rasterizer --no-sandbox --disable-dev-shm-usage"
import webview

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "CeuxOS_FlashTool")
BACKUP_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS_Yedekler")
os.makedirs(APP_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)

PT = os.path.join(BASE, "platform-tools")
HTML = os.path.join(BASE, "ceuxos_flash_tool.html")

def run_cmd(args, timeout=30):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN, encoding="utf-8", errors="replace")
        return p.returncode, ((p.stdout or "") + "\n" + (p.stderr or "")).strip()
    except Exception as e:
        return 127, str(e)

class Api:
    def __init__(self):
        self.win = None
        self.mirror_on = False
        self.js_q = queue.Queue()

    def poll_js(self):
        out = []
        while not self.js_q.empty():
            try: out.append(self.js_q.get_nowait())
            except Exception: break
        return out

    def _js(self, c): self.js_q.put(c)
    def _log(self, m, cls=""): self._js({"fn": "addLog", "args": [m, cls]})
    def _prog(self, p): self._js({"fn": "setProgress", "args": [int(p)]})
    def _adb(self):
        for p in [os.path.join(PT, "adb.exe"), os.path.join(APP_DIR, "platform-tools", "adb.exe")]:
            if os.path.isfile(p): return p
        return "adb"
    def _fb(self):
        for p in [os.path.join(PT, "fastboot.exe"), os.path.join(APP_DIR, "platform-tools", "fastboot.exe")]:
            if os.path.isfile(p): return p
        return "fastboot"

    def scan_devices(self):
        devs = []
        rc, out = run_cmd([self._adb(), "devices"], 3)
        if rc == 0:
            for line in out.splitlines()[1:]:
                if "\tdevice" in line or "\trecovery" in line or "\tsideload" in line:
                    parts = line.split("\t")
                    s, st = parts[0].strip(), parts[1].strip()
                    mode = "Recovery" if st in ("recovery", "sideload") else "ADB"
                    _, mdl = run_cmd([self._adb(), "-s", s, "shell", "getprop", "ro.product.model"], 2)
                    _, mem = run_cmd([self._adb(), "-s", s, "shell", "cat", "/proc/meminfo"], 2)
                    ram_gb = 4.0
                    m = re.search(r"MemTotal:\s+(\d+)", mem)
                    if m: ram_gb = round(int(m.group(1)) / 1048576, 1)
                    hedef = "CeuxOS 1.0 Lite" if ram_gb <= 2.2 else ("CeuxOS 2.5 Plus (Android 13)" if ram_gb <= 4.5 else "CeuxOS 3.0 Pro")
                    devs.append({"serial": s, "model": mdl.strip() or "Android Cihaz", "mac": "02:00:00:00:00:00", "mode": mode, "ram": f"{ram_gb} GB -> {hedef}", "ram_gb": ram_gb})

        rc_fb, out_fb = run_cmd([self._fb(), "devices"], 3)
        if rc_fb == 0:
            for line in out_fb.splitlines():
                if "fastboot" in line:
                    s = line.split()[0].strip()
                    devs.append({"serial": s, "model": "Fastboot Cihazı", "mac": "--", "mode": "Fastboot", "ram": "4.0 GB -> CeuxOS 2.5 Plus", "ram_gb": 4.0})
        return devs

    def read_health(self, s):
        _, bat = run_cmd([self._adb(), "-s", s, "shell", "dumpsys", "battery"], 4)
        lvl = re.search(r"level:\s*(\d+)", bat)
        tmp = re.search(r"temperature:\s*(\d+)", bat)
        return f"Pil: %{lvl.group(1) if lvl else '--'} | Sıcaklık: {int(tmp.group(1))/10:.1f}°C" if tmp else "Pil: Okunamadı"

    def power_action(self, s, mode, t):
        threading.Thread(target=lambda: self._log("[+] Komut gönderildi." if run_cmd(([self._fb() if mode=="Fastboot" else self._adb(), "-s", s, "reboot"] + ([] if t=="system" else [t])), 10)[0]==0 else "[HATA] Başarısız", "ok"), daemon=True).start()

    def backup_partitions(self, s):
        def w():
            self._log("[*] Boot & EFS yedekleniyor..."); dd = os.path.join(BACKUP_DIR, s); os.makedirs(dd, exist_ok=True); cnt = 0
            for p in ["boot", "boot_a", "vbmeta", "efs"]:
                _, blk = run_cmd([self._adb(), "-s", s, "shell", f"find /dev/block -name '{p}' | head -n 1"], 8)
                if "/dev/block" in blk:
                    run_cmd([self._adb(), "-s", s, "shell", f"dd if={blk.strip()} of=/sdcard/{p}.img"], 20)
                    if run_cmd([self._adb(), "-s", s, "pull", f"/sdcard/{p}.img", os.path.join(dd, f"{p}.img")], 20)[0] == 0: cnt += 1
                    run_cmd([self._adb(), "-s", s, "shell", f"rm -f /sdcard/{p}.img"], 8)
            self._log(f"[+] {cnt} bölüm yedeklendi." if cnt else "[UYARI] Root/TWRP gerekli.", "ok" if cnt else "err")
        threading.Thread(target=w, daemon=True).start()

    def select_and_flash_img(self, s, part):
        res = self.win.create_file_dialog(webview.OPEN_DIALOG, file_types=("Image (*.img)", "All (*.*)"))
        if res: threading.Thread(target=lambda: self._log(f"[+] {part} yazıldı!" if run_cmd([self._fb(), "-s", s, "flash", part, res[0]], 300)[0]==0 else "[HATA] Fastboot gerekli", "ok"), daemon=True).start()

    def debloat_device(self, s):
        def w():
            pkgs = ["com.facebook.katana","com.facebook.system","com.miui.analytics","com.miui.msa.global","com.samsung.android.bixby.agent"]
            cnt = sum(1 for p in pkgs if "Success" in run_cmd([self._adb(), "-s", s, "shell", "pm", "uninstall", "-k", "--user", "0", p], 8)[1])
            self._log(f"[BAŞARILI] {cnt} paket kaldırıldı.", "ok")
        threading.Thread(target=w, daemon=True).start()

    def install_magisk(self, s):
        def w():
            apk = os.path.join(APP_DIR, "Magisk.apk"); gh = "https://github." + "com/"
            try:
                urllib.request.urlretrieve(gh + "topjohnwu/Magisk/releases/download/v28.1/Magisk-v28.1.apk", apk)
                rc, _ = run_cmd([self._adb(), "-s", s, "install", "-r", apk], 60)
                self._log("[BAŞARILI] Magisk kuruldu!" if rc==0 else "[HATA] Yüklenemedi", "ok" if rc==0 else "err")
            except Exception as e: self._log(f"[HATA] {e}", "err")
        threading.Thread(target=w, daemon=True).start()
    def start_mirror(self, s):
        self.mirror_on = True
        def w():
            while self.mirror_on:
                p = subprocess.run([self._adb(), "-s", s, "exec-out", "screencap", "-p"], capture_output=True, timeout=4, creationflags=NOWIN)
                if p.returncode == 0 and len(p.stdout) > 100: self._js({"fn":"updateScreen","args":["data:image/png;base64,"+base64.b64encode(p.stdout).decode("ascii")]})
                else: self._js({"fn":"updateScreen","args":["FASTBOOT"]}); time.sleep(1.5)
                time.sleep(0.4)
        threading.Thread(target=w, daemon=True).start()

    def stop_mirror(self): self.mirror_on = False
    def send_tap(self, s, x, y): threading.Thread(target=lambda: run_cmd([self._adb(), "-s", s, "shell", "input", "tap", str(int(x)), str(int(y))], 5), daemon=True).start()

    def _surum_sec(self, rg, arch, v):
        gh = "https://github." + "com/"
        a = "arm" if arch == "arm" else "arm64"
        if a == "arm" or rg <= 1.2: return "CeuxOS 0.5 Nano (Android 9 Go)", gh + f"phhusson/treble_experimentations/releases/download/v222/system-quack-{a}-ab-{v}.img.xz"
        if rg <= 2.2: return "CeuxOS 1.0 Lite (Android 10)", gh + f"phhusson/treble_experimentations/releases/download/v222/system-quack-{a}-ab-{v}.img.xz"
        if rg <= 3.2: return "CeuxOS 1.5 Classic (Android 11)", gh + f"phhusson/treble_experimentations/releases/download/v313/system-roar-{a}-ab-{v}.img.xz"
        if rg <= 4.2: return "CeuxOS 2.5 Plus (Android 13)", gh + f"TrebleDroid/treble_experimentations/releases/download/v2023.09.04/system-td-{a}-ab-{v}.img.xz"
        return "CeuxOS 3.0 Pro (Android 14)", gh + f"TrebleDroid/treble_experimentations/releases/download/v2024.06.28/system-td-{a}-ab-{v}.img.xz"

    def flash_ceuxos(self, s, mode, rg, gapps, unlock):
        def w():
            try:
                self._prog(5)
                arch = "arm64"
                if mode == "ADB":
                    _, abi = run_cmd([self._adb(), "-s", s, "shell", "getprop", "ro.product.cpu.abi"], 5)
                    if "arm64" not in abi and "armeabi" in abi: arch = "arm"
                    self._log("[*] Fastboot moduna geçiliyor...")
                    run_cmd([self._adb(), "-s", s, "reboot", "bootloader"], 15)
                    time.sleep(7)
                self._prog(15)
                if unlock:
                    run_cmd([self._fb(), "-s", s, "flashing", "unlock"], 15)
                    run_cmd([self._fb(), "-s", s, "oem", "unlock"], 15)
                v = "gapps" if gapps else "vanilla"
                surum_adi, u = self._surum_sec(rg, arch, v)
                xzp = os.path.join(APP_DIR, "sys.img.xz")
                imgp = os.path.join(APP_DIR, "system.img")
                self._log(f"[*] {surum_adi} ({v.upper()}) indiriliyor...")
                urllib.request.urlretrieve(u, xzp)
                self._prog(50)
                self._log("[*] İmaj arşivden çıkarılıyor...")
                with lzma.open(xzp) as fi, open(imgp, "wb") as fo: shutil.copyfileobj(fi, fo)
                if os.path.exists(xzp): os.remove(xzp)
                self._prog(70)
                vb_p = os.path.join(APP_DIR, "vbmeta.img")
                with open(vb_p, "wb") as vbf: vbf.write(b"\x00" * 4096)
                for vp_name in ["vbmeta", "vbmeta_a", "vbmeta_system", "vbmeta_vendor"]:
                    run_cmd([self._fb(), "-s", s, "--disable-verity", "--disable-verification", "flash", vp_name, vb_p], 15)
                _, is_dyn = run_cmd([self._fb(), "-s", s, "getvar", "is-userspace"], 5)
                _, has_super = run_cmd([self._fb(), "-s", s, "getvar", "partition-type:super"], 5)
                if ("raw" in has_super.lower() or "ext4" in has_super.lower()) and "yes" not in is_dyn.lower():
                    run_cmd([self._fb(), "-s", s, "reboot", "fastboot"], 20)
                    time.sleep(8)
                self._prog(80)
                self._log(f"[*] {surum_adi} cihaza yazılıyor...")
                rc, out = run_cmd([self._fb(), "-s", s, "flash", "system", imgp], 600)
                if rc != 0:
                    run_cmd([self._fb(), "-s", s, "delete-logical-partition", "product_a"], 15)
                    run_cmd([self._fb(), "-s", s, "resize-logical-partition", "system_a", "3500000000"], 15)
                    rc, out = run_cmd([self._fb(), "-s", s, "flash", "system_a", imgp], 600)
                if os.path.exists(imgp): os.remove(imgp)
                if rc == 0:
                    self._prog(95)
                    run_cmd([self._fb(), "-s", s, "-w"], 120)
                    run_cmd([self._fb(), "-s", s, "erase", "userdata"], 60)
                    self._prog(100)
                    self._log(f"[BAŞARILI] {surum_adi} kuruldu! Yeniden başlatılıyor...", "ok")
                    run_cmd([self._fb(), "-s", s, "reboot"], 20)
                else:
                    self._log(f"[HATA] Yazma başarısız: {out[:160]}", "err")
            except Exception as e:
                self._log(f"[HATA] Kurulum hatası: {e}", "err")
        threading.Thread(target=w, daemon=True).start()

if __name__ == "__main__":
    try:
        api = Api()
        win = webview.create_window("CeuxOS Flash Tool v5.0 Pro", html=open(HTML, encoding="utf-8").read(), js_api=api, width=1060, height=740, resizable=True, min_size=(960, 680))
        api.win = win
        webview.start()
    except Exception:
        open(os.path.join(os.path.expanduser("~"), "Desktop", "ceuxos_hata.txt"), "w").write(traceback.format_exc())
