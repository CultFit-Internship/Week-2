from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token, create_refresh_token, jwt_required,
    get_jwt_identity,
)

from extensions import db
from models import User, UserProfile, GOAL_CHOICES, EXPERIENCE_CHOICES, EQUIPMENT_CHOICES
from recommendation import get_recommendation

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _validate_profile_payload(data):
    """Validate optional onboarding profile data. Returns (clean_dict, error_message)."""
    if data is None:
        return None, None

    try:
        height_cm = float(data["height_cm"])
        weight_kg = float(data["weight_kg"])
    except (KeyError, TypeError, ValueError):
        return None, "profile.height_cm and profile.weight_kg are required numbers"

    if height_cm <= 0 or height_cm > 300:
        return None, "profile.height_cm must be a realistic value in centimeters"
    if weight_kg <= 0 or weight_kg > 500:
        return None, "profile.weight_kg must be a realistic value in kilograms"

    goal = data.get("goal", "general_fitness")
    if goal not in GOAL_CHOICES:
        return None, f"profile.goal must be one of {GOAL_CHOICES}"

    experience_level = data.get("experience_level", "beginner")
    if experience_level not in EXPERIENCE_CHOICES:
        return None, f"profile.experience_level must be one of {EXPERIENCE_CHOICES}"

    equipment = data.get("equipment", ["none"])
    if not isinstance(equipment, list) or not equipment:
        equipment = ["none"]
    invalid = [e for e in equipment if e not in EQUIPMENT_CHOICES]
    if invalid:
        return None, f"profile.equipment contains invalid values {invalid}; allowed: {EQUIPMENT_CHOICES}"

    age = data.get("age")
    if age is not None:
        try:
            age = int(age)
            if age <= 0 or age > 120:
                return None, "profile.age must be a realistic value"
        except (TypeError, ValueError):
            return None, "profile.age must be an integer"

    return {
        "height_cm": height_cm,
        "weight_kg": weight_kg,
        "age": age,
        "goal": goal,
        "experience_level": experience_level,
        "equipment": ",".join(sorted(set(equipment))),
    }, None


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not username or not email or not password:
        return jsonify({"error": "username, email and password are required"}), 400
    if len(password) < 8:
        return jsonify({"error": "password must be at least 8 characters"}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({"error": "username already taken"}), 409
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "email already registered"}), 409

    # Onboarding profile is optional at register time, but if any profile
    # fields are sent they must be valid.
    profile_data = None
    if "profile" in data:
        profile_data, err = _validate_profile_payload(data["profile"])
        if err:
            return jsonify({"error": err}), 400

    user = User(username=username, email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()  # get user.id without committing yet

    if profile_data:
        profile = UserProfile(user_id=user.id, **profile_data)
        db.session.add(profile)

    db.session.commit()

    response = {"message": "user registered successfully", "user": user.to_dict()}

    if user.profile:
        response["recommendation"] = get_recommendation(user.profile)

    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))
    response["access_token"] = access_token
    response["refresh_token"] = refresh_token

    return jsonify(response), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get("username") or data.get("email") or "").strip()
    password = data.get("password") or ""

    if not identifier or not password:
        return jsonify({"error": "username/email and password are required"}), 400

    user = User.query.filter(
        (User.username == identifier) | (User.email == identifier.lower())
    ).first()

    if not user or not user.check_password(password):
        return jsonify({"error": "invalid credentials"}), 401

    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    return jsonify({
        "message": "login successful",
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": user.to_dict(),
    }), 200


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    new_token = create_access_token(identity=user_id)
    return jsonify({"access_token": new_token}), 200


@auth_bp.route("/profile", methods=["GET"])
@jwt_required()
def get_profile():
    user_id = get_jwt_identity()
    user = User.query.get_or_404(int(user_id))
    return jsonify(user.to_dict()), 200


@auth_bp.route("/profile", methods=["POST", "PUT"])
@jwt_required()
def upsert_profile():
    """Create or update the onboarding profile (height/weight/goal/equipment)."""
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}

    profile_data, err = _validate_profile_payload(data)
    if err:
        return jsonify({"error": err}), 400
    if profile_data is None:
        return jsonify({"error": "request body with profile fields is required"}), 400

    profile = UserProfile.query.filter_by(user_id=user_id).first()
    if profile:
        for key, value in profile_data.items():
            setattr(profile, key, value)
        profile.updated_at = datetime.now(timezone.utc)
    else:
        profile = UserProfile(user_id=user_id, **profile_data)
        db.session.add(profile)

    db.session.commit()

    return jsonify({
        "message": "profile saved",
        "profile": profile.to_dict(),
        "recommendation": get_recommendation(profile),
    }), 200
