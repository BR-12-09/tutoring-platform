"""Approximate French department matching from five-digit postal codes."""
from sqlalchemy.orm import Session, selectinload

from app.models.user import User, UserRole


def postal_code_to_department(postal_code: str | None) -> str | None:
    code = (postal_code or "").strip()
    if len(code) != 5 or not code.isascii() or not code.isdigit():
        return None
    if code.startswith(("97", "98")):
        return code[:3]
    if code.startswith("20"):
        return "2B" if code.startswith(("202", "206")) else "2A"
    return code[:2]


def get_tutors_by_department(db: Session, postal_code: str) -> list[dict]:
    department = postal_code_to_department(postal_code)
    if not department:
        return []
    users = (db.query(User).options(selectinload(User.tutor_profile), selectinload(User.offers))
             .filter(User.role == UserRole.tutor, User.department == department)
             .order_by(User.first_name, User.id).all())
    results = []
    for user in users:
        profile = user.tutor_profile
        prices = [float(offer.price_hour) for offer in user.offers]
        results.append({
            "user_id": user.id, "first_name": user.first_name, "last_name": user.last_name,
            "department": user.department, "city": profile.city if profile else user.city,
            "bio": profile.bio if profile else None,
            "years_experience": profile.years_experience if profile else None,
            "subjects": sorted({offer.subject for offer in user.offers}),
            "hourly_rate": min(prices, default=None),
        })
    return results
