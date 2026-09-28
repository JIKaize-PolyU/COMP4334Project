"""User regex rule CRUD and live-test endpoints used by the admin page."""

from __future__ import annotations

import regex
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from unicode_detector.core.rules import RegexRule

router = APIRouter(prefix="/rules", tags=["rules"])


class RuleAddRequest(BaseModel):
    pattern: str = Field(min_length=1)
    description: str = ""


class RuleToggleRequest(BaseModel):
    enabled: bool


class RuleTestRequest(BaseModel):
    pattern: str = Field(min_length=1)
    text: str


@router.get("", response_model=list[RegexRule])
def list_rules(request: Request) -> list[RegexRule]:
    return request.app.state.pipeline.rule_store.rules()


@router.post("", response_model=RegexRule, status_code=201)
def add_rule(payload: RuleAddRequest, request: Request) -> RegexRule:
    try:
        return request.app.state.pipeline.rule_store.add(
            payload.pattern, payload.description
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch("/{rule_id}", response_model=RegexRule)
def toggle_rule(rule_id: int, payload: RuleToggleRequest, request: Request) -> RegexRule:
    store = request.app.state.pipeline.rule_store
    if not store.set_enabled(rule_id, payload.enabled):
        raise HTTPException(status_code=404, detail="rule not found")
    return next(rule for rule in store.rules() if rule.id == rule_id)


@router.delete("/{rule_id}")
def remove_rule(rule_id: int, request: Request) -> dict:
    if not request.app.state.pipeline.rule_store.remove(rule_id):
        raise HTTPException(status_code=404, detail="rule not found")
    return {"removed": rule_id}


@router.post("/test")
def test_rule(payload: RuleTestRequest) -> dict:
    """Validate a pattern against sample text without storing it."""
    try:
        compiled = regex.compile(payload.pattern)
    except regex.error as exc:
        return {"valid": False, "error": str(exc), "matches": []}
    matches = [hit.group(0) for hit in compiled.finditer(payload.text)]
    return {"valid": True, "error": "", "matches": matches}
