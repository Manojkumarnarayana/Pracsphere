"""App grid in the top bar: the apps this person can open, from PracHub's launcher catalogue.

The frontend never calls PracHub directly; this endpoint forwards the person's own token, so PracHub applies its
own grants and subscriptions (PLATFORM-CONTRACTS.md, contract 3)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from .. import hub_client
from ..auth import get_current_user
from ..config import get_settings
from ..models import User

router = APIRouter()


@router.get("/launcher")
def launcher(request: Request, _user: User = Depends(get_current_user)) -> dict:
    hub_url = get_settings().hub_web_url or None
    try:
        tiles = hub_client.catalogue(request.state.access_token)
    except hub_client.HubUnavailable:
        return {"available": False, "tiles": [], "hub_url": hub_url}
    return {"available": True, "tiles": tiles, "hub_url": hub_url}
