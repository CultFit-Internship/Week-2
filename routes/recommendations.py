from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from models import UserProfile
from recommendation import get_recommendation

recommendations_bp = Blueprint("recommendations", __name__, url_prefix="/api/recommendations")


@recommendations_bp.route("", methods=["GET"])
@jwt_required()
def get_my_recommendation():
    user_id = int(get_jwt_identity())
    profile = UserProfile.query.filter_by(user_id=user_id).first()

    if not profile:
        return jsonify({
            "error": "no profile found. Submit POST /api/auth/profile with height_cm, "
                     "weight_kg, goal and equipment first."
        }), 404

    return jsonify(get_recommendation(profile)), 200
