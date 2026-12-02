from __future__ import annotations
from pydantic import BaseModel, Field
from fastapi import APIRouter
from app.db import db
from app.services.remap import list_erase, run_erase

router = APIRouter()


class EraseIn(BaseModel):
    job_id: int = Field(ge=1)


@router.get("/擦除")
def erase_list():
    with db() as conn:
        return list_erase(conn)


@router.post("/擦除/执行")
def erase_run(body: EraseIn):
    with db() as conn:
        return run_erase(conn, body.job_id)
