from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.geo_service import get_tutors_by_department

router = APIRouter(prefix="/search", tags=["Search"])


@router.get("/tutors")
def search_tutors_by_location(
    postal_code: str = Query(pattern=r"^[0-9]{5}$", description="Code postal français"),
    db: Session = Depends(get_db),
):
    tutors = get_tutors_by_department(db=db, postal_code=postal_code)
    return {"count": len(tutors), "search_zip": postal_code, "data": tutors}
