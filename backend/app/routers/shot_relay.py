"""镜头接力接口：交接视图、接单、改场、到位确认、交付、代班、掉线恢复和下一环节提示。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.shot_relay import ShotRelayService

router = APIRouter(prefix="/api/shot_relay", tags=["镜头接力"])
service = ShotRelayService()


class ClaimPayload(BaseModel):
    actor: str
    seen_version: int | None = None
    confirm_correction: bool = False


class EntrancePayload(BaseModel):
    actor: str
    entrance: str
    reason: str = ""


class ActorPayload(BaseModel):
    actor: str


class DeliverPayload(BaseModel):
    actor: str
    claim_token: str
    confirm_correction: bool = False


class TakeoverPayload(BaseModel):
    actor: str
    substitute: str
    reason: str = ""


class ResumePayload(BaseModel):
    actor: str
    claim_token: str = ""


class CuePayload(BaseModel):
    actor: str
    shot: str
    ceremony_id: int | None = None


@router.get("")
def board() -> dict[str, Any]:
    return service.board()


@router.get("/presence")
def presence(shot: str | None = None) -> dict[str, Any]:
    return service.presence(shot)


@router.get("/replay")
def replay(shot: str) -> dict[str, Any]:
    result, message = service.replay(shot)
    if result is None:
        raise HTTPException(status_code=404, detail=message)
    return result


@router.post("/{ticket_id}/claim")
def claim(ticket_id: int, payload: ClaimPayload) -> dict[str, Any]:
    return service.claim(
        ticket_id, payload.actor.strip(), payload.seen_version, payload.confirm_correction)


@router.post("/{ticket_id}/entrance")
def correct_entrance(ticket_id: int, payload: EntrancePayload) -> dict[str, Any]:
    return service.correct_entrance(
        ticket_id, payload.actor.strip(), payload.entrance, payload.reason.strip())


@router.post("/{ticket_id}/presence")
def confirm_presence(ticket_id: int, payload: ActorPayload) -> dict[str, Any]:
    return service.confirm_presence(ticket_id, payload.actor.strip())


@router.post("/{ticket_id}/deliver")
def deliver(ticket_id: int, payload: DeliverPayload) -> dict[str, Any]:
    return service.deliver(
        ticket_id, payload.actor.strip(), payload.claim_token.strip(),
        payload.confirm_correction)


@router.post("/{ticket_id}/takeover")
def takeover(ticket_id: int, payload: TakeoverPayload) -> dict[str, Any]:
    return service.takeover(
        ticket_id, payload.actor.strip(), payload.substitute.strip(), payload.reason.strip())


@router.post("/{ticket_id}/resume")
def resume(ticket_id: int, payload: ResumePayload) -> dict[str, Any]:
    return service.resume(ticket_id, payload.actor.strip(), payload.claim_token.strip())


@router.post("/cue")
def issue_cue(payload: CuePayload) -> dict[str, Any]:
    return service.issue_next_cue(payload.actor.strip(), payload.shot, payload.ceremony_id)


@router.get("/{ticket_id}")
def get_ticket(ticket_id: int) -> dict[str, Any]:
    ticket = service.get_entry(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"交接单 {ticket_id} 不存在或已撤回")
    return service.claim_view(ticket)
