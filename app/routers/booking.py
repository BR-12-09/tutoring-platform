"""A pending request holds its time slot until the tutor makes a decision."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.offer import Offer
from app.models.booking import Booking, BookingStatus
from app.models.user import User, UserRole
from app.models.timeslot import Timeslot
from app.serializers.booking import BookingCreate, BookingOut
from app.routers.utils import get_user_id

booking_router = APIRouter(prefix="/bookings", tags=["bookings"])


def visible(db, me):
    return (db.query(Booking).join(Offer)
            .filter((Booking.student_id == me) | (Offer.tutor_id == me)))


@booking_router.get("/", response_model=list[BookingOut])
def list_bookings(db: Session = Depends(get_db), me: str = Depends(get_user_id),
                  status: BookingStatus | None = None, skip: int = Query(0, ge=0),
                  limit: int = Query(50, ge=1, le=100)):
    query = visible(db, me)
    if status:
        query = query.filter(Booking.status == status)
    return query.order_by(Booking.id).offset(skip).limit(limit).all()


@booking_router.get("/list/mine", response_model=list[BookingOut])
def my_bookings(db: Session = Depends(get_db), me: str = Depends(get_user_id)):
    return db.query(Booking).filter(Booking.student_id == me).all()


@booking_router.get("/list/on-my-offers", response_model=list[BookingOut])
def bookings_on_my_offers(db: Session = Depends(get_db), me: str = Depends(get_user_id)):
    return db.query(Booking).join(Offer).filter(Offer.tutor_id == me).all()


@booking_router.get("/by-student/{student_id}", response_model=list[BookingOut])
@booking_router.get("/by-offer/{offer_id}", response_model=list[BookingOut])
@booking_router.get("/by-tutor/{tutor_id}", response_model=list[BookingOut])
def filtered_bookings(student_id: str | None = None, offer_id: str | None = None,
                      tutor_id: str | None = None, status: BookingStatus | None = None,
                      skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
                      db: Session = Depends(get_db), me: str = Depends(get_user_id)):
    query = visible(db, me)
    for column, value in [(Booking.student_id, student_id), (Booking.offer_id, offer_id),
                          (Offer.tutor_id, tutor_id), (Booking.status, status)]:
        if value is not None:
            query = query.filter(column == value)
    return query.order_by(Booking.id).offset(skip).limit(limit).all()


@booking_router.get("/{booking_id}", response_model=BookingOut)
def get_booking(booking_id: str, db: Session = Depends(get_db), me: str = Depends(get_user_id)):
    booking = visible(db, me).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(404, "Booking not found")
    return booking


@booking_router.post("/", response_model=BookingOut, status_code=201)
def create_booking(payload: BookingCreate, db: Session = Depends(get_db), me_id: str = Depends(get_user_id)):
    student = db.get(User, me_id)
    if not student or student.role != UserRole.student:
        raise HTTPException(403, "Only students can create bookings")
    offer = db.get(Offer, payload.offer_id)
    if not offer:
        raise HTTPException(404, "Offer not found")
    slot = None
    if payload.timeslot_id is not None:
        # Keep the PostgreSQL row locked until the new booking and its link both commit.
        slot = db.query(Timeslot).filter_by(id=payload.timeslot_id).with_for_update().first()
        if not slot:
            raise HTTPException(404, "Timeslot not found")
        if slot.offer_id != offer.id:
            raise HTTPException(400, "Timeslot does not belong to this offer")
        if slot.is_booked or slot.start_utc <= datetime.now(timezone.utc).replace(tzinfo=None):
            raise HTTPException(409, "Ce créneau est déjà pris ou passé.")
    booking = Booking(offer_id=offer.id, student_id=student.id, status=BookingStatus.PENDING)
    db.add(booking)
    if slot:
        booking.timeslot = slot
        slot.is_booked = True
    db.commit()
    db.refresh(booking)
    return booking


@booking_router.post("/{booking_id}/{action}", response_model=BookingOut)
def decide_booking(booking_id: str, action: str, db: Session = Depends(get_db), me_id: str = Depends(get_user_id)):
    booking = db.query(Booking).filter_by(id=booking_id).with_for_update().first()
    if not booking:
        raise HTTPException(404, "Booking not found")
    if booking.offer.tutor_id != me_id:
        raise HTTPException(403, "Not your offer")
    if action.upper() not in ("ACCEPT", "REJECT"):
        raise HTTPException(400, "Action must be ACCEPT or REJECT")
    if booking.status != BookingStatus.PENDING:
        raise HTTPException(409, "Cette demande a déjà été traitée.")
    if action.upper() == "REJECT":
        if booking.timeslot:
            booking.timeslot.is_booked = False
            booking.timeslot = None
        booking.status = BookingStatus.REJECTED
    else:
        booking.status = BookingStatus.ACCEPTED
    db.commit()
    db.refresh(booking)
    return booking
