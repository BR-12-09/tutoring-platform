from pydantic import BaseModel, ConfigDict, Field, field_validator


class TutorProfileIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    bio: str | None = None
    city: str | None = None
    languages: list[str] | None = None
    years_experience: int | None = Field(default=None, ge=0, le=100)
    photo_url: str | None = None

    @field_validator("languages", mode="before")
    @classmethod
    def parse_languages(cls, value):
        # The existing database stores comma-separated strings.
        if isinstance(value, str):
            value = value.split(",")
        if isinstance(value, list):
            if any(not isinstance(item, str) or "," in item for item in value):
                raise ValueError("Provide one language per entry")
            return list(dict.fromkeys(item.strip() for item in value if item.strip()))
        return value


class TutorProfileOut(TutorProfileIn):
    id: str
    user_id: str
