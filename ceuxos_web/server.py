import http.server, socketserver, json, os

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory="ceuxos_web", **kwargs)
    def do_GET(self):
        if self.path == '/api/hw':
            kb = int(os.popen("grep MemTotal /proc/meminfo | awk '{print $2}'").read().strip() or 4096000)
            gb = ((kb // 1024) + 512) // 1024
            arch = os.popen("uname -m").read().strip()
            if gb <= 2:
                p, v, u = "CeuxOS 1.0 Lite", "Android 11", "https://github.com{V}.img.xz"
            elif gb <= 4:
                p, v, u = "CeuxOS 2.0 Core", "Android 13", "https://github.com{V}.img.xz"
            else:
                p, v, u = "CeuxOS 3.0 Pro", "Android 14", "https://github.com{V}.img.xz"
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"mb": kb//1024, "gb": gb, "arch": arch, "p": p, "v": v, "u": u}).encode())
        else:
            super().do_GET()

socketserver.TCPServer.allow_reuse_address = True
with socketserver.TCPServer(("", 8080), Handler) as h:
    print("Hazir: Port 8080")
    h.serve_forever()
