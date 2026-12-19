import tkinter as tk
from tkinter import ttk, messagebox
import subprocess, threading, urllib.request, zipfile, os, time

BG, CARD, NEON, TEXT = "#020503", "#07140c", "#00ff66", "#e0ffe8"
ADB = os.path.join("platform-tools", "adb.exe")
FB = os.path.join("platform-tools", "fastboot.exe")

class CeuxOSApp:
    def __init__(self, root):
        self.root = root
        self.root.title("CeuxOS PC Flasher & Unlocker v2.0")
        self.root.geometry("540x520")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)

        tk.Label(root, text="CEUXOS", font=("Segoe UI", 24, "bold"), fg=NEON, bg=BG).pack(pady=(15, 0))
        tk.Label(root, text="AKILLI BOOTLOADER KIRICI & OTOMATİK KURULUM ARACI", font=("Segoe UI", 9, "bold"), fg="#88cc99", bg=BG).pack(pady=(0, 12))

        self.info_var = tk.StringVar(value="Durum: USB ile telefon bekleniyor...")
        tk.Label(root, textvariable=self.info_var, font=("Consolas", 10, "bold"), fg=TEXT, bg=CARD, pady=10, padx=15, relief="solid", bd=1).pack(fill="x", padx=25)

        self.gapps_var = tk.BooleanVar(value=True)
        tk.Checkbutton(root, text="Google Play Hizmetleri (GApps) Dahil Edilsin", variable=self.gapps_var, font=("Segoe UI", 10, "bold"), fg=NEON, bg=BG, selectcolor=CARD, activebackground=BG, activeforeground=NEON).pack(pady=10)

        self.log_box = tk.Text(root, height=13, bg=CARD, fg=NEON, font=("Consolas", 9), bd=1, relief="solid")
        self.log_box.pack(fill="x", padx=25, pady=5)

        self.progress = ttk.Progressbar(root, mode="determinate", length=490)
        self.progress.pack(pady=10)

        self.btn_start = tk.Button(root, text="TEK TIKLA KİLİDİ AÇ VE CEUXOS KUR", font=("Segoe UI", 11, "bold"), bg=NEON, fg=BG, activebackground="#55ff99", cursor="hand2", pady=10, command=self.start_thread)
        self.btn_start.pack(fill="x", padx=25, pady=(5, 15))

    def log(self, msg):
        self.log_box.insert(tk.END, msg + "\n")
        self.log_box.see(tk.END)

    def run_cmd(self, cmd):
        si = subprocess.STARTUPINFO() if os.name == 'nt' else None
        if si: si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        return subprocess.getoutput(cmd)

    def start_thread(self):
        self.btn_start.config(state="disabled")
        threading.Thread(target=self.process, daemon=True).start()

    def process(self):
        try:
            self.progress["value"] = 10
            if not os.path.exists(ADB):
                self.log("[*] Resmi Google ADB/Fastboot araclari indiriliyor...")
                urllib.request.urlretrieve("https://google.com", "pt.zip")
                with zipfile.ZipFile("pt.zip", 'r') as z: z.extractall(".")
                os.remove("pt.zip")
                self.log("[+] ADB/Fastboot hazir!")

            self.progress["value"] = 25
            self.log("[*] USB uzerinden telefon araniyor (USB Hata Ayiklama acik olmali)...")
            while "device" not in self.run_cmd(f'"{ADB}" devices').replace("List of devices attached", ""):
                time.sleep(2)

            marka = self.run_cmd(f'"{ADB}" shell getprop ro.product.manufacturer').strip().upper()
            model = self.run_cmd(f'"{ADB}" shell getprop ro.product.device').strip()
            ram_kb = int(self.run_cmd(f'"{ADB}" shell grep MemTotal /proc/meminfo').split()[1])
            ram_gb = round((ram_kb / 1024) / 1024)
            self.info_var.set(f"Cihaz: {marka} ({model})  |  Algilanan RAM: {ram_gb} GB")
            self.log(f"[+] Baglandi: {marka} {model} - {ram_gb} GB RAM")

            self.progress["value"] = 40
            self.log("[*] Bootloader (Fastboot) moduna geciliyor...")
            self.run_cmd(f'"{ADB}" reboot bootloader')
            time.sleep(5)

            kilit = self.run_cmd(f'"{FB}" getvar unlocked')
            if "yes" not in kilit.lower():
                self.log("[!] Bootloader kilidi KAPALI! Kilit acma komutu gonderiliyor...")
                self.log("    (Telefon ekraninda onay cikarsa SES ACMA tusuna basin)")
                self.run_cmd(f'"{FB}" flashing unlock')
                self.run_cmd(f'"{FB}" oem unlock')
                time.sleep(6)
            else:
                self.log("[+] Bootloader kilidi zaten ACIK!")

            self.progress["value"] = 55
            v = "gapps" if self.gapps_var.get() else "vanilla"
            if ram_gb <= 2:
                surum, url = f"CeuxOS 1.0 Lite ({v})", f"https://github.com{v}.img.xz"
            elif ram_gb <= 4:
                surum, url = f"CeuxOS 2.0 Core ({v})", f"https://github.com{v}.img.xz"
            else:
                surum, url = f"CeuxOS 3.0 Pro ({v})", f"https://github.com{v}.img.xz"

            self.log(f"[*] Secilen Surum: {surum}")
            self.log("[*] Sunucudan Android sistem imaji indiriliyor (Lutfen bekleyin)...")
            urllib.request.urlretrieve(url, "ceuxos_sys.img.xz")
            
            self.progress["value"] = 85
            self.log("[+] Indirme bitti! Sisteme yaziliyor (Fastboot Flash)...")
            self.run_cmd(f'"{FB}" flash system ceuxos_sys.img.xz')
            self.run_cmd(f'"{FB}" -w')
            self.run_cmd(f'"{FB}" reboot')

            self.progress["value"] = 100
            self.log("==========================================")
            self.log(f"[BASARILI] {surum} kuruldu! Cihaz yeniden basliyor.")
            messagebox.showinfo("CeuxOS Kurulumu", f"{surum} basariyla kuruldu!")
        except Exception as e:
            self.log(f"[HATA] {str(e)}")
        finally:
            self.btn_start.config(state="normal")

if __name__ == "__main__":
    root = tk.Tk()
    app = CeuxOSApp(root)
    root.mainloop()
