"""
Recommendation engine.

Given a user's profile (height, weight, goal, equipment, experience level),
this module builds a suggested weekly workout split plus a concrete sample
session (exercise list with sets/reps/duration) for the user's primary goal.

This is a rule-based recommender (no ML) — it filters a small exercise
library by available equipment, then applies a sets/reps/rest scheme based
on the user's goal and experience level. It is meant as a sensible starting
point, not personalized medical or coaching advice.
"""

# ---------------------------------------------------------------------------
# Exercise library
# Each exercise lists the equipment it requires ("none" = bodyweight, always
# available) and which goals it's well suited for.
# ---------------------------------------------------------------------------
EXERCISE_LIBRARY = [
    # Bodyweight
    {"name": "Push-ups", "equipment": "none", "category": "strength_upper",
     "goals": ["muscle_gain", "strength", "general_fitness"]},
    {"name": "Bodyweight Squats", "equipment": "none", "category": "strength_lower",
     "goals": ["muscle_gain", "strength", "general_fitness", "weight_loss"]},
    {"name": "Lunges", "equipment": "none", "category": "strength_lower",
     "goals": ["muscle_gain", "general_fitness", "weight_loss"]},
    {"name": "Plank", "equipment": "none", "category": "core", "time_based": True,
     "goals": ["general_fitness", "strength", "weight_loss", "endurance"]},
    {"name": "Mountain Climbers", "equipment": "none", "category": "cardio", "time_based": True,
     "goals": ["weight_loss", "endurance", "general_fitness"]},
    {"name": "Burpees", "equipment": "none", "category": "cardio",
     "goals": ["weight_loss", "endurance"]},
    {"name": "Jumping Jacks", "equipment": "none", "category": "cardio", "time_based": True,
     "goals": ["weight_loss", "endurance"]},
    {"name": "High Knees", "equipment": "none", "category": "cardio", "time_based": True,
     "goals": ["weight_loss", "endurance"]},
    {"name": "Glute Bridges", "equipment": "none", "category": "strength_lower",
     "goals": ["muscle_gain", "general_fitness", "strength"]},
    {"name": "Tricep Dips (chair)", "equipment": "none", "category": "strength_upper",
     "goals": ["muscle_gain", "general_fitness"]},
    {"name": "Bicycle Crunches", "equipment": "none", "category": "core",
     "goals": ["general_fitness", "weight_loss"]},
    {"name": "Wall Sit", "equipment": "none", "category": "strength_lower", "time_based": True,
     "goals": ["endurance", "strength", "general_fitness"]},

    # Resistance bands
    {"name": "Band Rows", "equipment": "resistance_bands", "category": "strength_upper",
     "goals": ["muscle_gain", "general_fitness", "strength"]},
    {"name": "Band Squats", "equipment": "resistance_bands", "category": "strength_lower",
     "goals": ["muscle_gain", "general_fitness", "weight_loss"]},
    {"name": "Band Lateral Walks", "equipment": "resistance_bands", "category": "strength_lower",
     "goals": ["general_fitness", "endurance"]},
    {"name": "Band Chest Press", "equipment": "resistance_bands", "category": "strength_upper",
     "goals": ["muscle_gain", "general_fitness"]},

    # Dumbbells
    {"name": "Dumbbell Goblet Squats", "equipment": "dumbbells", "category": "strength_lower",
     "goals": ["muscle_gain", "strength", "general_fitness"]},
    {"name": "Dumbbell Shoulder Press", "equipment": "dumbbells", "category": "strength_upper",
     "goals": ["muscle_gain", "strength", "general_fitness"]},
    {"name": "Dumbbell Bicep Curls", "equipment": "dumbbells", "category": "strength_upper",
     "goals": ["muscle_gain", "general_fitness"]},
    {"name": "Dumbbell Romanian Deadlift", "equipment": "dumbbells", "category": "strength_lower",
     "goals": ["muscle_gain", "strength"]},
    {"name": "Dumbbell Rows", "equipment": "dumbbells", "category": "strength_upper",
     "goals": ["muscle_gain", "strength", "general_fitness"]},
    {"name": "Dumbbell Lunges", "equipment": "dumbbells", "category": "strength_lower",
     "goals": ["muscle_gain", "weight_loss", "general_fitness"]},

    # Kettlebell
    {"name": "Kettlebell Swings", "equipment": "kettlebell", "category": "cardio",
     "goals": ["weight_loss", "endurance", "strength"]},
    {"name": "Kettlebell Goblet Squats", "equipment": "kettlebell", "category": "strength_lower",
     "goals": ["muscle_gain", "strength", "general_fitness"]},

    # Pull-up bar
    {"name": "Pull-ups", "equipment": "pull_up_bar", "category": "strength_upper",
     "goals": ["muscle_gain", "strength"]},
    {"name": "Hanging Knee Raises", "equipment": "pull_up_bar", "category": "core",
     "goals": ["general_fitness", "strength"]},

    # Barbell / full gym
    {"name": "Barbell Back Squat", "equipment": "barbell", "category": "strength_lower",
     "goals": ["strength", "muscle_gain"]},
    {"name": "Barbell Deadlift", "equipment": "barbell", "category": "strength_lower",
     "goals": ["strength", "muscle_gain"]},
    {"name": "Barbell Bench Press", "equipment": "barbell", "category": "strength_upper",
     "goals": ["strength", "muscle_gain"]},
    {"name": "Treadmill Intervals", "equipment": "full_gym", "category": "cardio", "time_based": True,
     "goals": ["weight_loss", "endurance"]},
    {"name": "Rowing Machine", "equipment": "full_gym", "category": "cardio", "time_based": True,
     "goals": ["weight_loss", "endurance"]},
    {"name": "Lat Pulldown", "equipment": "full_gym", "category": "strength_upper",
     "goals": ["muscle_gain", "strength"]},
    {"name": "Leg Press", "equipment": "full_gym", "category": "strength_lower",
     "goals": ["muscle_gain", "strength"]},
]

# "full_gym" implies every other piece of equipment is also available.
EQUIPMENT_IMPLIES = {
    "full_gym": {"dumbbells", "barbell", "kettlebell", "bench", "pull_up_bar", "resistance_bands"},
}

# Sets/reps/rest scheme per goal. "reps" is a (low, high) range; time-based
# exercises use "seconds" instead. Adjusted slightly by experience level.
GOAL_SCHEME = {
    "weight_loss": {
        "sets": 3, "reps": (12, 15), "seconds": (30, 45), "rest_seconds": 30,
        "session_focus": "Full-body circuit style training with short rest to keep heart rate elevated.",
        "preferred_categories": ["cardio", "strength_lower", "strength_upper", "core"],
        "sessions_per_week": 4,
        "workout_type": "hiit",
    },
    "muscle_gain": {
        "sets": 4, "reps": (8, 12), "seconds": (30, 30), "rest_seconds": 75,
        "session_focus": "Moderate reps with controlled tempo and progressive overload.",
        "preferred_categories": ["strength_upper", "strength_lower", "core"],
        "sessions_per_week": 4,
        "workout_type": "strength",
    },
    "endurance": {
        "sets": 3, "reps": (15, 20), "seconds": (45, 60), "rest_seconds": 20,
        "session_focus": "Higher reps/time with minimal rest to build muscular and cardio endurance.",
        "preferred_categories": ["cardio", "strength_lower", "core"],
        "sessions_per_week": 5,
        "workout_type": "cardio",
    },
    "strength": {
        "sets": 5, "reps": (4, 6), "seconds": (20, 20), "rest_seconds": 120,
        "session_focus": "Low reps, heavier load, long rest for maximal strength gains.",
        "preferred_categories": ["strength_lower", "strength_upper"],
        "sessions_per_week": 3,
        "workout_type": "strength",
    },
    "general_fitness": {
        "sets": 3, "reps": (10, 12), "seconds": (30, 40), "rest_seconds": 45,
        "session_focus": "Balanced mix of strength, cardio and core for overall fitness.",
        "preferred_categories": ["strength_upper", "strength_lower", "cardio", "core"],
        "sessions_per_week": 3,
        "workout_type": "mixed",
    },
}

EXPERIENCE_ADJUSTMENT = {
    # multiplier applied to sets, and exercises picked per session
    "beginner": {"set_delta": -1, "exercise_count": 5},
    "intermediate": {"set_delta": 0, "exercise_count": 6},
    "advanced": {"set_delta": 1, "exercise_count": 8},
}


def _expand_equipment(equipment_list):
    """Expand shorthand like 'full_gym' into the individual tools it implies."""
    expanded = set(equipment_list) | {"none"}
    for item in list(expanded):
        if item in EQUIPMENT_IMPLIES:
            expanded |= EQUIPMENT_IMPLIES[item]
    return expanded


def _bmi_note(bmi):
    if bmi is None:
        return None
    if bmi < 18.5:
        return "BMI suggests you're in the underweight range; consider pairing training with a calorie surplus."
    if bmi < 25:
        return "BMI is in the typical healthy range."
    if bmi < 30:
        return "BMI suggests you're in the overweight range; combining strength work with cardio can help."
    return "BMI suggests you're in the obese range; lower-impact cardio plus strength training is a good starting point."


def get_recommendation(profile):
    """
    profile: a UserProfile instance (or any object exposing goal,
    experience_level, equipment_list(), bmi()).
    Returns a dict with a weekly plan summary and one fully detailed sample session.
    """
    goal = profile.goal if profile.goal in GOAL_SCHEME else "general_fitness"
    experience = profile.experience_level if profile.experience_level in EXPERIENCE_ADJUSTMENT else "beginner"
    scheme = GOAL_SCHEME[goal]
    adj = EXPERIENCE_ADJUSTMENT[experience]

    available_equipment = _expand_equipment(profile.equipment_list())

    # Filter library: exercise must be usable with available equipment and
    # tagged for this goal.
    candidates = [
        ex for ex in EXERCISE_LIBRARY
        if ex["equipment"] in available_equipment and goal in ex["goals"]
    ]

    # If filtering by goal leaves too few options (e.g. unusual equipment
    # combo), fall back to any exercise usable with the available equipment.
    if len(candidates) < adj["exercise_count"]:
        fallback = [ex for ex in EXERCISE_LIBRARY if ex["equipment"] in available_equipment]
        candidates = fallback if len(fallback) > len(candidates) else candidates

    # Pick a balanced spread across preferred categories first, then fill
    # remaining slots with whatever is left.
    selected = []
    seen_names = set()
    for category in scheme["preferred_categories"]:
        for ex in candidates:
            if len(selected) >= adj["exercise_count"]:
                break
            if ex["category"] == category and ex["name"] not in seen_names:
                selected.append(ex)
                seen_names.add(ex["name"])
        if len(selected) >= adj["exercise_count"]:
            break

    if len(selected) < adj["exercise_count"]:
        for ex in candidates:
            if len(selected) >= adj["exercise_count"]:
                break
            if ex["name"] not in seen_names:
                selected.append(ex)
                seen_names.add(ex["name"])

    sets = max(2, scheme["sets"] + adj["set_delta"])
    reps_low, reps_high = scheme["reps"]
    sec_low, sec_high = scheme["seconds"]

    sample_exercises = []
    for i, ex in enumerate(selected):
        entry = {
            "name": ex["name"],
            "sets": sets,
            "rest_seconds": scheme["rest_seconds"],
            "order": i,
        }
        if ex.get("time_based"):
            entry["duration_seconds"] = sec_high
            entry["reps"] = None
        else:
            entry["reps"] = reps_high
            entry["duration_seconds"] = None
        sample_exercises.append(entry)

    est_minutes = round(
        len(sample_exercises) * sets * (1.2 if goal != "strength" else 1.8)
        + (len(sample_exercises) * sets * scheme["rest_seconds"]) / 60
    )

    return {
        "goal": goal,
        "experience_level": experience,
        "bmi": profile.bmi(),
        "bmi_note": _bmi_note(profile.bmi()),
        "weekly_plan": {
            "sessions_per_week": scheme["sessions_per_week"],
            "session_focus": scheme["session_focus"],
            "suggested_workout_type": scheme["workout_type"],
        },
        "sample_session": {
            "workout_type": scheme["workout_type"],
            "estimated_duration_minutes": est_minutes,
            "exercises": sample_exercises,
        },
        "disclaimer": (
            "These suggestions are general guidance generated from the information "
            "you provided, not medical advice. Consult a healthcare professional "
            "before starting a new exercise program, especially if you have an "
            "existing health condition."
        ),
    }
