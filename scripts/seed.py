"""Populate a fresh local demo without deleting or changing existing accounts."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json

from app.database import BaseSQL, SessionLocal, engine
from app.models.user import User, UserRole
from app.models.offer import Offer
from app.models.booking import Booking  # noqa: F401 - register related tables
from app.models.tutor_profile import TutorProfile
from app.models.review import Review  # noqa: F401
from app.models.timeslot import Timeslot
from app.services.auth import hash_password
from app.services.geo_service import postal_code_to_department

SAMPLE = Path(__file__).with_name("sample.json")


def add_account(db, record, role):
    user = User(**{k: record[k] for k in ("first_name", "last_name", "email", "postal_code")},
                role=role, department=postal_code_to_department(record["postal_code"]),
                city=record.get("city"), hashed_password=hash_password("pass"))
    db.add(user)
    db.flush()
    if role == UserRole.tutor:
        db.add(TutorProfile(user_id=user.id, city=user.city, bio=record["bio"],
                            languages=",".join(record["languages"]),
                            years_experience=record["years_experience"]))
    return user


def populate(db):
    """Only add sample accounts to an empty database. Repeated starts are safe."""
    if db.query(User.id).first():
        return False
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    add_account(db, sample["student"], UserRole.student)
    tutors = [add_account(db, row, UserRole.tutor) for row in sample["tutors"]]
    midnight = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
    for index, row in enumerate(sample["offers"]):
        tutor = tutors[row["teacher"]]
        offer = Offer(tutor_id=tutor.id, subject=row["subject"], description=row["description"],
                      price_hour=row["price_hour"])
        db.add(offer)
        db.flush()
        for days in (1, 3):
            start = midnight + timedelta(days=days, hours=9 + index)
            db.add(Timeslot(offer_id=offer.id, start_utc=start, end_utc=start + timedelta(hours=1)))
    return True


def run():
    BaseSQL.metadata.create_all(bind=engine)
    with SessionLocal.begin() as db:
        inserted = populate(db)
    print("Sample loaded." if inserted else "Existing data preserved.")


if __name__ == "__main__":
    run()
