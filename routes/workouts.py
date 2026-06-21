from datetime import datetime

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from extensions import db
from models import WorkoutSession, Exercise, WORKOUT_TYPES

workouts_bp = Blueprint("workouts", __name__, url_prefix="/api/workouts")


def _parse_date(value):
    if not value:
        return datetime.utcnow().date()
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _get_owned_workout_or_none(workout_id, user_id):
    return WorkoutSession.query.filter_by(id=workout_id, user_id=user_id).first()


# ---------------------------------------------------------------------------
# Workout session CRUD
# ---------------------------------------------------------------------------

@workouts_bp.route("", methods=["GET"])
@jwt_required()
def list_workouts():
    user_id = int(get_jwt_identity())

    query = WorkoutSession.query.filter_by(user_id=user_id)

    workout_type = request.args.get("type")
    if workout_type:
        query = query.filter_by(workout_type=workout_type)

    start = _parse_date(request.args.get("start_date")) if request.args.get("start_date") else None
    end = _parse_date(request.args.get("end_date")) if request.args.get("end_date") else None
    if start:
        query = query.filter(WorkoutSession.date >= start)
    if end:
        query = query.filter(WorkoutSession.date <= end)

    page = request.args.get("page", default=1, type=int)
    per_page = min(request.args.get("per_page", default=20, type=int), 100)

    query = query.order_by(WorkoutSession.date.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        "workouts": [w.to_dict() for w in pagination.items],
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total": pagination.total,
        "total_pages": pagination.pages,
    }), 200


@workouts_bp.route("/<int:workout_id>", methods=["GET"])
@jwt_required()
def get_workout(workout_id):
    user_id = int(get_jwt_identity())
    workout = _get_owned_workout_or_none(workout_id, user_id)
    if not workout:
        return jsonify({"error": "workout not found"}), 404
    return jsonify(workout.to_dict()), 200


@workouts_bp.route("", methods=["POST"])
@jwt_required()
def create_workout():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}

    workout_type = data.get("workout_type", "mixed")
    if workout_type not in WORKOUT_TYPES:
        return jsonify({"error": f"workout_type must be one of {WORKOUT_TYPES}"}), 400

    workout_date = _parse_date(data.get("date"))
    if workout_date is None:
        return jsonify({"error": "date must be in YYYY-MM-DD format"}), 400

    try:
        duration_minutes = int(data.get("duration_minutes", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "duration_minutes must be an integer"}), 400

    workout = WorkoutSession(
        user_id=user_id,
        date=workout_date,
        duration_minutes=duration_minutes,
        workout_type=workout_type,
        notes=data.get("notes"),
    )
    db.session.add(workout)
    db.session.flush()

    # Allow creating exercises inline at workout-creation time.
    exercises_payload = data.get("exercises", [])
    if not isinstance(exercises_payload, list):
        return jsonify({"error": "exercises must be a list"}), 400

    for i, ex in enumerate(exercises_payload):
        name = (ex or {}).get("name")
        if not name:
            db.session.rollback()
            return jsonify({"error": f"exercises[{i}].name is required"}), 400
        exercise = Exercise(
            workout_session_id=workout.id,
            name=name,
            sets=ex.get("sets"),
            reps=ex.get("reps"),
            weight_kg=ex.get("weight_kg"),
            duration_seconds=ex.get("duration_seconds"),
            order=ex.get("order", i),
        )
        db.session.add(exercise)

    db.session.commit()
    return jsonify(workout.to_dict()), 201


@workouts_bp.route("/<int:workout_id>", methods=["PUT"])
@jwt_required()
def update_workout(workout_id):
    user_id = int(get_jwt_identity())
    workout = _get_owned_workout_or_none(workout_id, user_id)
    if not workout:
        return jsonify({"error": "workout not found"}), 404

    data = request.get_json(silent=True) or {}

    if "date" in data:
        new_date = _parse_date(data["date"])
        if new_date is None:
            return jsonify({"error": "date must be in YYYY-MM-DD format"}), 400
        workout.date = new_date

    if "duration_minutes" in data:
        try:
            workout.duration_minutes = int(data["duration_minutes"])
        except (TypeError, ValueError):
            return jsonify({"error": "duration_minutes must be an integer"}), 400

    if "workout_type" in data:
        if data["workout_type"] not in WORKOUT_TYPES:
            return jsonify({"error": f"workout_type must be one of {WORKOUT_TYPES}"}), 400
        workout.workout_type = data["workout_type"]

    if "notes" in data:
        workout.notes = data["notes"]

    db.session.commit()
    return jsonify(workout.to_dict()), 200


@workouts_bp.route("/<int:workout_id>", methods=["DELETE"])
@jwt_required()
def delete_workout(workout_id):
    user_id = int(get_jwt_identity())
    workout = _get_owned_workout_or_none(workout_id, user_id)
    if not workout:
        return jsonify({"error": "workout not found"}), 404

    db.session.delete(workout)
    db.session.commit()
    return jsonify({"message": "workout deleted"}), 200


# ---------------------------------------------------------------------------
# Exercises nested under a workout session
# ---------------------------------------------------------------------------

@workouts_bp.route("/<int:workout_id>/exercises", methods=["POST"])
@jwt_required()
def add_exercise(workout_id):
    user_id = int(get_jwt_identity())
    workout = _get_owned_workout_or_none(workout_id, user_id)
    if not workout:
        return jsonify({"error": "workout not found"}), 404

    data = request.get_json(silent=True) or {}
    name = data.get("name")
    if not name:
        return jsonify({"error": "name is required"}), 400

    exercise = Exercise(
        workout_session_id=workout.id,
        name=name,
        sets=data.get("sets"),
        reps=data.get("reps"),
        weight_kg=data.get("weight_kg"),
        duration_seconds=data.get("duration_seconds"),
        order=data.get("order", len(workout.exercises)),
    )
    db.session.add(exercise)
    db.session.commit()
    return jsonify(exercise.to_dict()), 201


@workouts_bp.route("/<int:workout_id>/exercises/<int:exercise_id>", methods=["PUT"])
@jwt_required()
def update_exercise(workout_id, exercise_id):
    user_id = int(get_jwt_identity())
    workout = _get_owned_workout_or_none(workout_id, user_id)
    if not workout:
        return jsonify({"error": "workout not found"}), 404

    exercise = Exercise.query.filter_by(id=exercise_id, workout_session_id=workout_id).first()
    if not exercise:
        return jsonify({"error": "exercise not found"}), 404

    data = request.get_json(silent=True) or {}
    for field in ("name", "sets", "reps", "weight_kg", "duration_seconds", "order"):
        if field in data:
            setattr(exercise, field, data[field])

    db.session.commit()
    return jsonify(exercise.to_dict()), 200


@workouts_bp.route("/<int:workout_id>/exercises/<int:exercise_id>", methods=["DELETE"])
@jwt_required()
def delete_exercise(workout_id, exercise_id):
    user_id = int(get_jwt_identity())
    workout = _get_owned_workout_or_none(workout_id, user_id)
    if not workout:
        return jsonify({"error": "workout not found"}), 404

    exercise = Exercise.query.filter_by(id=exercise_id, workout_session_id=workout_id).first()
    if not exercise:
        return jsonify({"error": "exercise not found"}), 404

    db.session.delete(exercise)
    db.session.commit()
    return jsonify({"message": "exercise deleted"}), 200
