from __future__ import annotations
from fastapi import APIRouter
from app.db import db
from app.services.remap import list_wear

router = APIRouter()


@router.get("/磨损")
def wear():
    with db() as conn:
        return list_wear(conn)
