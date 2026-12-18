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

def download_os(base_dir, log_fn=print, ram_gb=4.0):
    img_dir = os.path.join(DATA_DIR, "images")
    os.makedirs(img_dir, exist_ok=True)
    sys_img = os.path.join(img_dir, "system.img")
    if os.path.isfile(sys_img): os.remove(sys_img)

    gh = "https://github." + "com/"
    if ram_gb <= 1.2:
        name = "CeuxOS 0.5 Nano (Android 8.1 / 9 Go)"
        url = gh + "phhusson/treble_experimentations/releases/download/v114/system-arm64-ab-vanilla-nosu.img.xz"
    elif ram_gb <= 2.2:
        name = "CeuxOS 1.0 Lite (Android 10)"
        url = gh + "phhusson/treble_experimentations/releases/download/v222/system-quack-arm64-ab-vanilla.img.xz"
    elif ram_gb <= 3.2:
        name = "CeuxOS 1.5 Classic (Android 11)"
        url = gh + "phhusson/treble_experimentations/releases/download/v313/system-roar-arm64-ab-vanilla.img.xz"
    elif ram_gb <= 4.2:
        name = "CeuxOS 2.0 Core (Android 12L)"
        url = gh + "phhusson/treble_experimentations/releases/download/v416/system-squeak-arm64-ab-vanilla.img.xz"
    elif ram_gb <= 6.2:
        name = "CeuxOS 2.5 Plus (Android 13)"
        url = gh + "TrebleDroid/treble_experimentations/releases/download/v2023.11.09/system-td-arm64-ab-vanilla.img.xz"
    elif ram_gb <= 8.2:
        name = "CeuxOS 3.0 Pro (Android 14)"
        url = gh + "TrebleDroid/treble_experimentations/releases/download/v2024.06.28/system-td-arm64-ab-vanilla.img.xz"
    else:
        name = "CeuxOS 4.0 Ultra (Android 15+)"
        url = gh + "TrebleDroid/treble_experimentations/releases/download/v2025.03.26/system-td-arm64-ab-vanilla.img.xz"

    log_fn(f"[*] {ram_gb:.1f} GB RAM -> {name} indiriliyor...")
    xz_file = os.path.join(img_dir, "temp_sys.img.xz")
    dl(url, xz_file)
    log_fn("[*] Arsiv aciliyor (system.img)...")
    with lzma.open(xz_file) as fi, open(sys_img, "wb") as fo: shutil.copyfileobj(fi, fo)
    os.remove(xz_file)
    return img_dir
