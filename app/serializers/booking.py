from pydantic import BaseModel, ConfigDict
from app.models.booking import BookingStatus


class BookingCreate(BaseModel):
    offer_id: str
    timeslot_id: str | None = None


class BookingOut(BookingCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    student_id: str
    status: BookingStatus
