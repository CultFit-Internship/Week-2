# Workout Logger API

A Flask REST API for logging workouts, with JWT authentication and a
rule-based workout recommendation engine based on a user's height, weight,
goal, and available equipment.

## Project structure

```
fitness_api/
├── app.py                  # App factory, entry point (run this)
├── config.py                # Config (reads env vars)
├── extensions.py             # Shared db / bcrypt / jwt instances
├── models.py                 # User, UserProfile, WorkoutSession, Exercise
├── recommendation.py         # Rule-based recommendation engine
├── routes/
│   ├── auth.py                # /api/auth/* (register, login, profile)
│   ├── workouts.py            # /api/workouts/* (CRUD + nested exercises)
│   └── recommendations.py     # /api/recommendations
├── requirements.txt
└── .env.example
```

## Setup

```bash
python3 -m venv venv
. venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env       # then edit the secrets
python app.py
```

The app runs on `http://localhost:5000` and creates a local SQLite database
(`fitness.db`) automatically on first run. Set `DATABASE_URL` in `.env` to
point at Postgres/MySQL instead for production use.

## Authentication

All endpoints under `/api/workouts` and `/api/recommendations` require a
JWT access token in the `Authorization: Bearer <token>` header. Tokens are
issued by `/api/auth/register` and `/api/auth/login`, and expire after 1
hour (use `/api/auth/refresh` with the refresh token to get a new one).

## Endpoints

### Auth

| Method | Path | Description |
|---|---|---|
| POST | `/api/auth/register` | Create a user. Optionally include `profile` to onboard immediately. |
| POST | `/api/auth/login` | Log in with `username` (or `email`) + `password`. |
| POST | `/api/auth/refresh` | Exchange a refresh token for a new access token. |
| GET | `/api/auth/profile` | Get the current user + their onboarding profile. |
| POST/PUT | `/api/auth/profile` | Create or update the onboarding profile (height, weight, goal, equipment). Returns a fresh recommendation. |

**Register example**

```json
POST /api/auth/register
{
  "username": "alice",
  "email": "alice@example.com",
  "password": "supersecret1",
  "profile": {
    "height_cm": 165,
    "weight_kg": 70,
    "age": 29,
    "goal": "weight_loss",
    "experience_level": "beginner",
    "equipment": ["none", "dumbbells"]
  }
}
```

`goal` must be one of: `weight_loss`, `muscle_gain`, `endurance`, `strength`, `general_fitness`.
`experience_level` must be one of: `beginner`, `intermediate`, `advanced`.
`equipment` items must be from: `none`, `dumbbells`, `barbell`, `kettlebell`, `resistance_bands`, `pull_up_bar`, `bench`, `full_gym`.

The `profile` block is optional — a user can register without it and submit
it later via `POST /api/auth/profile`.

### Workouts

| Method | Path | Description |
|---|---|---|
| GET | `/api/workouts` | List the current user's workouts. Supports `?type=`, `?start_date=`, `?end_date=`, `?page=`, `?per_page=`. |
| POST | `/api/workouts` | Create a workout session (optionally with an inline `exercises` list). |
| GET | `/api/workouts/<id>` | Get one workout. |
| PUT | `/api/workouts/<id>` | Update a workout's date/duration/type/notes. |
| DELETE | `/api/workouts/<id>` | Delete a workout (and its exercises). |
| POST | `/api/workouts/<id>/exercises` | Add an exercise to a workout. |
| PUT | `/api/workouts/<id>/exercises/<ex_id>` | Update an exercise. |
| DELETE | `/api/workouts/<id>/exercises/<ex_id>` | Remove an exercise. |

**Create workout example**

```json
POST /api/workouts
{
  "date": "2026-06-20",
  "duration_minutes": 45,
  "workout_type": "hiit",
  "notes": "Morning session",
  "exercises": [
    {"name": "Burpees", "sets": 3, "reps": 15},
    {"name": "Plank", "sets": 3, "duration_seconds": 45}
  ]
}
```

`workout_type` must be one of: `cardio`, `strength`, `flexibility`, `hiit`, `mixed`, `rest`.

A user can only ever see/edit/delete their own workouts — the user id is
taken from the JWT, never from the request body.

### Recommendations

| Method | Path | Description |
|---|---|---|
| GET | `/api/recommendations` | Returns a weekly plan + one sample session built from the user's saved profile. |

The engine filters a small built-in exercise library by the equipment the
user has, weights the selection toward categories that suit their goal
(e.g. cardio + circuits for weight loss, heavier compound lifts for
strength), and applies a sets/reps/rest scheme adjusted for the user's
experience level. It also reports BMI as a general reference point. This is
rule-based guidance, not medical advice — the response includes a
disclaimer to that effect.

## Notes / possible next steps

- Passwords are hashed with bcrypt (`flask-bcrypt`); plaintext passwords are
  never stored.
- JWTs are signed with `JWT_SECRET_KEY` — set a strong, unique value in
  production (`.env`, not committed).
- SQLite is used by default for easy local setup; switch `DATABASE_URL` to
  Postgres/MySQL for production.
- The recommendation engine is intentionally simple/rule-based so it's easy
  to reason about and extend (e.g. add more exercises, add injury/limitation
  fields, generate a full weekly schedule instead of one sample session).
