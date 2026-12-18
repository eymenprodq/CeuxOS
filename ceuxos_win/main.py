import json, lzma, os, re, shutil, subprocess, sys, threading, time, urllib.request, zipfile
import webview

APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "CeuxOS_FlashTool")
os.makedirs(APP_DIR, exist_ok=True)
PT = os.path.join(APP_DIR, "platform-tools")
IMG_DIR = os.path.join(APP_DIR, "images")
os.makedirs(IMG_DIR, exist_ok=True)
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)

def self_install():
    if not getattr(sys, "frozen", False): return
    src = sys.executable
    dst = os.path.join(APP_DIR, "CeuxOS_FlashTool.exe")
    if os.path.abspath(src).lower() != os.path.abspath(dst).lower():
        shutil.copy2(src, dst)
        desk = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS Flash Tool.lnk")
        vbs = f'Set ws=WScript.CreateObject("WScript.Shell"):Set sc=ws.CreateShortcut("{desk}"):sc.TargetPath="{dst}":sc.Save'
        vp = os.path.join(APP_DIR, "sc.vbs")
        open(vp, "w", encoding="utf-8").write(vbs)
        subprocess.run(["cscript", "//nologo", vp], creationflags=NOWIN)
        os.remove(vp)

def tool(name):
    exe = name + (".exe" if os.name == "nt" else "")
    local = os.path.join(PT, exe)
    return local if os.path.isfile(local) else (shutil.which(name) or name)

def run(args, timeout=60):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN, encoding="utf-8", errors="replace")
        return p.returncode, ((p.stdout or "") + "\n" + (p.stderr or "")).strip()
    except Exception as e:
        return 127, str(e)

def download_file(url, dest, cb=None, sp=0, ep=100):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as out:
        tot = int(r.headers.get("Content-Length", 0))
        dl = 0
        while True:
            ch = r.read(262144)
            if not ch: break
            out.write(ch)
            dl += len(ch)
            if tot > 0 and cb: cb(sp + int((dl / tot) * (ep - sp)))

class FlashError(Exception): pass

class Api:
    def __init__(self): self._busy = False
    def _js(self, c):
        try:
            if webview.windows: webview.windows[0].evaluate_js(c)
        except Exception: pass
    def _log(self, m, t=""): self._js(f"addLog({json.dumps(str(m))}, {json.dumps(t)})")
    def _prog(self, v): self._js(f"setProg({int(v)})")

    def _ensure_tools(self):
        adb_exe = os.path.join(PT, "adb.exe" if os.name == "nt" else "adb")
        if not os.path.isfile(adb_exe):
            self._log("[*] Google ADB/Fastboot araclari indiriliyor...")
            pt_zip = os.path.join(APP_DIR, "pt.zip")
            if os.path.exists(pt_zip): os.remove(pt_zip)
            u = "https://google.com" + "android/repository/platform-tools-latest-windows.zip"
            download_file(u, pt_zip)
            with zipfile.ZipFile(pt_zip, "r") as z: z.extractall(APP_DIR)
            os.remove(pt_zip)
            self._log("[+] ADB/Fastboot hazir.", "ok")

    def _prop(self, s, k): return run([tool("adb"), "-s", s, "shell", "getprop", k], 10)[1].strip()
    def _fbvar(self, s, k):
        m = re.search(re.escape(k) + r":\s*(\S+)", run([tool("fastboot"), "-s", s, "getvar", k], 15)[1])
        return m.group(1) if m else ""
    def _fb_serials(self):
        rc, out = run([tool("fastboot"), "devices"], 10)
        return [l.split()[0] for l in out.splitlines() if "fastboot" in l and l.strip()] if rc == 0 else []

    def _wait_fb(self, s, to):
        end = time.time() + to
        while time.time() < end:
            if s in self._fb_serials(): return
            time.sleep(1.5)
        raise FlashError(f"Cihaz fastboot modunda gorunmedi ({s}). Surucuyu kontrol edin.")

    def scan_devices(self): threading.Thread(target=self._scan_w, daemon=True).start()

    def _scan_w(self):
        try:
            self._ensure_tools()
            found = []
            run([tool("adb"), "start-server"], 20)
            rc, out = run([tool("adb"), "devices", "-l"], 20)
            if rc == 0:
                for line in out.splitlines()[1:]:
                    m = re.match(r"(\S+)\s+(\w+)", line)
                    if not m: continue
                    ser, st = m.group(1), m.group(2)
                    if st == "unauthorized":
                        self._log(f"[UYARI] {ser}: Telefondan USB hata ayiklama iznini onaylayin!", "err")
                        continue
                    if st not in ("device", "recovery", "sideload"): continue
                    br = self._prop(ser, "ro.product.manufacturer").capitalize()
                    md = self._prop(ser, "ro.product.model") or "Bilinmiyor"
                    abi = self._prop(ser, "ro.product.cpu.abi") or "--"
                    mm = re.search(r"MemTotal:\s+(\d+)", run([tool("adb"), "-s", ser, "shell", "cat", "/proc/meminfo"], 10)[1])
                    rgb = round(int(mm.group(1)) / 1048576.0, 1) if mm else 4.0
                    prof = "CeuxOS 1.0 Lite" if rgb <= 2.2 else ("CeuxOS 2.0 Core" if rgb <= 4.2 else "CeuxOS 3.0 Pro")
                    mac = run([tool("adb"), "-s", ser, "shell", "cat", "/sys/class/net/wlan0/address"], 10)[1].strip()
                    if not re.match(r"^([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}$", mac): mac = "--"
                    found.append({"serial": ser, "model": f"{br} {md}".strip(), "mac": mac.upper(), "mode": st.upper(), "target": f"{rgb} GB ({abi}) -> {prof}"})
            for ser in self._fb_serials():
                prod = self._fbvar(ser, "product") or "Fastboot Cihazi"
                unl = self._fbvar(ser, "unlocked")
                found.append({"serial": ser, "model": prod, "mac": "--", "mode": "Fastboot", "target": f"Kilit:{unl} -> CeuxOS 2.0 Core"})
            self._js(f"renderDevices({json.dumps(found)})")
            self._log(f"[+] {len(found)} aygit listelendi." if found else "[HATA] Bagli aygit bulunamadi!", "ok" if found else "err")
        except Exception as e:
            self._log(f"[HATA] {e}", "err")

    def flash_device(self, serial, mode, with_gapps, do_unlock):
        if self._busy: return False
        self._busy = True
        threading.Thread(target=self._flash, args=(serial, mode, bool(with_gapps), bool(do_unlock)), daemon=True).start()
        return True

    def _flash(self, serial, mode, gapps, unlock):
        try:
            self._steps(serial, mode, gapps, unlock)
        except Exception as e:
            self._log(f"[HATA] {e}", "err")
        finally:
            self._busy = False
            self._js("resetBtn()")

    def _steps(self, serial, mode, gapps, unlock):
        adb, fb = tool("adb"), tool("fastboot")
        self._prog(5)
        rgb = 4.0
        if mode != "Fastboot":
            abi = self._prop(serial, "ro.product.cpu.abi")
            if abi and abi != "arm64-v8a": raise FlashError(f"Uyumsuz mimari: {abi}")
            mm = re.search(r"MemTotal:\s+(\d+)", run([adb, "-s", serial, "shell", "cat", "/proc/meminfo"], 10)[1])
            if mm: rgb = int(mm.group(1)) / 1048576.0
            self._log("[*] Bootloader moduna geciliyor...")
            run([adb, "-s", serial, "reboot", "bootloader"], 30)
            self._wait_fb(serial, 60)
        self._prog(15)
        if self._fbvar(serial, "unlocked").lower() == "no":
            if not unlock: raise FlashError("Bootloader kilidi KAPALI! Kilit acma secenegini isaretleyin.")
            self._log("[!] Kilit aciliyor, telefondan SES ACMA tusuna basin...", "err")
            run([fb, "-s", serial, "flashing", "unlock"], 240)
            run([fb, "-s", serial, "oem", "unlock"], 240)
            self._wait_fb(serial, 90)
        self._prog(25)
        v = "gapps" if gapps else "vanilla"
        gh = "https://github.com"
        if rgb <= 2.2: surum, url = f"CeuxOS 1.0 Lite ({v})", gh + f"phhusson/treble_experimentations/releases/download/v313/system-roar-arm64-ab-{v}.img.xz"
        elif rgb <= 4.2: surum, url = f"CeuxOS 2.0 Core ({v})", gh + f"TrebleDroid/treble_experimentations/releases/download/v2023.11.09/system-td-arm64-ab-{v}.img.xz"
        else: surum, url = f"CeuxOS 3.0 Pro ({v})", gh + f"TrebleDroid/treble_experimentations/releases/download/v2024.06.28/system-td-arm64-ab-{v}.img.xz"
        xz_p, sys_i = os.path.join(IMG_DIR, f"c_{v}.img.xz"), os.path.join(IMG_DIR, "system.img")
        self._log(f"[*] Indiriliyor: {surum}...")
        download_file(url, xz_p, cb=self._prog, sp=25, ep=65)
        if not os.path.isfile(xz_p) or os.path.getsize(xz_p) < 50000000: raise FlashError("Indirme eksik veya bozuk!")
        self._log("[*] Arsiv aciliyor...")
        with lzma.open(xz_p) as fi, open(sys_i, "wb") as fo: shutil.copyfileobj(fi, fo)
        os.remove(xz_p)
        self._prog(75)
        run([fb, "-s", serial, "reboot", "fastboot"], 45)
        time.sleep(5)
        self._log("[*] Sisteme yaziliyor...")
        rc, o = run([fb, "-s", serial, "flash", "system", sys_i], 900)
        if rc or "FAILED" in o: raise FlashError("Yazma hatasi: " + o)
        self._prog(92)
        run([fb, "-s", serial, "-w"], 120)
        if os.path.exists(sys_i): os.remove(sys_i)
        run([fb, "-s", serial, "reboot"], 30)
        self._prog(100)
        self._log(f"[BASARILI] {surum} kuruldu!", "ok")

if __name__ == "__main__":
    self_install()
    webview.create_window("CeuxOS Flash Tool v4.6", url=resource_path("ceuxos_flash_tool.html"), js_api=Api(), width=700, height=580, resizable=False)
    webview.start()
