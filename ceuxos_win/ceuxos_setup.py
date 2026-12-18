import tkinter as tk
from tkinter import ttk, messagebox
import subprocess, threading, urllib.request, zipfile, lzma, os, sys, shutil, time

BG, CARD, NEON, TEXT = "#020503", "#07140c", "#00ff66", "#e0ffe8"
APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", "."), "CeuxOS")
os.makedirs(APP_DIR, exist_ok=True)
ADB = os.path.join(APP_DIR, "platform-tools", "adb.exe")
FB = os.path.join(APP_DIR, "platform-tools", "fastboot.exe")

def run_installer_ui():
    if not getattr(sys, 'frozen', False): return
    exe_src = sys.executable
    exe_dst = os.path.join(APP_DIR, "CeuxOS_Flasher.exe")
    if os.path.abspath(exe_src).lower() == os.path.abspath(exe_dst).lower():
        return

    win = tk.Tk()
    win.title("CeuxOS Kurulum Sihirbazi")
    win.geometry("420x220")
    win.configure(bg=BG)
    win.resizable(False, False)

    tk.Label(win, text="CEUXOS", font=("Segoe UI", 22, "bold"), fg=NEON, bg=BG).pack(pady=(20, 5))
    lbl = tk.Label(win, text="CeuxOS Kuruluyor, lutfen bekleyin...", font=("Segoe UI", 10, "bold"), fg=TEXT, bg=BG)
    lbl.pack(pady=10)
    bar = ttk.Progressbar(win, mode="determinate", length=340)
    bar.pack(pady=10)

    def do_setup():
        time.sleep(0.5); bar["value"] = 35; win.update()
        shutil.copy2(exe_src, exe_dst)
        lbl.config(text="Masaustu kisayolu olusturuluyor...")
        time.sleep(0.5); bar["value"] = 75; win.update()
        desktop = os.path.join(os.path.expanduser("~"), "Desktop", "CeuxOS Flasher.lnk")
        vbs = f'Set ws=WScript.CreateObject("WScript.Shell"):Set sc=ws.CreateShortcut("{desktop}"):sc.TargetPath="{exe_dst}":sc.Save'
        vp = os.path.join(APP_DIR, "s.vbs")
        open(vp, "w").write(vbs)
        os.system(f'cscript //nologo "{vp}"')
        os.remove(vp)
        bar["value"] = 100
        lbl.config(text="Kurulum Tamamlandi! Uygulama aciliyor...")
        win.update()
        time.sleep(0.6)
        win.destroy()

    win.after(100, do_setup)
    win.mainloop()

class CeuxOSApp:
    def __init__(self, root):
        self.root = root
        self.root.title("CeuxOS PC Flasher & Unlocker v3.0 (REAL)")
        self.root.geometry("540x520")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)

        tk.Label(root, text="CEUXOS", font=("Segoe UI", 24, "bold"), fg=NEON, bg=BG).pack(pady=(15, 0))
        tk.Label(root, text="GERCEK DONANIM FLASHER & BOOTLOADER ARACI", font=("Segoe UI", 9, "bold"), fg="#88cc99", bg=BG).pack(pady=(0, 10))

        self.info_var = tk.StringVar(value="Durum: USB ile telefon bekleniyor...")
        tk.Label(root, textvariable=self.info_var, font=("Consolas", 10, "bold"), fg=TEXT, bg=CARD, pady=10, padx=15, relief="solid", bd=1).pack(fill="x", padx=25)

        self.gapps_var = tk.BooleanVar(value=True)
        tk.Checkbutton(root, text="Google Play Hizmetleri (GApps) Dahil Edilsin", variable=self.gapps_var, font=("Segoe UI", 10, "bold"), fg=NEON, bg=BG, selectcolor=CARD, activebackground=BG, activeforeground=NEON).pack(pady=8)

        self.log_box = tk.Text(root, height=13, bg=CARD, fg=NEON, font=("Consolas", 9), bd=1, relief="solid")
        self.log_box.pack(fill="x", padx=25, pady=5)

        self.progress = ttk.Progressbar(root, mode="determinate", length=490)
        self.progress.pack(pady=10)

        self.btn = tk.Button(root, text="TEK TIKLA KILIDI AC VE CEUXOS KUR", font=("Segoe UI", 11, "bold"), bg=NEON, fg=BG, cursor="hand2", pady=10, command=self.start)
        self.btn.pack(fill="x", padx=25, pady=(5, 15))
        self.log("[+] Gercek Flasher Motoru Hazir! USB Hata Ayiklama acik baglayin.")

    def log(self, m):
        self.log_box.insert(tk.END, m + "\n")
        self.log_box.see(tk.END)

    def cmd(self, c):
        si = subprocess.STARTUPINFO() if os.name == 'nt' else None
        if si: si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        return subprocess.getoutput(c)

    def start(self):
        self.btn.config(state="disabled")
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try:
            self.progress["value"] = 8
            if not os.path.exists(ADB):
                self.log("[*] Google Resmi ADB/Fastboot araclari indiriliyor...")
                pt = os.path.join(APP_DIR, "pt.zip")
                urllib.request.urlretrieve("https://google.com", pt)
                with zipfile.ZipFile(pt, 'r') as z: z.extractall(APP_DIR)
                os.remove(pt)
                self.log("[+] ADB/Fastboot kuruldu!")

            self.progress["value"] = 20
            self.log("[*] Telefon bekleniyor (Telefonda USB izin onayini kabul edin)...")
            while True:
                out = self.cmd(f'"{ADB}" devices').replace("List of devices attached", "").strip()
                if "\tdevice" in out: break
                time.sleep(2)

            marka = self.cmd(f'"{ADB}" shell getprop ro.product.manufacturer').strip().upper()
            model = self.cmd(f'"{ADB}" shell getprop ro.product.device').strip()
            mimari = self.cmd(f'"{ADB}" shell getprop ro.product.cpu.abi').strip()
            ram_kb = int(self.cmd(f'"{ADB}" shell grep MemTotal /proc/meminfo').split()[1])
            ram_gb = round((ram_kb / 1024) / 1024)

            self.info_var.set(f"{marka} ({model}) | {mimari} | RAM: {ram_gb} GB")
            self.log(f"[+] Baglandi: {marka} {model} ({ram_gb} GB RAM - {mimari})")

            if mimari != "arm64-v8a":
                raise Exception(f"Desteklenmeyen mimari: {mimari} (Sadece arm64-v8a)")

            self.progress["value"] = 35
            self.log("[*] Fastboot (Bootloader) moduna geciliyor...")
            self.cmd(f'"{ADB}" reboot bootloader')
            time.sleep(6)

            if "yes" not in self.cmd(f'"{FB}" getvar unlocked').lower():
                self.log("[!] Bootloader kilidi KAPALI! Kilit acma komutu gonderiliyor...")
                self.log("    (Telefon ekraninda onay cikarsa SES ACMA tusuna basin)")
                self.cmd(f'"{FB}" flashing unlock')
                self.cmd(f'"{FB}" oem unlock')
                time.sleep(7)

            self.progress["value"] = 50
            v = "gapps" if self.gapps_var.get() else "vanilla"
            if ram_gb <= 2:
                surum = f"CeuxOS 1.0 Lite ({v})"
                url = f"https://github.com{v}.img.xz"
            elif ram_gb <= 4:
                surum = f"CeuxOS 2.0 Core ({v})"
                url = f"https://github.com{v}.img.xz"
            else:
                surum = f"CeuxOS 3.0 Pro ({v})"
                url = f"https://github.com{v}.img.xz"

            self.log(f"[*] Secilen Surum: {surum}")
            self.log("[*] Gercek Android sistem imaji indiriliyor (~1.5 GB)...")
            xz_path = os.path.join(APP_DIR, "ceuxos_sys.img.xz")
            img_path = os.path.join(APP_DIR, "ceuxos_sys.img")
            urllib.request.urlretrieve(url, xz_path)

            self.progress["value"] = 75
            self.log("[*] Arsiv aciliyor (ceuxos_sys.img olusturuluyor)...")
            with lzma.open(xz_path) as f_in, open(img_path, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
            os.remove(xz_path)

            self.progress["value"] = 88
            self.log("[*] Fastboot ile telefona yaziliyor (Kabloyu cekmeyin!)...")
            self.cmd(f'"{FB}" reboot fastboot')
            time.sleep(5)
            flash_out = self.cmd(f'"{FB}" flash system "{img_path}"')
            self.log(flash_out)
            self.cmd(f'"{FB}" -w')
            os.remove(img_path)
            self.cmd(f'"{FB}" reboot')

            self.progress["value"] = 100
            self.log("==========================================")
            self.log(f"[BASARILI] {surum} gercek cihaza kuruldu!")
            messagebox.showinfo("CeuxOS", f"{surum} basariyla kuruldu ve telefon yeniden baslatildi!")
        except Exception as e:
            self.log(f"[HATA] {e}")
        finally:
            self.btn.config(state="normal")

if __name__ == "__main__":
    run_installer_ui()
    r = tk.Tk()
    CeuxOSApp(r)
    r.mainloop()
