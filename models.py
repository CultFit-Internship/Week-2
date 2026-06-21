from datetime import datetime, date
from extensions import db, bcrypt


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    profile = db.relationship(
        "UserProfile", backref="user", uselist=False, cascade="all, delete-orphan"
    )
    workouts = db.relationship(
        "WorkoutSession", backref="user", cascade="all, delete-orphan",
        order_by="desc(WorkoutSession.date)"
    )

    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "profile": self.profile.to_dict() if self.profile else None,
        }


# Allowed values kept as plain tuples (not DB enums) so they're easy to
# validate against in the routes and to extend later without a migration.
GOAL_CHOICES = ("weight_loss", "muscle_gain", "endurance", "general_fitness", "strength")
EXPERIENCE_CHOICES = ("beginner", "intermediate", "advanced")
EQUIPMENT_CHOICES = (
    "none", "dumbbells", "barbell", "kettlebell", "resistance_bands",
    "pull_up_bar", "bench", "full_gym",
)


class UserProfile(db.Model):
    __tablename__ = "user_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)

    height_cm = db.Column(db.Float, nullable=False)
    weight_kg = db.Column(db.Float, nullable=False)
    age = db.Column(db.Integer, nullable=True)
    goal = db.Column(db.String(30), nullable=False, default="general_fitness")
    experience_level = db.Column(db.String(20), nullable=False, default="beginner")
    # Stored as a comma-separated string of EQUIPMENT_CHOICES values.
    equipment = db.Column(db.String(255), nullable=False, default="none")

    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def equipment_list(self):
        return [e.strip() for e in self.equipment.split(",") if e.strip()]

    def bmi(self):
        if not self.height_cm:
            return None
        height_m = self.height_cm / 100
        return round(self.weight_kg / (height_m ** 2), 1)

    def to_dict(self):
        return {
            "height_cm": self.height_cm,
            "weight_kg": self.weight_kg,
            "age": self.age,
            "goal": self.goal,
            "experience_level": self.experience_level,
            "equipment": self.equipment_list(),
            "bmi": self.bmi(),
        }


WORKOUT_TYPES = ("cardio", "strength", "flexibility", "hiit", "mixed", "rest")


class WorkoutSession(db.Model):
    __tablename__ = "workout_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    date = db.Column(db.Date, nullable=False, default=date.today)
    duration_minutes = db.Column(db.Integer, nullable=False, default=0)
    workout_type = db.Column(db.String(20), nullable=False, default="mixed")
    notes = db.Column(db.String(500), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    exercises = db.relationship(
        "Exercise", backref="workout_session", cascade="all, delete-orphan",
        order_by="Exercise.order"
    )

    def to_dict(self, include_exercises=True):
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "date": self.date.isoformat() if self.date else None,
            "duration_minutes": self.duration_minutes,
            "workout_type": self.workout_type,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_exercises:
            data["exercises"] = [e.to_dict() for e in self.exercises]
        return data


class Exercise(db.Model):
    __tablename__ = "exercises"

    id = db.Column(db.Integer, primary_key=True)
    workout_session_id = db.Column(
        db.Integer, db.ForeignKey("workout_sessions.id"), nullable=False
    )

    name = db.Column(db.String(120), nullable=False)
    sets = db.Column(db.Integer, nullable=True)
    reps = db.Column(db.Integer, nullable=True)
    weight_kg = db.Column(db.Float, nullable=True)
    duration_seconds = db.Column(db.Integer, nullable=True)  # for time-based exercises
    order = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "workout_session_id": self.workout_session_id,
            "name": self.name,
            "sets": self.sets,
            "reps": self.reps,
            "weight_kg": self.weight_kg,
            "duration_seconds": self.duration_seconds,
            "order": self.order,
        }
