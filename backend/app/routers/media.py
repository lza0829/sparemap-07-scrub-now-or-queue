from __future__ import annotations
from pydantic import BaseModel, Field
from fastapi import APIRouter
from app.db import db
from app.services.remap import face, list_media, media_one, retire_media, set_active, set_frozen
from app.services.common import row_dict

router = APIRouter()


class ActiveIn(BaseModel):
    media_id: int = Field(ge=1)


class FreezeIn(BaseModel):
    frozen: bool


@router.get("/介质")
def get_media():
    with db() as conn:
        return list_media(conn)


@router.get("/介质/当前")
def current_media():
    with db() as conn:
        return row_dict(media_one(conn))


@router.post("/介质/切换")
def switch_media(body: ActiveIn):
    with db() as conn:
        return set_active(conn, body.media_id)


@router.post("/介质/撤卡")
def drop_media(body: ActiveIn):
    with db() as conn:
        return retire_media(conn, body.media_id)


@router.post("/介质/冻结")
def freeze_media(body: FreezeIn):
    with db() as conn:
        return set_frozen(conn, body.frozen)


@router.get("/盘面")
def get_face():
    with db() as conn:
        return face(conn)
