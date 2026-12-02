from __future__ import annotations
from fastapi import APIRouter
from app.db import db
from app.services.remap import list_trail

router = APIRouter()


@router.get("/迁迹")
def trail():
    with db() as conn:
        return list_trail(conn)
