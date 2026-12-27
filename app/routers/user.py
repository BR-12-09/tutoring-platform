"""Public names for the course cards. Account details stay with their owner."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.routers.utils import get_user_id
from app.serializers.user import UserOutput, UserPublic

user_router = APIRouter(prefix="/users", tags=["users"])


def _get(db, user_id):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    return user


@user_router.get("/", response_model=list[UserOutput])
def own_user(db: Session = Depends(get_db), me: str = Depends(get_user_id)):
    return [_get(db, me)]


@user_router.get("/{user_id}", response_model=UserPublic)
def get_user_public_by_id(user_id: str, db: Session = Depends(get_db), me: str = Depends(get_user_id)):
    return _get(db, user_id)


@user_router.delete("/{user_id}", status_code=204)
def delete_user_by_id(user_id: str, db: Session = Depends(get_db), me: str = Depends(get_user_id)):
    if user_id != me:
        raise HTTPException(403, "Only your own account can be deleted")
    user = _get(db, me)
    if user.offers or user.tutor_profile:
        raise HTTPException(409, "Account has associated records")
    try:
        db.delete(user)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Account has associated records") from exc
    return Response(status_code=204)
