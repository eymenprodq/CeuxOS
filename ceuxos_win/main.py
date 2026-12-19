# -*- coding: utf-8 -*-
"""
CeuxOS Flash Tool - PyWebView arka ucu (gerçek cihaz algılama + kurulum)

Klasör yapısı:
  main.py
  ceuxos_flash_tool.html
  platform-tools/        (adb + fastboot; yoksa PATH kullanılır)
  images/                (boot.img, vendor_boot.img, dtbo.img, vbmeta.img, system.img ...)
  images/<urun_adi>/     (isteğe bağlı: cihaza özel imajlar, örn. images/sunfish/)
  images/gapps.zip       (GApps seçilirse sideload edilir)

Gereksinim: pip install pywebview
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

import webview

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
PT = os.path.join(getattr(sys, "_MEIPASS", BASE), "platform-tools")
IMG = os.path.join(BASE, "images")
HTML = os.path.join(BASE, "ceuxos_flash_tool.html")
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Yazılma sırası; vbmeta için doğrulama kapatılır.
PARTS = ["boot", "init_boot", "vendor_boot", "dtbo", "vbmeta", "vbmeta_system",
         "recovery", "system", "system_ext", "product", "vendor", "super"]


class FlashError(Exception):
    pass


def tool(name):
    exe = name + (".exe" if os.name == "nt" else "")
    local = os.path.join(PT, exe)
    return local if os.path.isfile(local) else (shutil.which(name) or name)


def run(args, timeout=60):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                           creationflags=NOWIN, encoding="utf-8", errors="replace")
        return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()
    except FileNotFoundError:
        return 127, "Araç bulunamadı: %s (platform-tools klasörünü ekleyin)" % os.path.basename(args[0])
    except subprocess.TimeoutExpired:
        return 124, "Zaman aşımı: " + " ".join(os.path.basename(a) for a in args)


class Api:
    def __init__(self):
        self._busy = False

    # ---------- JS köprüsü ----------
    def _js(self, code):
        try:
            webview.windows[0].evaluate_js(code)
        except Exception:
            pass

    def _log(self, msg, t=""):
        self._js("addLog(%s,%s)" % (json.dumps(str(msg)), json.dumps(t)))

    def _prog(self, v):
        self._js("setProg(%d)" % int(v))

    # ---------- yardımcılar ----------
    def _prop(self, serial, key):
        return run([tool("adb"), "-s", serial, "shell", "getprop", key], 10)[1].strip()

    def _fbvar(self, serial, key):
        m = re.search(re.escape(key) + r":\s*(\S+)", run([tool("fastboot"), "-s", serial, "getvar", key], 15)[1])
        return m.group(1) if m else ""

    def _fb_serials(self):
        rc, out = run([tool("fastboot"), "devices"], 10)
        return [l.split()[0] for l in out.splitlines() if "fastboot" in l and l.strip()] if rc == 0 else []

    def _wait_fastboot(self, serial, timeout):
        end = time.time() + timeout
        while time.time() < end:
            if serial in self._fb_serials():
                return
            time.sleep(1.5)
        raise FlashError("Cihaz fastboot modunda görünmedi (seri no: %s). Sürücüyü ve USB kablosunu kontrol edin." % serial)

    # ---------- JS'ten çağrılanlar ----------
    
    def _pro(self):
        return ceuxos_pro_ext.ProFeatures(lambda: os.path.join(PT, "adb.exe"), lambda: os.path.join(PT, "fastboot.exe"), self._log, self._js)
    
    def start_screen_mirror(self, serial):
        if not hasattr(self, "_pro_inst"): self._pro_inst = self._pro()
        self._pro_inst.start_screen_mirror(serial)
    def stop_screen_mirror(self):
        if hasattr(self, "_pro_inst"): self._pro_inst.stop_screen_mirror()
    def send_tap(self, serial, x, y):
        if hasattr(self, "_pro_inst"): self._pro_inst.send_tap(serial, x, y)

    def get_health(self, serial): self._pro().get_health(serial)
    def power_action(self, serial, mode, target): self._pro().power_action(serial, mode, target)
    def backup_partitions(self, serial): self._pro().backup_partitions(serial)
    def select_and_flash_img(self, serial, partition):
        res = webview.windows[0].create_file_dialog(webview.OPEN_DIALOG, file_types=("Image Files (*.img)", "All files (*.*)"))
        if res: self._pro().flash_custom_img(serial, partition, res[0])
    def debloat_device(self, serial): self._pro().debloat_device(serial)
    def install_magisk(self, serial): self._pro().install_magisk(serial)

    def scan_devices(self):
        found = []
        run([tool("adb"), "start-server"], 20)
        rc, out = run([tool("adb"), "devices", "-l"], 20)
        if rc == 127:
            self._log(out, "err")
        elif rc == 0:
            modes = {"device": "ADB", "recovery": "Recovery", "sideload": "Sideload"}
            for line in out.splitlines()[1:]:
                m = re.match(r"(\S+)\s+(\w+)", line)
                if not m:
                    continue
                serial, state = m.group(1), m.group(2)
                if state == "unauthorized":
                    self._log("%s: USB hata ayıklama izni verilmedi, cihaz ekranındaki izni onaylayın." % serial, "err")
                    continue
                if state not in modes:
                    continue
                brand = self._prop(serial, "ro.product.manufacturer").capitalize()
                model = self._prop(serial, "ro.product.model") or "Bilinmiyor"
                abi = self._prop(serial, "ro.product.cpu.abi") or "--"
                mem = run([tool("adb"), "-s", serial, "shell", "cat", "/proc/meminfo"], 10)[1]
                mm = re.search(r"MemTotal:\s+(\d+)", mem)
                ram = "%.1f GB" % (int(mm.group(1)) / 1048576.0) if mm else "--"
                mac = run([tool("adb"), "-s", serial, "shell", "cat", "/sys/class/net/wlan0/address"], 10)[1].strip()
                if not re.match(r"^([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}$", mac):
                    mac = "--"
                found.append({"serial": serial, "model": (brand + " " + model).strip(), "mac": mac.upper(),
                              "mode": modes[state], "target": "%s / %s" % (ram, abi)})
        for serial in self._fb_serials():
            prod = self._fbvar(serial, "product") or "Bilinmiyor"
            unl = self._fbvar(serial, "unlocked")
            lock = {"yes": "Kilit açık", "no": "Kilitli"}.get(unl, "Kilit ?")
            found.append({"serial": serial, "model": prod, "mac": "--", "mode": "Fastboot",
                          "target": "-- / " + lock})
        return found

    def flash_device(self, serial, mode, with_gapps, do_unlock):
        if self._busy:
            return False
        self._busy = True
        threading.Thread(target=self._flash, args=(serial, mode, bool(with_gapps), bool(do_unlock)), daemon=True).start()
        return True

    # ---------- kurulum ----------
    def _flash(self, serial, mode, gapps, unlock):
        try:
            self._steps(serial, mode, gapps, unlock)
        except FlashError as e:
            self._log(str(e), "err")
        except Exception as e:
            self._log("Beklenmeyen hata: %s" % e, "err")
        finally:
            self._busy = False
            self._js("resetBtn()")

    def _steps(self, serial, mode, gapps, unlock):
        adb, fb = tool("adb"), tool("fastboot")
        gz = os.path.join(IMG, "gapps.zip")
        if gapps and not os.path.isfile(gz):
            raise FlashError("GApps seçildi ancak images/gapps.zip bulunamadı.")
        self._prog(3)

        if mode in ("ADB", "Recovery", "Sideload"):
            self._log("Cihaz bootloader moduna alınıyor...")
            rc, o = run([adb, "-s", serial, "reboot", "bootloader"], 30)
            if rc:
                raise FlashError("Bootloader'a geçilemedi: " + o)
            self._wait_fastboot(serial, 60)
        elif mode == "Fastboot":
            self._wait_fastboot(serial, 8)
        else:
            raise FlashError("Desteklenmeyen mod: %s" % mode)
        self._prog(12)

        product = self._fbvar(serial, "product")
        state = self._fbvar(serial, "unlocked").lower()
        self._log("Ürün: %s | Kilit açık: %s" % (product or "?", state or "?"))
        if state == "no":
            if not unlock:
                raise FlashError("Bootloader kilitli. “Kilit Kapalıysa Aç” seçeneğini işaretleyip tekrar deneyin.")
            self._log("Kilit açılıyor. Cihaz ekranındaki onayı verin; kullanıcı verileri silinir.")
            rc, o = run([fb, "-s", serial, "flashing", "unlock"], 240)
            if rc:
                rc, o = run([fb, "-s", serial, "oem", "unlock"], 240)
            if rc:
                raise FlashError("Kilit açılamadı: " + o)
            self._log("Kilit açma komutu gönderildi.", "ok")
            self._wait_fastboot(serial, 90)
        self._prog(22)

        folder = os.path.join(IMG, product) if product and os.path.isdir(os.path.join(IMG, product)) else IMG
        files = [(p, os.path.join(folder, p + ".img")) for p in PARTS if os.path.isfile(os.path.join(folder, p + ".img"))]
        if not files:
            raise FlashError("İmaj bulunamadı: %s klasörüne boot.img, system.img vb. koyun." % folder)

        step = 56.0 / len(files)
        for i, (part, path) in enumerate(files):
            self._log("Yazılıyor: %s (%s)" % (part, os.path.basename(path)))
            cmd = [fb, "-s", serial]
            if part.startswith("vbmeta"):
                cmd += ["--disable-verity", "--disable-verification"]
            rc, o = run(cmd + ["flash", part, path], 900)
            if rc:
                raise FlashError("%s yazılamadı: %s" % (part, o.splitlines()[-1] if o else rc))
            self._log("%s tamam." % part, "ok")
            self._prog(22 + step * (i + 1))

        if gapps:
            self._log("Recovery moduna geçiliyor...")
            rc, o = run([fb, "-s", serial, "reboot", "recovery"], 30)
            if rc:
                raise FlashError("Recovery'ye geçilemedi: " + o)
            self._log("Cihazda “Apply update from ADB” seçeneğini seçin (180 sn içinde).")
            end, ready = time.time() + 180, False
            while time.time() < end and not ready:
                ready = any(l.startswith(serial) and "sideload" in l for l in run([adb, "devices"], 10)[1].splitlines())
                time.sleep(2)
            if not ready:
                raise FlashError("Sideload modu algılanmadı, GApps yüklenemedi.")
            self._prog(86)
            self._log("GApps gönderiliyor...")
            rc, o = run([adb, "-s", serial, "sideload", gz], 1200)
            if rc:
                raise FlashError("GApps sideload hatası: " + o)
            self._log("GApps yüklendi.", "ok")
            run([adb, "-s", serial, "reboot"], 30)
        else:
            run([fb, "-s", serial, "reboot"], 30)

        self._prog(100)
        self._log("CeuxOS kurulumu tamamlandı. Cihaz yeniden başlatılıyor.", "ok")


if __name__ == "__main__":
    webview.create_window("CeuxOS Flash Tool", url=os.path.join(getattr(sys, "_MEIPASS", BASE), "ceuxos_flash_tool.html"), js_api=Api(), width=680, height=690, resizable=False)
    webview.start()
