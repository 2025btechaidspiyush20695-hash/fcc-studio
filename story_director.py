"""FCC Studio — AI Story Director & Strict Duration Scene Planner."""

from __future__ import annotations

import json
import re
from typing import Any

from providers import chat_completion


def _extract_json(raw: str) -> dict[str, Any] | None:
    raw = (raw or "").strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass
    s, e = raw.find("{"), raw.rfind("}")
    if s != -1 and e != -1 and e > s:
        try:
            return json.loads(raw[s : e + 1])
        except Exception:
            pass
    return None


def _estimate_speech_duration(text: str) -> float:
    words = len((text or "").split())
    return max(2.8, words * 0.44 + 0.8)


def _fallback_cinematic_plan(prompt: str, target_duration: int, language: str, style: str) -> dict[str, Any]:
    """Rich fallback production plan (real Hindi/English storytelling, never 1-line stubs)."""
    is_hi = language.lower().startswith("hi")
    low = (prompt or "").lower()
    is_village_mystery = any(k in low for k in ("village", "gaon", "abandoned", "house", "stranger", "sunset", "ghost", "myster", "haveli"))

    if is_village_mystery and is_hi:
        base_scenes = [
            {
                "id": 1, "location": "village_sunset", "time_of_day": "sunset", "camera": "wide_establish",
                "characters": ["c1"], "action": "walk_in", "speaker": "narrator", "emotion": "storytelling",
                "dialogue": "Dhalti shaam mein suraj ki sunehri kirnein ek purane aur rahasyamayi gaon par pad rahi thi. Rahul pehli baar us sooni sadak par kadam rakh raha tha.",
                "ambience": "village sunset wind birds", "sfx": ["wind", "birds", "footsteps"], "transition": "fade",
                "lighting": "golden_sunset", "duration": 10.5,
            },
            {
                "id": 2, "location": "village_sunset", "time_of_day": "sunset", "camera": "dolly_in",
                "characters": ["c1"], "action": "look_around", "speaker": "c1", "emotion": "calm",
                "dialogue": "Yeh gaon itna shaant kyun hai? Lagta hai yahan ke log suraj dhalte hi apne gharon mein band ho jaate hain.",
                "ambience": "wind birds", "sfx": ["wind", "footsteps"], "transition": "cut",
                "lighting": "golden_sunset", "duration": 8.5,
            },
            {
                "id": 3, "location": "village_market", "time_of_day": "dusk", "camera": "medium",
                "characters": ["c1", "c2"], "action": "meet_talk", "speaker": "c2", "emotion": "serious",
                "dialogue": "Ruk ja beta! Yahan kya dhoondh raha hai? Is waqt anjaan logon ka yahan aana theek nahi hai.",
                "ambience": "wind dusk", "sfx": ["wind"], "transition": "crossfade",
                "lighting": "dusk_amber", "duration": 9.0,
            },
            {
                "id": 4, "location": "village_market", "time_of_day": "dusk", "camera": "closeup",
                "characters": ["c1", "c2"], "action": "talk_gesture", "speaker": "c1", "emotion": "surprised",
                "dialogue": "Kaka, main bas aas-paas ghoomne aaya tha. Kya koi khatra hai is gaon mein?",
                "ambience": "wind", "sfx": ["wind"], "transition": "cut",
                "lighting": "dusk_amber", "duration": 7.5,
            },
            {
                "id": 5, "location": "village_market", "time_of_day": "dusk", "camera": "over_shoulder",
                "characters": ["c1", "c2"], "action": "warn_point", "speaker": "c2", "emotion": "fearful",
                "dialogue": "Woh pahadi ke upar purani haveli dekh rahe ho? Andhere ke baad uske paas bilkul mat jaana. Jo gaya, woh kabhi wapas nahi lauta.",
                "ambience": "wind eerie", "sfx": ["wind", "eerie"], "transition": "fade",
                "lighting": "dusk_amber", "duration": 11.0,
            },
            {
                "id": 6, "location": "abandoned_house", "time_of_day": "night", "camera": "wide_establish",
                "characters": ["c1"], "action": "walk_in", "speaker": "narrator", "emotion": "dramatic",
                "dialogue": "Par Rahul ki jigyasa uske darr par bhaari pad gayi. Jaise hi raat gahri hui, woh us veeran haveli ki taraf chal pada.",
                "ambience": "night wind crickets", "sfx": ["wind", "footsteps"], "transition": "crossfade",
                "lighting": "moonlight_blue", "duration": 10.5,
            },
            {
                "id": 7, "location": "abandoned_house", "time_of_day": "night", "camera": "pan_right",
                "characters": ["c1"], "action": "walk_cautious", "speaker": "c1", "emotion": "whisper",
                "dialogue": "Kitna sannata hai yahan... Darwaza apne aap hawa mein hil raha hai. Andar koi hai kya?",
                "ambience": "night wind eerie", "sfx": ["wind", "door_creak", "footsteps"], "transition": "cut",
                "lighting": "moonlight_blue", "duration": 9.5,
            },
            {
                "id": 8, "location": "abandoned_house", "time_of_day": "night", "camera": "extreme_closeup",
                "characters": ["c1"], "action": "shock_recoil", "speaker": "narrator", "emotion": "dramatic",
                "dialogue": "Tabhi haveli ke andar se ek bhaari aur ajeeb si aawaaz aayi... Jaise koi darwaze ko zor se peet raha ho!",
                "ambience": "horror wind", "sfx": ["door_creak", "boom", "heartbeat"], "transition": "flash",
                "lighting": "lightning_flash", "duration": 9.5,
            },
            {
                "id": 9, "location": "abandoned_house", "time_of_day": "night", "camera": "shake",
                "characters": ["c1"], "action": "fear_tremble", "speaker": "c1", "emotion": "fearful",
                "dialogue": "Kaun hai wahan? Kaka ne sach kaha tha... yeh jagah mehfooz nahi hai! Mujhe yahan se bhaagna hoga!",
                "ambience": "horror night", "sfx": ["heartbeat", "wind", "boom"], "transition": "cut",
                "lighting": "lightning_flash", "duration": 8.5,
            },
            {
                "id": 10, "location": "abandoned_house", "time_of_day": "night", "camera": "dolly_out",
                "characters": ["c1"], "action": "fear_freeze", "speaker": "narrator", "emotion": "dramatic",
                "dialogue": "Usne mudkar bhaagne ki koshish ki... par haveli ki upar wali khidki mein ek parchhai hil rahi thi. Aage kya hoga? Jaari rahega...",
                "ambience": "horror wind", "sfx": ["thunder", "boom", "eerie"], "transition": "fade",
                "lighting": "moonlight_blue", "duration": 10.5,
            },
        ]
        chars = [
            {"id": "c1", "name": "Rahul", "role": "young traveler", "age": "young", "gender": "male", "hair": "#1b2030", "outfit": "#2563eb", "pants": "#1e293b", "skin": "#e8be9e", "eyes": "#38bdf8"},
            {"id": "c2", "name": "Elderly Stranger", "role": "elderly villager", "age": "elder", "gender": "male", "hair": "#d4d8e2", "outfit": "#6b4f3a", "pants": "#3b2f2f", "skin": "#d6ab8b", "eyes": "#a8a29e"},
        ]
        title = "Rahasyamayi Gaon Ki Haveli"
    else:
        short = " ".join((prompt or "Cinematic Story").split()[:5]).title()
        chars = [
            {"id": "c1", "name": "Aarav", "role": "protagonist", "age": "young", "gender": "male", "hair": "#1b2030", "outfit": "#2563eb", "pants": "#1e293b", "skin": "#e8be9e", "eyes": "#38bdf8"},
            {"id": "c2", "name": "Maya", "role": "companion", "age": "young", "gender": "female", "hair": "#3f1d38", "outfit": "#9333ea", "pants": "#1f2937", "skin": "#f0c8ac", "eyes": "#f472b6"},
        ]
        title = short
        base_scenes = [
            {"id": 1, "location": "village_sunset", "time_of_day": "sunset", "camera": "wide_establish", "characters": ["c1"], "action": "walk_in", "speaker": "narrator", "emotion": "storytelling", "dialogue": f"Yeh kahani shuru hoti hai: {prompt[:120]}" if is_hi else f"Our story begins: {prompt[:120]}", "ambience": "wind birds", "sfx": ["wind", "birds", "footsteps"], "transition": "fade", "lighting": "golden_sunset", "duration": 9.0},
            {"id": 2, "location": "village_market", "time_of_day": "dusk", "camera": "medium", "characters": ["c1", "c2"], "action": "meet_talk", "speaker": "c1", "emotion": "excited", "dialogue": "Kya tumne kabhi socha tha ki ek chhota sa faisla poori zindagi badal sakta hai?" if is_hi else "Have you ever thought one small decision can change everything?", "ambience": "wind", "sfx": ["wind"], "transition": "crossfade", "lighting": "dusk_amber", "duration": 8.0},
            {"id": 3, "location": "village_market", "time_of_day": "dusk", "camera": "closeup", "characters": ["c1", "c2"], "action": "talk_gesture", "speaker": "c2", "emotion": "serious", "dialogue": "Bilkul, asli kahani tabhi shuru hoti hai jab hum darr se aage badhte hain." if is_hi else "True, the real story begins the moment we step past fear.", "ambience": "wind", "sfx": ["wind"], "transition": "cut", "lighting": "dusk_amber", "duration": 8.0},
            {"id": 4, "location": "abandoned_house", "time_of_day": "night", "camera": "dolly_in", "characters": ["c1", "c2"], "action": "walk_cautious", "speaker": "narrator", "emotion": "dramatic", "dialogue": "Aur agle hi pal, samne jo manzar tha usne dono ki saansein rok di." if is_hi else "And in the very next moment, what stood ahead left them breathless.", "ambience": "night wind", "sfx": ["eerie", "boom"], "transition": "fade", "lighting": "moonlight_blue", "duration": 8.5},
        ]

    # Ensure total duration >= target_duration by adding rich continuation beats if needed
    total = sum(s["duration"] for s in base_scenes)
    while total < target_duration:
        next_id = len(base_scenes) + 1
        loc = ["village_sunset", "village_market", "abandoned_house"][next_id % 3]
        cam = ["dolly_in", "pan_right", "closeup", "wide_establish"][next_id % 4]
        extra_text = (
            "Hawa tez hoti ja rahi thi aur har kadam ke saath rahasya aur gehra hota ja raha tha."
            if is_hi
            else "The wind grew stronger, and with every step the mystery deepened."
        )
        base_scenes.append({
            "id": next_id, "location": loc, "time_of_day": "night" if loc == "abandoned_house" else "dusk",
            "camera": cam, "characters": ["c1"], "action": "walk_cautious", "speaker": "narrator",
            "emotion": "dramatic", "dialogue": extra_text, "ambience": "wind eerie",
            "sfx": ["wind", "footsteps"], "transition": "crossfade",
            "lighting": "moonlight_blue" if loc == "abandoned_house" else "dusk_amber", "duration": 8.0,
        })
        total += 8.0

    return {
        "title": title,
        "summary": prompt[:200],
        "style": style if style != "auto" else "anime",
        "language": language,
        "target_duration": target_duration,
        "music_mood": "mystery" if is_village_mystery else "dramatic",
        "characters": chars,
        "scenes": base_scenes,
    }


def create_production_plan(
    cfg: dict[str, Any],
    prompt: str,
    target_duration: int = 60,
    language: str = "hi",
    style: str = "anime",
    model: str = "",
    active_skills_txt: str = "",
) -> dict[str, Any]:
    """Use LLM Story Director to produce a complete cinematic JSON plan with strict duration budget."""
    target_duration = max(15, min(300, int(target_duration or 60)))
    desired_scenes = max(4, min(14, round(target_duration / 9.0)))
    lang_label = "natural Hindi / Hinglish (Roman script for crystal-clear TTS pronunciation)" if language.startswith("hi") else "natural expressive English"

    system = (
        f"You are a Principal AI Film Director. Create a complete cinematic production plan JSON for a STRICT {target_duration}-second animated film.\n"
        f"Generate EXACTLY {desired_scenes} visually distinct scenes whose total spoken dialogue naturally fills ~{target_duration} seconds (about 16-24 words per scene!).\n"
        f"Language for dialogue: {lang_label}.\n"
        "Available locations: village_sunset | village_market | abandoned_house | forest_night | city_street\n"
        "Available cameras: wide_establish | dolly_in | dolly_out | medium | closeup | extreme_closeup | over_shoulder | pan_right | shake\n"
        "Available actions: walk_in | walk_cautious | look_around | meet_talk | talk_gesture | warn_point | shock_recoil | fear_tremble | fear_freeze\n"
        "Available emotions: storytelling | calm | happy | excited | serious | surprised | fearful | whisper | dramatic | sad | angry\n"
        "Available transitions: fade | crossfade | cut | flash\n"
        "Available music_mood: mystery | horror | dramatic | warm | sad | cyber\n"
        "Use 'narrator' or character id ('c1', 'c2') as speaker. Never use identical camera shots twice in a row.\n"
        + (f"\nActive user skills to honor:\n{active_skills_txt[:3500]}\n" if active_skills_txt else "")
        + "\nReturn ONLY valid JSON (no markdown, no prose) matching:\n"
        '{"title":"...","summary":"...","music_mood":"mystery","characters":[{"id":"c1","name":"Rahul","role":"young traveler","age":"young","gender":"male","hair":"#1b2030","outfit":"#2563eb","pants":"#1e293b","skin":"#e8be9e","eyes":"#38bdf8"},{"id":"c2","name":"Elder","role":"elderly villager","age":"elder","gender":"male","hair":"#d4d8e2","outfit":"#6b4f3a","pants":"#3b2f2f","skin":"#d6ab8b","eyes":"#a8a29e"}],'
        '"scenes":[{"id":1,"location":"village_sunset","time_of_day":"sunset","camera":"wide_establish","characters":["c1"],"action":"walk_in","speaker":"narrator","emotion":"storytelling","dialogue":"...","ambience":"village sunset wind birds","sfx":["wind","birds","footsteps"],"transition":"fade","lighting":"golden_sunset"}]}'
    )
    res = chat_completion(
        cfg=cfg,
        requested_model=model,
        messages=[{"role": "user", "content": f"Story Prompt: {prompt}\nTarget Duration: {target_duration} seconds\nStyle: {style}"}],
        system=system,
        max_tokens=2800,
        timeout=75,
    )
    parsed = _extract_json(res.get("text", "")) if res.get("ok") else None
    if parsed and isinstance(parsed.get("scenes"), list) and len(parsed["scenes"]) >= 3:
        parsed["target_duration"] = target_duration
        parsed["language"] = language
        parsed["style"] = style
        if not parsed.get("characters"):
            parsed["characters"] = _fallback_cinematic_plan(prompt, target_duration, language, style)["characters"]
        # Assign preliminary durations
        for i, sc in enumerate(parsed["scenes"]):
            sc["id"] = i + 1
            sc["duration"] = _estimate_speech_duration(str(sc.get("dialogue") or ""))
        return parsed

    return _fallback_cinematic_plan(prompt, target_duration, language, style)
