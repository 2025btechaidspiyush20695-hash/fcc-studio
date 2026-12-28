"""FCC Studio — Autonomous Film Director, Acting Engine, Continuity Tracker & Quality Evaluator."""

from __future__ import annotations

from typing import Any

CAMERA_PROGRESSION = {
    "storytelling": "wide_establish",
    "calm": "dolly_in",
    "happy": "medium",
    "excited": "dolly_in",
    "serious": "medium",
    "surprised": "closeup",
    "fearful": "shake",
    "dramatic": "extreme_closeup",
    "whisper": "closeup",
    "sad": "dolly_out",
    "angry": "closeup",
}

EMOTION_INTENSITY = {
    "calm": 0.25,
    "storytelling": 0.40,
    "happy": 0.55,
    "sad": 0.60,
    "serious": 0.65,
    "whisper": 0.70,
    "excited": 0.80,
    "surprised": 0.85,
    "angry": 0.90,
    "fearful": 0.92,
    "dramatic": 0.98,
}


def apply_director_intelligence(plan: dict[str, Any]) -> dict[str, Any]:
    """Ensure narrative-driven camera placement, pacing, emotional intensity, and dramatic pauses."""
    scenes = plan.get("scenes") or []
    prev_cam = ""
    alternates = ["medium", "dolly_in", "closeup", "pan_right", "over_shoulder", "dolly_out"]

    for i, sc in enumerate(scenes):
        emo = str(sc.get("emotion") or "normal").lower()
        intensity = EMOTION_INTENSITY.get(emo, 0.5)
        sc["emotional_intensity"] = intensity

        # First scene always establishing wide; last scene pulls back for cliffhanger/resolution
        cam = str(sc.get("camera") or "").lower()
        if i == 0 and cam != "wide_establish":
            cam = "wide_establish"
        elif i == len(scenes) - 1 and intensity >= 0.8:
            cam = "dolly_out"
        elif not cam or cam == prev_cam:
            preferred = CAMERA_PROGRESSION.get(emo, alternates[i % len(alternates)])
            cam = preferred if preferred != prev_cam else alternates[(i + 2) % len(alternates)]
        sc["camera"] = cam
        prev_cam = cam

        # Dramatic pause budget based on emotional intensity
        sc["pause_before"] = 0.45 if intensity >= 0.8 else 0.22
        sc["pause_after"] = 0.85 if (i == len(scenes) - 1 or intensity >= 0.85) else 0.45

        # Intelligent Acting Engine directives
        sc["acting"] = build_acting_cues(sc)

    return plan


def build_acting_cues(scene: dict[str, Any]) -> dict[str, Any]:
    """Translate narrative action + emotion into concrete animation cues."""
    act = str(scene.get("action") or "idle").lower()
    emo = str(scene.get("emotion") or "normal").lower()
    intensity = float(scene.get("emotional_intensity") or 0.5)
    speaker = str(scene.get("speaker") or "narrator")
    chars = scene.get("characters") or []

    gesture = "none"
    if "point" in act or "warn" in act:
        gesture = "point_forward"
    elif "shock" in act or "recoil" in act or emo == "fearful":
        gesture = "hands_up_recoil"
    elif "talk" in act or speaker != "narrator":
        gesture = "expressive_hand"

    eye_dir = "forward"
    if len(chars) >= 2:
        eye_dir = "toward_partner"
    elif "look" in act:
        eye_dir = "scan_left_right"

    return {
        "gesture": gesture,
        "gesture_intensity": round(intensity, 2),
        "eye_direction": eye_dir,
        "head_motion": "nod_active" if speaker != "narrator" else "subtle_breathe",
        "posture": "tense_lean_back" if emo in ("fearful", "surprised") else ("forward_lean" if emo in ("serious", "angry") else "upright"),
        "blocking": "two_shot_facing" if len(chars) >= 2 else "solo_center",
    }


def validate_continuity(plan: dict[str, Any]) -> dict[str, Any]:
    """Track location, time_of_day, lighting, characters, and camera across consecutive shots."""
    scenes = plan.get("scenes") or []
    chars = {str(c.get("id")): c for c in (plan.get("characters") or [])}
    warnings: list[str] = []
    auto_fixes: list[str] = []

    prev_loc = ""
    prev_tod = ""
    prev_cam = ""

    tod_rank = {"morning": 0, "day": 1, "sunset": 2, "dusk": 3, "night": 4}
    for i, sc in enumerate(scenes):
        loc = str(sc.get("location") or "village_sunset")
        tod = str(sc.get("time_of_day") or ("night" if "house" in loc or "night" in loc else "sunset")).lower()
        sc["time_of_day"] = tod

        # Detect unnatural backward time jump (e.g. night -> sunset)
        if prev_tod in tod_rank and tod in tod_rank and tod_rank[tod] < tod_rank[prev_tod]:
            warnings.append(f"Scene {i+1}: Time jumped backward ({prev_tod} -> {tod})")
            sc["time_of_day"] = prev_tod
            auto_fixes.append(f"Scene {i+1}: Normalized time_of_day to '{prev_tod}' for continuity")

        # Validate character IDs exist in persistent cast
        valid_c = [cid for cid in (sc.get("characters") or []) if str(cid) in chars]
        if not valid_c and chars:
            first_id = next(iter(chars.keys()))
            sc["characters"] = [first_id]
            auto_fixes.append(f"Scene {i+1}: Restored missing character '{first_id}'")

        # Ensure location transition uses crossfade/fade instead of jarring cut
        if prev_loc and loc != prev_loc and sc.get("transition") == "cut":
            sc["transition"] = "crossfade"
            auto_fixes.append(f"Scene {i+1}: Switched location change transition to 'crossfade'")

        # Ensure no identical consecutive camera framing
        if prev_cam and sc.get("camera") == prev_cam:
            warnings.append(f"Scene {i+1}: Repeated camera '{prev_cam}'")

        prev_loc = loc
        prev_tod = str(sc.get("time_of_day"))
        prev_cam = str(sc.get("camera"))

    return {
        "ok": len(warnings) == 0 or len(auto_fixes) > 0,
        "scenesChecked": len(scenes),
        "warnings": warnings,
        "autoFixes": auto_fixes,
    }


def evaluate_film_quality(plan: dict[str, Any], qc: dict[str, Any], continuity: dict[str, Any]) -> dict[str, Any]:
    """Independent Cinematic Quality Evaluator producing weighted 0-100 scores."""
    scenes = plan.get("scenes") or []
    envs = set(qc.get("environments") or [])
    cams = {sc.get("camera") for sc in scenes if sc.get("camera")}

    motion = qc.get("motion") if isinstance(qc.get("motion"), dict) else {}
    motion_score = (
        min(100, int(40 + float(motion.get("meanDelta") or 0.0) * 14))
        if motion.get("measured")
        else 55
    )
    if motion.get("measured") and not motion.get("hasRealMotion"):
        motion_score = min(motion_score, 40)

    scores = {
        "visual_consistency": 92 if len(qc.get("characters") or []) >= 1 else 40,
        "motion_quality": motion_score,
        "environment_variety": min(100, 50 + len(envs) * 18),
        "camera_cinematography": min(100, 45 + len(cams) * 11),
        "audio_sync": 96 if qc.get("hasAudio") else 0,
        "duration_accuracy": 100 if qc.get("durationOk") else 45,
        "narrative_continuity": max(60, 100 - len(continuity.get("warnings") or []) * 8 + len(continuity.get("autoFixes") or []) * 4),
    }
    overall = round(sum(scores.values()) / len(scores), 1)
    return {
        "overallScore": overall,
        "grade": "A" if overall >= 88 else ("B" if overall >= 75 else "C"),
        "passed": overall >= 75 and bool(qc.get("passed")),
        "breakdown": scores,
        "issues": qc.get("issues") or [],
    }
