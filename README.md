# Tutoring Platform

A full-stack course project at ESIEE Paris. Students can compare tutoring offers, request a time slot and review a tutor after a booking is accepted. Tutors manage their availability, incoming requests and profiles. The interface is in French.

**[Try the offline demo](docs/demo.html)** · Open the file on GitHub, click **Download raw file**, then open the downloaded HTML in a browser. It contains six courses and four fictional accounts. The demo simulates the API in memory and resets on reload.

1. As **Élève · Bob**, search for Python, select **Créneaux** and book a time.
2. Switch to **Tuteur · Alice** in the top menu and accept the request.
3. Switch back to Bob and open **Mes réservations** to leave a review.

![The French student catalogue with subject, hourly rate and department filters](docs/catalogue.png)

## How bookings work

The live application uses a vanilla JavaScript frontend, a **FastAPI** service with **Pydantic** schemas and **SQLAlchemy** models backed by **PostgreSQL 16**.

- Students can request a class with a published time slot or agree on a time later. A request starts as `PENDING`.
- For a specific slot, the API locks the PostgreSQL row and saves both the booking and its link to the slot in one transaction. When two students request the same slot concurrently, one receives HTTP 201 and the other HTTP 409.
- The tutor who owns the offer can accept or reject a pending booking. Rejection releases the slot. The browser displays times in the viewer’s local time zone.
- An accepted booking lets the student review that tutor. A later review from the same student updates their previous rating.

![Tutor side of a Python lesson request](docs/requests.png)

## Run the full application locally

With Docker and Docker Compose v2 running, open a terminal in the project root and run the following command.

```bash
docker compose up --build
```

Open [the web interface](http://127.0.0.1:8080/) or [the interactive API documentation](http://127.0.0.1:5001/docs). The API waits for PostgreSQL, creates the tables and seeds an empty database. The sample includes three tutors, one student and two upcoming slots for each of the six offers. Restarting the stack preserves existing data. If sample slots have passed, sign in as the tutor to publish new ones.

The welcome screen has shortcuts for Bob and Alice. To test the other accounts, sign in using the sample password `pass`. These accounts are for local testing only.

| Role | Email | Courses |
| --- | --- | --- |
| Student | bob.student@example.com | All subjects |
| Tutor | alice.tutor@example.com | Mathematics, Python, SQL |
| Tutor | noe.tutor@example.com | English, Physics |
| Tutor | ines.tutor@example.com | Spanish |

Use `docker compose down` to stop the stack. The named database volume is retained. This revision uses a separate volume to leave older course data untouched.

## Search and recommendations

The catalogue filters by subject, price and the signed-in user’s department. The API also supports `GET /search/tutors?postal_code=75011` and authenticated `GET /offers/recommendations`. The latter returns up to three local offers by default. Both use a postal-code prefix heuristic. This is an approximate department match, with no distance calculation or machine learning.

## Tests and development

Run the tests in a running Compose stack with `docker compose exec api python -m pytest -q`. Or use Python 3.12 from a virtual environment in the project root.

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

The test suite uses isolated SQLite databases and checks authentication, roles, profile updates, recommendations, scheduling, reviews and the exported preview. PostgreSQL row locking requires a separate integration check with concurrent requests.

After changing the frontend, [sample data](scripts/sample.json) or [offline simulation](scripts/preview.js), run `python -m scripts.export_demo` to rebuild the HTML file before testing.

## Scope and configuration

This is a local academic prototype inspired by Superprof. It has no affiliation with Superprof. There is no payment or messaging service.

The Compose configuration binds the web and API ports to loopback. PostgreSQL stays on the Compose network. By default, the API creates a session signing key on startup, so a restart invalidates existing sessions. For optional local overrides, put `TUTORING_JWT_KEY` and `TUTORING_DB_PASSWORD` in an untracked `.env.local` file before first startup and use `docker compose --env-file .env.local up --build`. Keep the tracked `.env` file empty of credentials. Use only fictional data in this demo.
