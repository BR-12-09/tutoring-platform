from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, field_serializer, field_validator


class TimeslotIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    offer_id: str
    start_utc: datetime
    end_utc: datetime

    @field_validator("start_utc", "end_utc")
    @classmethod
    def to_utc(cls, value):
        # The existing schema stores UTC without an offset. Naive input is UTC.
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    @field_serializer("start_utc", "end_utc")
    def write_utc(self, value):
        return value.replace(tzinfo=timezone.utc).isoformat()


class TimeslotOut(TimeslotIn):
    id: str
    is_booked: bool
