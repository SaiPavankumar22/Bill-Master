"""FastAPI app: middleware, route modules and the production frontend mount."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config
from .routes import catalog, health, invoices, records, reports, speech

app = FastAPI(title="బిల్ మాస్టర్ API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (health, speech, catalog, invoices, records, reports):
    app.include_router(module.router)

dist_dir = config.PROJECT_ROOT / "frontend" / "dist"
if dist_dir.exists():
    app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="web")
