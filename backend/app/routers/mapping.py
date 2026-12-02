from __future__ import annotations
from fastapi import APIRouter
from app.db import db
from app.services.remap import list_inflight, list_map

router = APIRouter()


@router.get("/映射")
def maps():
    with db() as conn:
        return list_map(conn)


@router.get("/在途")
def inflight():
    with db() as conn:
        return list_inflight(conn)
