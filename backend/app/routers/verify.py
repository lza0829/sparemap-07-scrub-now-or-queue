from __future__ import annotations
from fastapi import APIRouter
from app.db import db
from app.services.remap import list_verify, refresh_verify

router = APIRouter()


@router.get("/核读")
def verify_list():
    with db() as conn:
        return list_verify(conn)


@router.post("/核读/刷新")
def verify_refresh():
    with db() as conn:
        return refresh_verify(conn)
