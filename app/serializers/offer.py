from pydantic import BaseModel, Field, ConfigDict
from typing import Optional

class OfferCreate(BaseModel):
    subject: str = Field(min_length=1, max_length=120, pattern=r"\S")
    description: Optional[str] = None
    price_hour: float = Field(ge=0.01, le=999999, allow_inf_nan=False)

class OfferOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tutor_id: str
    subject: str
    description: str | None
    price_hour: float
