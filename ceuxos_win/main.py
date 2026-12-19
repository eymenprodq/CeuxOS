import os, sys, re, json, shutil, subprocess, threading, urllib.request, lzma, base64, time
import webview
try: import winreg
except ImportError: winreg = None

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
PT = os.path.join(BASE, "platform-tools")
HTML = os.path.join(BASE, "ceuxos_flash_tool.html")
APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "CeuxOS_FlashTool")
BACKUP_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS_Yedekler")
os.makedirs(APP_DIR, exist_ok=True); os.makedirs(BACKUP_DIR, exist_ok=True)
def :
    if not getattr(sys, "frozen", False): return
    src = sys.executable; dst = os.path.join(APP_DIR, "CeuxOS_FlashTool.exe"); uninst = os.path.join(APP_DIR, "uninstall.bat")
    desk = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS Flash Tool.lnk")
    start = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Microsoft", "Windows", "Start Menu", "Programs", "CeuxOS Flash Tool.lnk")
    try:
        if os.path.abspath(src).lower() != os.path.abspath(dst).lower(): shutil.copy2(src, dst)
        vp = os.path.join(APP_DIR, "sc.vbs")
        open(vp, "w", encoding="utf-8").write(f'Set ws=WScript.CreateObject("WScript.Shell")\nSet s1=ws.CreateShortcut("{desk}"):s1.TargetPath="{dst}":s1.IconLocation="{dst},0":s1.Save\nSet s2=ws.CreateShortcut("{start}"):s2.TargetPath="{dst}":s2.IconLocation="{dst},0":s2.Save\n')
        subprocess.run(["cscript", "//nologo", vp], creationflags=NOWIN); os.remove(vp)
        open(uninst, "w", encoding="utf-8").write(f'@echo off\ntaskkill /F /IM CeuxOS_FlashTool.exe >nul 2>&1\ndel /f /q "{desk}" "{start}" >nul 2>&1\nreg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\CeuxOSFlashTool" /f >nul 2>&1\nstart "" cmd /c "timeout /t 1 >nul & rmdir /s /q \\"{APP_DIR}\\""\n')
        if winreg:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\CeuxOSFlashTool") as k:
                winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, "CeuxOS Flash Tool")
                winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ, dst)
                winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ, f'cmd.exe /c "{uninst}"')
    except Exception: pass


def run_cmd(args, timeout=60):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN, encoding="utf-8", errors="replace")
        return p.returncode, ((p.stdout or "") + "\n" + (p.stderr or "")).strip()
    except Exception as e: return 127, str(e)
class Api:
    def __init__(self): self.win = None; self.mirror_on = False
    def _js(self, c):
        if self.win:
            try: self.win.evaluate_js(c)
            except Exception: pass
    def _log(self, m, cls=""): self._js(f"addLog({json.dumps(m)}, {json.dumps(cls)})")
    def _prog(self, p): self._js(f"setProgress({int(p)})")
    def _adb(self): return os.path.join(PT, "adb.exe")
    def _fb(self): return os.path.join(PT, "fastboot.exe")
    def _pick(self, r):
        for lim, nm in [(1.2,"0.5 Nano (Android 8.1/9 Go)"),(2.2,"1.0 Lite (Android 10)"),(3.2,"1.5 Classic (Android 11)"),(4.2,"2.0 Core (Android 12L)"),(6.2,"2.5 Plus (Android 13)"),(8.2,"3.0 Pro (Android 14)")]:
            if r <= lim: return f"CeuxOS {nm}"
        return "CeuxOS 4.0 Ultra (Android 15+)"


    def run_setup(self):
        def w():
            self._js("setStep(25, 'Kurulum klasoru hazirlaniyor...')"); time.sleep(0.5)
            src = sys.executable; dst = os.path.join(APP_DIR, "CeuxOS_FlashTool.exe"); uninst = os.path.join(APP_DIR, "uninstall.bat")
            desk = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS Flash Tool.lnk")
            start = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Microsoft", "Windows", "Start Menu", "Programs", "CeuxOS Flash Tool.lnk")
            if getattr(sys, "frozen", False) and os.path.abspath(src).lower() != os.path.abspath(dst).lower():
                shutil.copy2(src, dst)
            self._js("setStep(55, 'Masaustu ve Baslat kisayollari olusturuluyor...')"); time.sleep(0.5)
            vp = os.path.join(APP_DIR, "sc.vbs")
            open(vp, "w", encoding="utf-8").write(f"Set ws=WScript.CreateObject(\"WScript.Shell\")\nSet s1=ws.CreateShortcut(\"{desk}\"):s1.TargetPath=\"{dst}\ ":s1.IconLocation=\"{dst},0\":s1.Save\nSet s2=ws.CreateShortcut(\"{start}\"):s2.TargetPath=\"{dst}\ ":s2.IconLocation=\"{dst},0\":s2.Save\n")
            subprocess.run(["cscript", "//nologo", vp], creationflags=NOWIN)
            if os.path.exists(vp): os.remove(vp)
            self._js("setStep(85, 'Windows Program Ekle/Kaldir kaydi yapiliyor...')"); time.sleep(0.5)
            open(uninst, "w", encoding="utf-8").write(f"@echo off\ntaskkill /F /IM CeuxOS_FlashTool.exe >nul 2>&1\ndel /f /q \"{desk}\" \"{start}\" >nul 2>&1\nreg delete \"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\CeuxOSFlashTool\" /f >nul 2>&1\nstart \"\" cmd /c \"timeout /t 1 >nul & rmdir /s /q \\\"{APP_DIR}\\\"\"\n")
            if winreg:
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\CeuxOSFlashTool") as k:
                    winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, "CeuxOS Flash Tool")
                    winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ, dst)
                    winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ, f"cmd.exe /c \"{uninst}\"")
            self._js("setStep(100, 'Kurulum basariyla tamamlandi!'); finishInstall()")
        threading.Thread(target=w, daemon=True).start()

    def launch_app(self):
        self.win.resize(1060, 740)
        self.win.load_url(HTML)

    def scan_devices(self):
        def w():
            self._log("[*] Cihazlar taraniyor..."); devs = []
            rc, out = run_cmd([self._adb(), "devices"], 10)
            if rc == 0:
                for l in out.splitlines()[1:]:
                    p = l.split()
                    if len(p) >= 2 and p[1] in ("device", "recovery", "sideload"):
                        s = p[0]
                        _, mdl = run_cmd([self._adb(), "-s", s, "shell", "getprop", "ro.product.model"], 5)
                        _, mem = run_cmd([self._adb(), "-s", s, "shell", "grep", "MemTotal", "/proc/meminfo"], 5)
                        _, mac = run_cmd([self._adb(), "-s", s, "shell", "cat", "/sys/class/net/wlan0/address"], 5)
                        m = re.search(r"(\d+)", mem); rg = round(int(m.group(1))/1048576.0, 1) if m else 4.0
                        devs.append({"serial": s, "model": mdl.strip() or "Android", "mac": mac.strip() or "-", "mode": p[1].upper(), "ram": rg, "target": self._pick(rg)})
            rc2, out2 = run_cmd([self._fb(), "devices"], 10)
            if rc2 == 0:
                for l in out2.splitlines():
                    p = l.split()
                    if len(p) >= 2 and "fastboot" in p[1]: devs.append({"serial": p[0], "model": "Fastboot Cihaz", "mac": "-", "mode": "Fastboot", "ram": 4.0, "target": "CeuxOS 2.0 Core"})
            self._js(f"renderDevices({json.dumps(devs)})")
            self._log(f"[+] {len(devs)} cihaz bulundu." if devs else "Bagli cihaz bulunamadi.", "ok" if devs else "")
        threading.Thread(target=w, daemon=True).start()

    def sideload_zip(self, s):
        res = self.win.create_file_dialog(webview.OPEN_DIALOG, file_types=("ZIP Paketi (*.zip)", "All (*.*)"))
        if not res: return
        zp = res[0]
        def w():
            self._log(f"[*] TWRP/Recovery Sideload baslatiliyor: {os.path.basename(zp)}...")
            self._prog(25)
            rc, out = run_cmd([self._adb(), "-s", s, "sideload", zp], 600)
            if rc == 0 or "Total xfer" in out:
                self._prog(100)
                self._log("[BASARILI] ZIP paketi Sideload ile cihaza kuruldu!", "ok")
            else:
                self._log(f"[HATA] Cihazi TWRP > Gelismis > ADB Sideload moduna alin! ({out})", "err")
        threading.Thread(target=w, daemon=True).start()

    def samsung_download_mode(self, s):
        def w():
            self._log("[*] Samsung Download Mode (Odin/Heimdall) moduna geciliyor...")
            rc, out = run_cmd([self._adb(), "-s", s, "reboot", "download"], 15)
            if rc == 0:
                self._log("[+] Cihaz Download Mode ekranina alindi! Heimdall/Odin ile .tar/.img yazabilirsiniz.", "ok")
            else:
                self._log("[BILGI] Cihaz kapaliyken Ses Acma + Ses Kisma tuslarina basili tutup USB takin.", "ok")
        threading.Thread(target=w, daemon=True).start()

    def get_health(self, s):
        def w():
            _, b = run_cmd([self._adb(), "-s", s, "shell", "dumpsys", "battery"], 10)
            l = re.search(r"level:\s*(\d+)", b); t = re.search(r"temperature:\s*(\d+)", b)
            pct = f"%{l.group(1)}" if l else "--"; deg = f"{int(t.group(1))/10.0:.1f}°C" if t else "--"
            _, df = run_cmd([self._adb(), "-s", s, "shell", "df", "-h", "/data"], 10); dsk = "--"
            for ln in df.splitlines():
                if "/data" in ln or "/dev/" in ln:
                    p = ln.split(); dsk = f"{p[2]}/{p[1]} ({p[4]})" if len(p) >= 5 else dsk
            self._js(f"updateHealth({json.dumps({'bat': pct, 'temp': deg, 'disk': dsk})})")
            self._log(f"[+] Saglik -> Pil: {pct} | Sicaklik: {deg} | Disk: {dsk}", "ok")
        threading.Thread(target=w, daemon=True).start()

    def power_action(self, s, mode, t):
        threading.Thread(target=lambda: self._log("[+] Komut gonderildi." if run_cmd(([self._fb() if mode=="Fastboot" else self._adb(), "-s", s, "reboot"] + ([] if t=="system" else [t])), 15)[0]==0 else "[HATA] Komut basarisiz", "ok"), daemon=True).start()

    def backup_partitions(self, s):
        def w():
            self._log("[*] Boot & EFS yedekleniyor..."); dd = os.path.join(BACKUP_DIR, s); os.makedirs(dd, exist_ok=True); cnt = 0
            for p in ["boot", "boot_a", "vbmeta", "efs", "nvram"]:
                _, blk = run_cmd([self._adb(), "-s", s, "shell", f"find /dev/block -name '{p}' | head -n 1"], 10)
                if "/dev/block" in blk:
                    run_cmd([self._adb(), "-s", s, "shell", f"dd if={blk.strip()} of=/sdcard/{p}.img"], 30)
                    if run_cmd([self._adb(), "-s", s, "pull", f"/sdcard/{p}.img", os.path.join(dd, f"{p}.img")], 30)[0] == 0: cnt += 1
                    run_cmd([self._adb(), "-s", s, "shell", f"rm -f /sdcard/{p}.img"], 10)
            self._log(f"[+] {cnt} bolum Masaustu/CeuxOS_Yedekler klasorune kaydedildi." if cnt else "[UYARI] Root/TWRP gerekli.", "ok" if cnt else "err")
        threading.Thread(target=w, daemon=True).start()

    def select_and_flash_img(self, s, part):
        res = self.win.create_file_dialog(webview.OPEN_DIALOG, file_types=("Image (*.img)", "All (*.*)"))
        if res: threading.Thread(target=lambda: self._log(f"[+] {part} yazildi!" if run_cmd([self._fb(), "-s", s, "flash", part, res[0]], 300)[0]==0 else "[HATA] Fastboot gerekli", "ok"), daemon=True).start()

    def debloat_device(self, s):
        def w():
            pkgs = ["com.facebook.katana","com.facebook.system","com.miui.analytics","com.miui.msa.global","com.samsung.android.bixby.agent","com.samsung.android.game.gos"]
            cnt = sum(1 for p in pkgs if "Success" in run_cmd([self._adb(), "-s", s, "shell", "pm", "uninstall", "-k", "--user", "0", p], 10)[1])
            self._log(f"[BASARILI] {cnt} gereksiz paket kaldirildi.", "ok")
        threading.Thread(target=w, daemon=True).start()

    def install_magisk(self, s):
        def w():
            apk = os.path.join(APP_DIR, "Magisk.apk"); gh = "https://github." + "com/"
            try:
                urllib.request.urlretrieve(gh + "topjohnwu/Magisk/releases/download/v28.1/Magisk-v28.1.apk", apk)
                rc, _ = run_cmd([self._adb(), "-s", s, "install", "-r", apk], 60)
                self._log("[BASARILI] Magisk kuruldu!" if rc==0 else "[HATA] Magisk yuklenemedi", "ok" if rc==0 else "err")
            except Exception as e: self._log(f"[HATA] {e}", "err")
        threading.Thread(target=w, daemon=True).start()
    def start_mirror(self, s):
        self.mirror_on = True
        def w():
            while self.mirror_on:
                p = subprocess.run([self._adb(), "-s", s, "exec-out", "screencap", "-p"], capture_output=True, timeout=4, creationflags=NOWIN)
                if p.returncode == 0 and len(p.stdout) > 100: self._js(f"updateScreen('data:image/png;base64,{base64.b64encode(p.stdout).decode('ascii')}')")
                else: self._js("updateScreen('FASTBOOT')"); time.sleep(1.5)
                time.sleep(0.4)
        threading.Thread(target=w, daemon=True).start()
    def stop_mirror(self): self.mirror_on = False
    def send_tap(self, s, x, y): threading.Thread(target=lambda: run_cmd([self._adb(), "-s", s, "shell", "input", "tap", str(int(x)), str(int(y))], 5), daemon=True).start()

    def flash_ceuxos(self, s, mode, rg, gapps, unlock):
        def w():
            self._prog(10)
            if mode == "ADB": run_cmd([self._adb(), "-s", s, "reboot", "bootloader"], 15); time.sleep(6)
            if unlock: run_cmd([self._fb(), "-s", s, "flashing", "unlock"], 20); run_cmd([self._fb(), "-s", s, "oem", "unlock"], 20)
            v = "gapps" if gapps else "vanilla"; gh = "https://github." + "com/"
            u = gh + (f"phhusson/treble_experimentations/releases/download/v222/system-quack-arm64-ab-{v}.img.xz" if rg<=2.2 else f"TrebleDroid/treble_experimentations/releases/download/v2024.06.28/system-td-arm64-ab-{v}.img.xz")
            xzp = os.path.join(APP_DIR, "sys.img.xz"); imgp = os.path.join(APP_DIR, "system.img")
            try:
                self._log("[*] Sistem indiriliyor..."); urllib.request.urlretrieve(u, xzp); self._prog(55)
                with lzma.open(xzp) as fi, open(imgp, "wb") as fo: shutil.copyfileobj(fi, fo)
                os.remove(xzp); self._prog(80)
                if run_cmd([self._fb(), "-s", s, "flash", "system", imgp], 600)[0] == 0:
                    run_cmd([self._fb(), "-s", s, "-w"], 120); run_cmd([self._fb(), "-s", s, "reboot"], 20); self._prog(100); self._log("[BASARILI] CeuxOS kuruldu!", "ok")
            except Exception as e: self._log(f"[HATA] {e}", "err")
        threading.Thread(target=w, daemon=True).start()

if __name__ == "__main__":
    api = Api()
    installed_exe = os.path.join(APP_DIR, "CeuxOS_FlashTool.exe")
    is_installed = getattr(sys, "frozen", False) and os.path.abspath(sys.executable).lower() == os.path.abspath(installed_exe).lower()
    if is_installed or not getattr(sys, "frozen", False):
        win = webview.create_window("CeuxOS Flash Tool v5.0 Pro", url=HTML, js_api=api, width=1060, height=740, resizable=True, min_size=(960, 680))
    else:
        win = webview.create_window("CeuxOS Kurulum Sihirbazı", url=os.path.join(BASE, "setup.html"), js_api=api, width=520, height=440, resizable=False)
    api.win = win; webview.start()
