"""
PGteria API v1 Domain Endpoints
"""
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from typing import List, Optional
from app.services.domain_engine import (
    PGteriaServiceEngine, ActorContext, PGteriaDomainError,
    PermissionDeniedError, CrossOrganizationAccessError, BedUnavailableError
)

api_v1_router = APIRouter()
engine = PGteriaServiceEngine(":memory:")


def get_actor(
    x_user_id: str = Header(...),
    x_organization_id: str = Header(...),
    x_role: str = Header(default="OWNER"),
) -> ActorContext:
    return ActorContext(user_id=x_user_id, organization_id=x_organization_id, role=x_role)


class PropertyCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=3, max_length=160)
    address_line: str
    locality: str
    city: str = "Pune"
    gender_policy: str = "MALE_ONLY"


@api_v1_router.post("/properties", status_code=status.HTTP_201_CREATED, tags=["Properties"])
def create_property(payload: PropertyCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        prop_id = engine.create_property(
            actor, payload.code, payload.name, payload.address_line, payload.locality, payload.gender_policy, payload.city
        )
        return {"id": prop_id, **payload.model_dump()}
    except PermissionDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except CrossOrganizationAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except PGteriaDomainError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
