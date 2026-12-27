from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field, field_serializer


class ReviewIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


class ReviewOut(ReviewIn):
    id: str
    tutor_id: str
    created_at: datetime

    @field_serializer("created_at")
    def write_utc(self, value):
        return value.replace(tzinfo=timezone.utc).isoformat()
