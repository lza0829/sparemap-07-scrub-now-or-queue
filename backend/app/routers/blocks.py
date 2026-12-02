from __future__ import annotations
from pydantic import BaseModel, Field
from fastapi import APIRouter
from app.db import db
from app.services.remap import clear_soft, list_bad, list_spare, mark_bad

router = APIRouter()


class MarkIn(BaseModel):
    phys_no: int = Field(ge=0)


@router.get("/坏块")
def bad_blocks():
    with db() as conn:
        return list_bad(conn)


@router.post("/坏块/标记")
def mark(body: MarkIn):
    with db() as conn:
        return mark_bad(conn, body.phys_no)


@router.post("/坏块/软错清零")
def soft_clear(body: MarkIn):
    with db() as conn:
        return clear_soft(conn, body.phys_no)


@router.get("/备块")
def spare_blocks():
    with db() as conn:
        return list_spare(conn)
