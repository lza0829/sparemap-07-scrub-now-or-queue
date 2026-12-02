from __future__ import annotations
from pydantic import BaseModel, Field
from fastapi import APIRouter
from app.db import db
from app.services.remap import read_lba, verify_readback, write_lba

router = APIRouter()


class WriteIn(BaseModel):
    lba: int = Field(ge=0)
    payload: str = ""


class ReadIn(BaseModel):
    lba: int = Field(ge=0)
    soft: bool = False


@router.post("/读写/写入")
def host_write(body: WriteIn):
    with db() as conn:
        return write_lba(conn, body.lba, body.payload, cut=False)


@router.post("/读写/半截")
def host_cut(body: WriteIn):
    with db() as conn:
        return write_lba(conn, body.lba, body.payload, cut=True)


@router.post("/读写/读出")
def host_read(body: ReadIn):
    with db() as conn:
        return read_lba(conn, body.lba, soft=body.soft)


@router.post("/读写/读回")
def host_verify(body: ReadIn):
    with db() as conn:
        return verify_readback(conn, body.lba)
