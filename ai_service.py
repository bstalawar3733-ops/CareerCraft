"""AI features with a rule-based fallback.

If ANTHROPIC_API_KEY is set in .env the text is improved by the AI model.
If it is missing, or the request fails, simple rule-based processing is used,
so the website always works. The key is only used here on the server.
"""
import json
import re

import requests
from flask import current_app

from services.recommendation_data import advice_for
from services.skill_analysis import normalize_skill

API_URL = "https://api.anthropic.com/v1/messages"

IMPROVE_SYSTEM = (
    "You improve the wording of resume content for a student. "
    "Use ONLY the facts the student supplied. Never invent employers, degrees, tools, "
    "technologies, numbers, dates, results or achievements. Do not add skills that are not mentioned. "
    "Write in plain professional English without first-person pronouns. "
    "Return only the improved text, with no explanations and no quotation marks."
)


def ai_enabled():
    return bool(current_app.config.get("ANTHROPIC_API_KEY"))


def _call_ai(system, prompt, max_tokens=1000):
    """Return the AI's text, or None if the AI is unavailable or fails."""
    key = current_app.config.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        response = requests.post(
            API_URL,
            headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": current_app.config["AI_MODEL"], "max_tokens": max_tokens,
                  "system": system, "messages": [{"role": "user", "content": prompt}]},
            timeout=45)
        response.raise_for_status()
        blocks = response.json().get("content", [])
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        return text or None
    except Exception as exc:  # network error, bad key, rate limit...
        current_app.logger.warning("AI request failed, using fallback: %s", exc)
        return None


# ---------------------------------------------------------------- resume wording
WEAK_STARTS = [
    (r"^worked on\b", "Developed"), (r"^worked with\b", "Used"),
    (r"^helped (to )?", "Supported "), (r"^made\b", "Built"),
    (r"^did\b", "Completed"), (r"^was responsible for\b", "Managed"),
    (r"^responsible for\b", "Managed"), (r"^was involved in\b", "Contributed to"),
    (r"^created\b", "Created"), (r"^learned\b", "Learned"),
]


def _tidy_sentence(line):
    line = re.sub(r"^\s*[-•*–]+\s*", "", line).strip()
    line = re.sub(r"^(I am|I was|I have|I)\s+", "", line, flags=re.I)
    line = re.sub(r"\bmy\b", "the", line, flags=re.I)
    line = re.sub(r"\s+", " ", line)
    for pattern, replacement in WEAK_STARTS:
        line = re.sub(pattern, replacement, line, flags=re.I)
    if not line:
        return ""
    line = line[0].upper() + line[1:]
    if line[-1] not in ".!?":
        line += "."
    return line


def rule_based_improve(section, text):
    """Fix capitalisation, weak openings and punctuation. Adds no new facts."""
    if section == "summary":
        sentences = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
        return " ".join(s for s in (_tidy_sentence(x) for x in sentences) if s)
    lines = [_tidy_sentence(x) for x in re.split(r"\n+", text.strip())]
    if len(lines) == 1:  # one long paragraph -> split into sentences
        lines = [_tidy_sentence(x) for x in re.split(r"(?<=[.!?])\s+", text.strip())]
    return "\n".join("- " + x for x in lines if x)


def rule_based_summary(context):
    """Build a short summary only from facts the student entered."""
    degree, institution = context.get("degree", ""), context.get("institution", "")
    skills = context.get("skills", [])[:5]
    parts = []
    if degree and institution:
        parts.append(f"{degree} student at {institution}.")
    elif degree:
        parts.append(f"{degree} student.")
    if skills:
        parts.append("Skilled in " + ", ".join(skills) + ".")
    if context.get("projects"):
        parts.append("Has worked on projects including " + ", ".join(context["projects"][:2]) + ".")
    return " ".join(parts)


def improve_text(section, text, context=None):
    """section = 'summary' or 'bullets'. Returns (improved_text, source)."""
    text = (text or "").strip()
    context = context or {}
    if section == "summary":
        if not text:
            if ai_enabled() and context:
                prompt = ("Write a 2-3 sentence resume summary (max 60 words) using ONLY these facts:\n"
                          + json.dumps(context))
                result = _call_ai(IMPROVE_SYSTEM, prompt, 300)
                if result:
                    return result, "ai"
            return rule_based_summary(context), "rule-based"
        instruction = "Rewrite this resume summary as one polished paragraph of at most 60 words."
    else:
        instruction = ("Rewrite this as 2-4 concise resume bullet points. Start each line with '- ' "
                       "and a strong action verb. Keep every fact the same.")
    if ai_enabled():
        result = _call_ai(IMPROVE_SYSTEM, f"{instruction}\n\nText:\n{text}", 500)
        if result:
            return result, "ai"
    return rule_based_improve(section, text), "rule-based"


# ---------------------------------------------------------------- recommendations
def _parse_json_list(text):
    match = re.search(r"\[.*\]", text or "", re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
        return data if isinstance(data, list) else None
    except ValueError:
        return None


def build_recommendations(role_name, missing_skills, existing_skills):
    """One recommendation per missing skill. AI first, rule-based as the safety net."""
    fallback = {s: advice_for(s, normalize_skill(s)) for s in missing_skills}
    if not missing_skills or not ai_enabled():
        return list(fallback.values())

    prompt = (
        f"A student wants to become a {role_name}. Skills they already have: "
        f"{', '.join(existing_skills[:30]) or 'none listed'}.\n"
        f"Missing skills: {json.dumps(missing_skills)}.\n"
        "For EACH missing skill return an object with keys: skill_name (exactly as given), "
        "why_important (1-2 sentences), what_to_learn (one sentence listing topics), "
        "project_idea (a beginner-level project, one sentence), "
        "resources (a list of 2-3 short names of well-known free resources or official "
        "documentation, names only, NO URLs). Do not claim the student finished any course. "
        "Return ONLY a JSON array."
    )
    data = _parse_json_list(_call_ai(
        "You are a careful career mentor. Output valid JSON only.", prompt, 2500))
    if not data:
        return list(fallback.values())

    results = {}
    for item in data:
        if not isinstance(item, dict):
            continue
        name = str(item.get("skill_name", "")).strip()
        match = next((s for s in missing_skills if normalize_skill(s) == normalize_skill(name)), None)
        keys = ("why_important", "what_to_learn", "project_idea")
        if not match or not all(str(item.get(k, "")).strip() for k in keys):
            continue
        resources = [{"title": str(r)[:150]} for r in (item.get("resources") or [])[:4]
                     if isinstance(r, str) and r.strip()]
        if not resources:
            resources = fallback[match]["resources"]
        results[match] = {"skill_name": match, "source": "ai", "resources": resources,
                          **{k: str(item[k]).strip() for k in keys}}
    return [results.get(s, fallback[s]) for s in missing_skills]


# ---------------------------------------------------------------- resume review (needs an AI key)
def review_resume(text):
    """Written feedback on an uploaded resume. Returns a list of strings, or None without an AI key."""
    if not ai_enabled():
        return None
    prompt = (
        "Review this student's resume text. Give 5-8 specific, actionable suggestions about wording, "
        "clarity, structure and missing information. Do NOT invent facts or tell them to claim "
        "experience they do not have. Return ONLY a JSON array of strings.\n\nResume text:\n"
        + text[:9000])
    data = _parse_json_list(_call_ai("You are a careful resume reviewer. Output valid JSON only.", prompt, 1200))
    if not data:
        return None
    return [str(x).strip()[:400] for x in data if isinstance(x, str) and x.strip()][:8]
