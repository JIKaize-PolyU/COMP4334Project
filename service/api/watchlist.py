"""Trusted-name watchlist CRUD endpoints used by the admin page."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from unicode_detector.core.watchlist import WatchlistEntry

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


class WatchlistAddRequest(BaseModel):
    name: str = Field(min_length=1)
    source: str = "manual"


class WatchlistBulkRequest(BaseModel):
    """Bulk import: one entry per line, ``name`` or ``name,source``."""

    lines: str = Field(min_length=1)


@router.get("", response_model=list[WatchlistEntry])
def list_entries(request: Request) -> list[WatchlistEntry]:
    return request.app.state.pipeline.watchlist.entries()


@router.post("", response_model=WatchlistEntry, status_code=201)
def add_entry(payload: WatchlistAddRequest, request: Request) -> WatchlistEntry:
    watchlist = request.app.state.pipeline.watchlist
    try:
        created = watchlist.add(payload.name, payload.source)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not created:
        raise HTTPException(status_code=409, detail="name already on the watchlist")
    return WatchlistEntry(name=payload.name.strip(), source=payload.source)


@router.post("/bulk")
def bulk_add(payload: WatchlistBulkRequest, request: Request) -> dict:
    """Import many names at once; malformed or duplicate lines are skipped."""
    watchlist = request.app.state.pipeline.watchlist
    added, skipped = 0, 0
    for raw_line in payload.lines.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        name, _, source = line.partition(",")
        try:
            if watchlist.add(name.strip(), source.strip() or "bulk-import"):
                added += 1
            else:
                skipped += 1
        except ValueError:
            skipped += 1
    return {"added": added, "skipped": skipped}


@router.delete("/{name}")
def remove_entry(name: str, request: Request) -> dict:
    removed = request.app.state.pipeline.watchlist.remove(name)
    if not removed:
        raise HTTPException(status_code=404, detail="name not on the watchlist")
    return {"removed": name}
