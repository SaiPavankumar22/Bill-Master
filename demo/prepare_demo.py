"""Prepare the isolated Bill Master demo account; never targets the default shop database.

Start a separately named Docker container and database first, as shown in
README.md. This script only signs into that isolated demo and sets three items'
physical stock/reorder guidance through the normal authenticated API.
"""
from __future__ import annotations

import http.client
import json
import os
import sys
import time
from urllib.parse import urlsplit

sys.stdout.reconfigure(errors="backslashreplace")

ORIGIN = os.getenv("DEMO_ORIGIN", "http://127.0.0.1:8014").rstrip("/")
PASSWORD = os.getenv("DEMO_PASSWORD", "demo-password-2026")
parsed = urlsplit(ORIGIN)
if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}:
    raise SystemExit("prepare_demo.py is restricted to a loopback isolated demo")
PORT = parsed.port or 80
HOST = parsed.hostname or "127.0.0.1"
cookie = ""


def api(method: str, path: str, payload: dict | None = None):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {"Origin": ORIGIN, "Connection": "close"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if cookie:
        headers["Cookie"] = cookie
    connection = http.client.HTTPConnection(HOST, PORT, timeout=45)
    connection.request(method, path, body=body, headers=headers)
    response = connection.getresponse()
    raw = response.read()
    response_headers = {key.lower(): value for key, value in response.getheaders()}
    status = response.status
    connection.close()
    if status >= 400:
        raise RuntimeError(f"{method} {path}: HTTP {status}: {raw[:300]!r}")
    return response_headers, json.loads(raw) if raw else None


for _attempt in range(90):
    try:
        _headers, health = api("GET", "/api/health")
        if health["ok"]:
            break
    except OSError:
        time.sleep(0.5)
else:
    raise SystemExit("Demo container did not become ready")

headers, _login = api("POST", "/api/auth/login", {"email": "", "password": PASSWORD})
cookie = headers["set-cookie"].split(";", 1)[0]
_headers, boot = api("GET", "/api/bootstrap")
if len(boot["items"]) != 15 or len(boot["customers"]) != 4:
    raise SystemExit("Expected the isolated seeded demo catalog and customers")

levels = {
    "చక్కెర": {"stockQty": 8, "reorderLevel": 5, "targetStock": 20},
    "సోనా మసూరి బియ్యం": {"stockQty": 2, "reorderLevel": 5, "targetStock": 25},
    "ఆయిల్ ప్యాకెట్": {"stockQty": 0, "reorderLevel": 2, "targetStock": 12},
}
for item in boot["items"]:
    if item["nameTe"] in levels:
        api("PATCH", f"/api/items/{item['id']}", levels[item["nameTe"]])

_headers, items = api("GET", "/api/items")
selected = [
    {key: row.get(key) for key in ("nameTe", "currentStockQty", "reorderLevel", "targetStock", "suggestedOrderQty", "lowStock")}
    for row in items
    if row["nameTe"] in levels
]
print(json.dumps({"origin": ORIGIN, "store": boot["store"], "items": selected}, ensure_ascii=False, indent=2))
