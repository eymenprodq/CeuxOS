import os, sys, shutil, subprocess, urllib.request, zipfile, lzma

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "CeuxOS_Data")
os.makedirs(DATA_DIR, exist_ok=True)

def dl(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)

def setup_self(base_dir):
    if not getattr(sys, "frozen", False): return
    src = sys.executable
    dst = os.path.join(DATA_DIR, "CeuxOS_FlashTool.exe")
    if os.path.abspath(src).lower() != os.path.abspath(dst).lower():
        try:
            shutil.copy2(src, dst)
            desk = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS Flash Tool.lnk")
            vbs = f'Set ws=WScript.CreateObject("WScript.Shell"):Set sc=ws.CreateShortcut("{desk}"):sc.TargetPath="{dst}":sc.Save'
            vp = os.path.join(DATA_DIR, "s.vbs")
            open(vp, "w", encoding="utf-8").write(vbs)
            subprocess.run(["cscript", "//nologo", vp], creationflags=NOWIN)
            os.remove(vp)
        except Exception: pass

def ensure_adb(base_dir, log_fn=print):
    pt_dir = os.path.join(DATA_DIR, "platform-tools")
    adb_bin = os.path.join(pt_dir, "adb.exe")
    if not os.path.isfile(adb_bin):
        log_fn("[*] Resmi Google ADB/Fastboot indiriliyor...")
        pt_zip = os.path.join(DATA_DIR, "pt.zip")
        if os.path.exists(pt_zip): os.remove(pt_zip)
        u = "https://dl." + "https://google.com"
        dl(u, pt_zip)
        with zipfile.ZipFile(pt_zip, "r") as z: z.extractall(DATA_DIR)
        os.remove(pt_zip)
        log_fn("[+] ADB/Fastboot kuruldu.", "ok")
    return pt_dir

def download_os(base_dir, log_fn=print, ram_gb=4.0):
    img_dir = os.path.join(DATA_DIR, "images")
    os.makedirs(img_dir, exist_ok=True)
    sys_img = os.path.join(img_dir, "system.img")
    if os.path.isfile(sys_img): os.remove(sys_img)

    gh = "https://github." + "com/"
    if ram_gb <= 2.2:
        name, url = "CeuxOS 1.0 Lite (Android 11)", gh + "phhusson/treble_experimentations/releases/download/v313/system-roar-arm64-ab-vanilla.img.xz"
    elif ram_gb <= 4.2:
        name, url = "CeuxOS 2.0 Core (Android 13)", gh + "TrebleDroid/treble_experimentations/releases/download/v2023.11.09/system-td-arm64-ab-vanilla.img.xz"
    else:
        name, url = "CeuxOS 3.0 Pro (Android 14)", gh + "TrebleDroid/treble_experimentations/releases/download/v2024.06.28/system-td-arm64-ab-vanilla.img.xz"

    log_fn(f"[*] {ram_gb:.1f} GB RAM -> {name} indiriliyor...")
    xz_file = os.path.join(img_dir, "temp_sys.img.xz")
    dl(url, xz_file)
    log_fn("[*] Arsiv aciliyor (system.img)...")
    with lzma.open(xz_file) as fi, open(sys_img, "wb") as fo: shutil.copyfileobj(fi, fo)
    os.remove(xz_file)
    return img_dir
