"""Cross-route behavior on the isolated SQLite fixture."""
from datetime import datetime, timedelta, timezone

import pytest

from app.models.offer import Offer
from app.models.user import User
from app.models.timeslot import Timeslot
from app.services.auth import _encode_jwt
from app.services.geo_service import postal_code_to_department
from scripts.seed import populate


def auth(user):
    return {"Authorization": f"Bearer {_encode_jwt(user.id)}"}


@pytest.fixture
def lesson(client, tutor_user, student_user):
    tutor, student = auth(tutor_user), auth(student_user)
    offer = client.post("/offers/", headers=tutor, json={"subject": "Python", "price_hour": 30})
    assert offer.status_code == 201
    return tutor, student, offer.json()["id"]


def future(offer_id):
    start = datetime.now(timezone.utc) + timedelta(days=2)
    return {"offer_id": offer_id, "start_utc": start.isoformat(),
            "end_utc": (start + timedelta(hours=1)).isoformat()}


def test_slot_release_and_rebooking(lesson, client):
    tutor, student, offer = lesson
    slot = client.post("/timeslots/", headers=tutor, json=future(offer)).json()
    request = {"offer_id": offer, "timeslot_id": slot["id"]}
    booking = client.post("/bookings/", headers=student, json=request)
    assert booking.status_code == 201
    assert booking.json()["timeslot_id"] == slot["id"]
    assert client.get("/bookings/list/on-my-offers", headers=tutor).json()[0]["timeslot_id"] == slot["id"]
    assert client.post("/bookings/", headers=student, json=request).status_code == 409
    path = "/bookings/" + booking.json()["id"]
    assert client.post(path + "/ACCEPT", headers=student).status_code == 403
    assert client.post(path + "/REJECT", headers=tutor).json()["status"] == "REJECTED"
    assert client.post(path + "/ACCEPT", headers=tutor).status_code == 409
    assert client.post("/bookings/", headers=student, json=request).status_code == 201


def test_overlapping_slots_and_utc(lesson, client):
    tutor, _, offer = lesson
    data = future(offer)
    start = datetime.fromisoformat(data["start_utc"])
    data["start_utc"] = start.astimezone(timezone(timedelta(hours=2))).isoformat()
    created = client.post("/timeslots/", headers=tutor, json=data)
    assert datetime.fromisoformat(created.json()["start_utc"]) == start
    assert client.post("/timeslots/", headers=tutor, json=data).status_code == 409
    data["end_utc"] = data["start_utc"]
    assert client.post("/timeslots/", headers=tutor, json=data).status_code == 400


def test_review_requires_accepted_booking(lesson, tutor_user, client):
    tutor, student, offer = lesson
    booking = client.post("/bookings/", headers=student, json={"offer_id": offer}).json()
    path = "/reviews/for/" + tutor_user.id
    assert client.post(path, headers=student, json={"rating": 5}).status_code == 403
    assert client.post("/bookings/" + booking["id"] + "/ACCEPT", headers=tutor).status_code == 200
    assert client.post(path, headers=student, json={"rating": 6}).status_code == 422
    assert client.post(path, headers=student, json={"rating": 5}).status_code == 200
    summary = client.get("/reviews/of-tutor/" + tutor_user.id + "/summary").json()
    assert (summary["rating_avg"], summary["rating_count"]) == (5, 1)
    assert client.post(path, headers=student, json={"rating": 4}).status_code == 200
    updated = client.get("/reviews/of-tutor/" + tutor_user.id + "/summary").json()
    assert (updated["rating_avg"], updated["rating_count"]) == (4, 1)


def test_profile_roundtrip(lesson, client):
    tutor, student, _ = lesson
    data = {"languages": [" Français ", "Anglais"], "years_experience": 5, "city": "Lyon"}
    path = "/tutors/me/profile"
    assert client.put(path, headers=student, json=data).status_code == 403
    assert client.put(path, headers=tutor, json=data).status_code == 200
    result = client.get(path, headers=tutor).json()
    assert result["years_experience"] == 5
    assert result["languages"] == ["Français", "Anglais"]
    assert client.put(path, headers=tutor, json={"languages": "FR, EN"}).json()["languages"] == ["FR", "EN"]


def test_local_registration_and_recommendations(client, db_session):
    populate(db_session)
    db_session.commit()
    user = {"email": "new@example.com", "first_name": "A", "last_name": "B",
            "role": "student", "password": "test-password", "postal_code": "75016"}
    result = client.post("/auth/register", json=user)
    assert result.status_code == 200
    headers = {"Authorization": "Bearer " + result.json()["access_token"]}
    assert client.get("/auth/me", headers=headers).json()["department"] == "75"
    offers = client.get("/offers/recommendations", headers=headers).json()
    assert {o["subject"] for o in offers} == {"Mathématiques", "Python", "SQL"}
    data = client.get("/search/tutors?postal_code=75012").json()
    assert data["count"] == 1
    assert data["data"][0]["hourly_rate"] == 25
    assert "email" not in data["data"][0]
    assert client.get("/search/tutors?postal_code=abcde").status_code == 422
    assert client.post("/auth/register", json=user).status_code == 409


def test_seed_keeps_existing_records(db_session):
    assert populate(db_session)
    db_session.commit()
    assert not populate(db_session)
    assert [db_session.query(m).count() for m in (User, Offer, Timeslot)] == [4, 6, 12]


def test_bookings_are_scoped(lesson, client, db_session):
    tutor, student, offer = lesson
    booking = client.post("/bookings/", headers=student, json={"offer_id": offer}).json()
    other = User(email="guest@example.com", first_name="Guest", last_name="User")
    db_session.add(other)
    db_session.commit()
    assert client.get("/bookings/").status_code == 401
    assert client.get("/bookings/", headers=auth(other)).json() == []
    path = "/bookings/" + booking["id"]
    assert client.get(path, headers=auth(other)).status_code == 404
    assert client.get(path, headers=tutor).status_code == 200
    assert client.delete("/users/" + other.id, headers=student).status_code == 403


def test_offer_constraints(client, lesson):
    tutor, _, _ = lesson
    for subject, price in (("  ", 22), ("Maths", -4)):
        response = client.post("/offers/", headers=tutor, json={"subject": subject, "price_hour": price})
        assert response.status_code == 422


def test_department_prefixes():
    for code, expected in (("01200", "01"), ("97110", "971"), ("97200", "972"),
                           ("750", None), ("7500A", None), (None, None)):
        assert postal_code_to_department(code) == expected
