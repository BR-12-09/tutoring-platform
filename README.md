# Tutoring platform

Students can search for lessons by subject, price or department. Tutors publish available times and decide which requests to accept. I worked on this French-language app as part of a full-stack course at ESIEE Paris.

**[Try both roles in the offline demo](docs/demo.html)**. Click **Download raw file** and open the HTML file in a browser. The demo uses fictional accounts and resets when you refresh the page.

1. As **Élève · Bob**, find Python, open **Créneaux** and request a lesson.
2. Switch to **Tuteur · Alice** at the top of the page and accept Bob’s request.
3. Switch back to Bob and open **Mes réservations** to review Alice.

![The six sample courses in the student catalogue](docs/catalogue.png)

## When two students pick the same slot

An offer can have several time slots. Each slot can have only one active booking. The [FastAPI booking route](app/routers/booking.py) locks the slot in PostgreSQL, checks its availability and saves the request and slot assignment in one transaction.

When two students requested the same slot at the same time in a local test, only one request reached the tutor. The API returned HTTP 201 for that request and HTTP 409 for the other.

![A pending request for a Python lesson in the tutor’s account](docs/requests.png)

Rejecting a request releases the slot. Accepting it lets the student review the tutor. A second review from the same student updates their previous rating.

## Run the full app

The offline demo simulates the API in memory. To run the JavaScript frontend with FastAPI, SQLAlchemy and PostgreSQL 16, start Docker and run this command from the project root.

```bash
docker compose up --build
```

Open [the web app](http://127.0.0.1:8080/) or [the API docs](http://127.0.0.1:5001/docs). Use **Côté élève** for Bob and **Côté tuteur** for Alice. The API loads the [sample accounts and courses](scripts/sample.json) only when the database is empty. If the sample dates have passed, sign in as a tutor to add new slots.

<details>
<summary>Other accounts, local configuration and shutdown</summary>

The four local accounts use the demo password `pass`.

| Account | Email | Courses |
| --- | --- | --- |
| Bob, student | bob.student@example.com | All subjects |
| Alice | alice.tutor@example.com | Mathematics, Python, SQL |
| Noé | noe.tutor@example.com | English, Physics |
| Inès | ines.tutor@example.com | Spanish |

The API and frontend bind to loopback. PostgreSQL stays on the Compose network. By default, restarting the API invalidates existing sessions. To override the defaults before the first start, set `TUTORING_JWT_KEY` and `TUTORING_DB_PASSWORD` in an untracked `.env.local` and run `docker compose --env-file .env.local up --build`. Keep credentials out of the tracked `.env` file.

Stop the stack with `docker compose down`. The named volume retains the data.

</details>

## Finding a tutor nearby

The [location service](app/services/geo_service.py) estimates the French department from a postal code. For example, `GET /search/tutors?postal_code=75011` finds tutors in Paris. For a signed-in student, `GET /offers/recommendations` returns up to three courses in their department by default. It doesn’t calculate travel distance.

## Tests

Run `docker compose exec api python -m pytest -q` with the stack running, or use a Python 3.12 virtual environment.

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

The tests use SQLite to check registration, permissions, recommendations, scheduling, reviews and the exported demo. The concurrent booking check above used PostgreSQL separately.

After editing the frontend, sample data or [simulation](scripts/preview.js), run `python -m scripts.export_demo` to rebuild the HTML file.

This independent student project was inspired by Superprof. Use fictional data only.
