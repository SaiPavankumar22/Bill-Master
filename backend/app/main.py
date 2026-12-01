"""FastAPI app: middleware, route modules and the production frontend mount."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config
from .auth import COOKIE_NAME, ensure_owner, require_owner, require_same_origin, verify_session
from .db import shop_scope
from .routes import auth, catalog, health, inventory, invoices, records, reports, speech


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_owner()
    yield


app = FastAPI(title="బిల్ మాస్టర్ API", version="0.1.0", lifespan=lifespan)
@app.middleware("http")
async def bind_account_shop(request, call_next):
    """Keep each account's shop scope for the whole API request, including cleanup."""
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    owner = verify_session(request.cookies.get(COOKIE_NAME))
    request.state.owner = owner
    if not owner:
        return await call_next(request)
    with shop_scope(owner.get("shopId") or config.SHOP_ID):
        return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Every data and AI route is scoped to the signed-in account's shop and guarded
# by an origin check on writes. Health, signup, login, and logout are public.
protected = [Depends(require_owner), Depends(require_same_origin)]
for module in (speech, catalog, invoices, records, reports, inventory):
    app.include_router(module.router, dependencies=protected)
app.include_router(health.data_router, dependencies=protected)
app.include_router(health.router)
app.include_router(auth.router, dependencies=[Depends(require_same_origin)])

dist_dir = config.PROJECT_ROOT / "frontend" / "dist"
if dist_dir.exists():
    app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="web")
