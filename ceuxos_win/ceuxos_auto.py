import os, sys, shutil, subprocess, urllib.request, zipfile, lzma

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def dl(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)

def setup_self(base_dir):
    if not getattr(sys, "frozen", False): return
    app_dir = os.path.join(os.environ.get("LOCALAPPDATA", base_dir), "CeuxOS_FlashTool")
    os.makedirs(app_dir, exist_ok=True)
    src = sys.executable
    dst = os.path.join(app_dir, "CeuxOS_FlashTool.exe")
    if os.path.abspath(src).lower() != os.path.abspath(dst).lower():
        shutil.copy2(src, dst)
        desk = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS Flash Tool.lnk")
        vbs = f'Set ws=WScript.CreateObject("WScript.Shell"):Set sc=ws.CreateShortcut("{desk}"):sc.TargetPath="{dst}":sc.Save'
        vp = os.path.join(app_dir, "s.vbs")
        open(vp, "w", encoding="utf-8").write(vbs)
        subprocess.run(["cscript", "//nologo", vp], creationflags=NOWIN)
        os.remove(vp)

def prepare_assets(base_dir, log_fn=print, ram_gb=4.0):
    pt_dir = os.path.join(base_dir, "platform-tools")
    img_dir = os.path.join(base_dir, "images")
    os.makedirs(img_dir, exist_ok=True)

    adb_bin = os.path.join(pt_dir, "adb.exe" if os.name == "nt" else "adb")
    if not os.path.isfile(adb_bin):
        log_fn("[*] platform-tools bulunamadi, Google sunucusundan indiriliyor...")
        pt_zip = os.path.join(base_dir, "pt.zip")
        dl("https://dl." + "https://google.com", pt_zip)
        with zipfile.ZipFile(pt_zip, "r") as z: z.extractall(base_dir)
        os.remove(pt_zip)
        log_fn("[+] platform-tools kuruldu.", "ok")

    sys_img = os.path.join(img_dir, "system.img")
    if not os.path.isfile(sys_img):
        gh = "https://github." + "com/"
        if ram_gb <= 2.2:
            name, url = "CeuxOS 1.0 Lite (Android 11)", gh + "phhusson/treble_experimentations/releases/download/v313/system-roar-arm64-ab-vanilla.img.xz"
        elif ram_gb <= 4.2:
            name, url = "CeuxOS 2.0 Core (Android 13)", gh + "TrebleDroid/treble_experimentations/releases/download/v2023.11.09/system-td-arm64-ab-vanilla.img.xz"
        else:
            name, url = "CeuxOS 3.0 Pro (Android 14)", gh + "TrebleDroid/treble_experimentations/releases/download/v2024.06.28/system-td-arm64-ab-vanilla.img.xz"

        log_fn(f"[*] RAM ({ram_gb:.1f} GB) icin {name} indiriliyor...")
        xz_file = os.path.join(img_dir, "temp_sys.img.xz")
        dl(url, xz_file)
        log_fn("[*] Arsiv aciliyor (images/system.img hazirlaniyor)...")
        with lzma.open(xz_file) as fi, open(sys_img, "wb") as fo: shutil.copyfileobj(fi, fo)
        os.remove(xz_file)
        log_fn("[+] images/system.img hazir!", "ok")
