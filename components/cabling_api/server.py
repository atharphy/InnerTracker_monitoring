#!/usr/bin/env python3
"""HTTP front end for the cabling DB's add_module.sh/export.py tooling, so a
module can be added/removed or the DB exported without an SSH login to this
machine - only a shared API key (CABLING_DB_API_KEY) is required.

Endpoints (all require header "X-API-Key: <CABLING_DB_API_KEY>"):
  GET    /position?section=&layer=&ring=&ladder=|plus_z=   -> what's at this
         position, before you commit to adding a module there
  POST   /modules   {section, layer, ring, ladder?, plus_z?, module_serial, chip_efuses: [...]}
  DELETE /modules   {section, layer, ring, ladder?, plus_z?}
  GET    /export?section=TBPX|TFPX|TEPX|ALL   -> {"TBPX": "<csv>", ...}

Started by start_cabling_api.sh, which sources config/paths.conf for:
  CABLING_DB_API_PORT, CABLING_DB_API_KEY, CABLING_DB_POPULATE_DIR,
  CABLING_DB_EXPORT_DIR
"""
import json
import os
import re
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

API_KEY = os.environ["CABLING_DB_API_KEY"]
PORT = int(os.environ.get("CABLING_DB_API_PORT", "9097"))
POPULATE_DIR = os.environ["CABLING_DB_POPULATE_DIR"]
EXPORT_DIR = os.environ["CABLING_DB_EXPORT_DIR"]
SECTIONS = ("TBPX", "TFPX", "TEPX")


def add_module_args(body, remove=False):
    args = ["--section", body["section"], "--layer", str(body["layer"]), "--ring", str(body["ring"])]
    if body.get("plus_z"):
        args.append("--plus-z")
    elif "ladder" in body and body["ladder"] is not None:
        args += ["--ladder", str(body["ladder"])]
    if remove:
        args.append("--remove")
    else:
        args += ["--module-serial", body["module_serial"]]
        args += ["--chip-efuse", *[str(e) for e in body["chip_efuses"]]]
    return args


def position_args(query):
    args = ["--section", query["section"], "--layer", str(query["layer"]), "--ring", str(query["ring"])]
    if query.get("plus_z"):
        args.append("--plus-z")
    elif query.get("ladder") is not None:
        args += ["--ladder", str(query["ladder"])]
    args.append("--dry-run")
    return args


def run_position_lookup(args):
    ok, out, err = run_add_module(args)
    if not ok:
        raise RuntimeError(err.strip() or out.strip())
    placement_match = re.search(r"Computed placement_key: (\S+)", out)
    exists_match = re.search(r"Theoretical slot exists: (True|False)(?: \((.+?), (\d+) chips?\))?", out)
    if not exists_match:
        raise RuntimeError(f"could not parse add_module.sh --dry-run output: {out!r}")
    exists = exists_match.group(1) == "True"
    return {
        "placement_key": placement_match.group(1) if placement_match else None,
        "exists": exists,
        "device_type": exists_match.group(2) if exists else None,
        "chip_count": int(exists_match.group(3)) if exists else None,
    }


def run_add_module(args):
    result = subprocess.run(
        ["./add_module.sh", *args], cwd=POPULATE_DIR,
        capture_output=True, text=True, timeout=60,
    )
    return result.returncode == 0, result.stdout, result.stderr


def run_export(section):
    out_path = os.path.join(EXPORT_DIR, "csv", f"{section}_export_api.csv")
    result = subprocess.run(
        ["python3", "export.py", "--section", section, out_path],
        cwd=EXPORT_DIR, capture_output=True, text=True, timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    with open(out_path) as handle:
        return handle.read()


class Handler(BaseHTTPRequestHandler):
    def _unauthorized(self):
        self.send_response(401)
        self.end_headers()
        self.wfile.write(b'{"error": "missing or wrong X-API-Key"}')

    def _json(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        return self.headers.get("X-API-Key") == API_KEY

    def do_POST(self):
        if not self._authorized():
            return self._unauthorized()
        if urlparse(self.path).path != "/modules":
            return self._json(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length))
            ok, out, err = run_add_module(add_module_args(body, remove=False))
        except Exception as error:
            return self._json(400, {"error": str(error)})
        self._json(200 if ok else 500, {"ok": ok, "stdout": out, "stderr": err})

    def do_DELETE(self):
        if not self._authorized():
            return self._unauthorized()
        if urlparse(self.path).path != "/modules":
            return self._json(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length))
            ok, out, err = run_add_module(add_module_args(body, remove=True))
        except Exception as error:
            return self._json(400, {"error": str(error)})
        self._json(200 if ok else 500, {"ok": ok, "stdout": out, "stderr": err})

    def do_GET(self):
        if not self._authorized():
            return self._unauthorized()
        parsed = urlparse(self.path)
        if parsed.path == "/position":
            return self._handle_position(parse_qs(parsed.query))
        if parsed.path != "/export":
            return self._json(404, {"error": "not found"})
        section = parse_qs(parsed.query).get("section", ["ALL"])[0].upper()
        wanted = SECTIONS if section == "ALL" else (section,)
        if any(s not in SECTIONS for s in wanted):
            return self._json(400, {"error": f"section must be one of {SECTIONS} or ALL"})
        try:
            self._json(200, {s: run_export(s) for s in wanted})
        except Exception as error:
            self._json(500, {"error": str(error)})

    def _handle_position(self, qs):
        try:
            query = {
                "section": qs["section"][0],
                "layer": qs["layer"][0],
                "ring": qs["ring"][0],
                "ladder": qs.get("ladder", [None])[0],
                "plus_z": qs.get("plus_z", ["false"])[0].lower() == "true",
            }
            self._json(200, run_position_lookup(position_args(query)))
        except KeyError as error:
            self._json(400, {"error": f"missing query param: {error}"})
        except Exception as error:
            self._json(500, {"error": str(error)})

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.client_address[0], fmt % args))


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"cabling_api: listening on 0.0.0.0:{PORT}")
    server.serve_forever()
