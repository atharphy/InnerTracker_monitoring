import fcntl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def handler_for(store, metrics_path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?", 1)[0] != metrics_path:
                self.send_error(404, f"metrics are available at {metrics_path}")
                return
            body = store.render().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            return

    return Handler


def serve(store, address, port, metrics_path, interval):
    lock_path = store.csv_directory / ".csv_exporter.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_file = lock_path.open("w")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit(f"another exporter owns {lock_path}")
    store.scan()

    def scan_loop():
        while True:
            time.sleep(interval)
            try:
                store.scan()
            except Exception as error:
                print(f"CSV scan failed: {error}", flush=True)

    threading.Thread(target=scan_loop, daemon=True).start()
    server = ThreadingHTTPServer((address, port), handler_for(store, metrics_path))
    print(f"Reading CSV files from {store.csv_directory}")
    print(f"Serving metrics at http://{address}:{port}{metrics_path}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        lock_file.close()
