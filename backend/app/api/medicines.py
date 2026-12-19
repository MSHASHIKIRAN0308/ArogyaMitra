"""
Stage 5B: Authenticated Medicine Information Lookup APIs.
"""

from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.core.auth import AuthenticatedUser, require_authenticated_user
from app.schemas.prescription import MedicineInformationResponse, MedicineLookupRequest
from app.services.medicine_information import lookup_medicine_information

router = APIRouter(prefix="/medicines", tags=["Medicines"])


@router.get(
    "/{medicine_identifier}/information",
    response_model=MedicineInformationResponse,
    summary="Get verified general medicine information",
)
def get_medicine_information(
    medicine_identifier: str,
    language: Literal["en", "te"] = Query(default="en"),
    user: AuthenticatedUser = Depends(require_authenticated_user),
) -> MedicineInformationResponse:
    return lookup_medicine_information(medicine_identifier, language=language)


@router.post(
    "/lookup",
    response_model=MedicineInformationResponse,
    summary="Look up verified general medicine information by name",
)
def lookup_medicine(
    payload: MedicineLookupRequest,
    user: AuthenticatedUser = Depends(require_authenticated_user),
) -> MedicineInformationResponse:
    return lookup_medicine_information(payload.medicine_name, language=payload.language)
