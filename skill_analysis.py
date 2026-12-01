"""Skill normalising, matching and the skill gap calculation."""
import re

from extensions import db
from models import JobRequiredSkill, Skill, SkillGapAnalysis, log_activity

# Different ways people write the same skill -> one standard name (all lowercase).
ALIASES = {
    "js": "javascript", "java script": "javascript", "ecmascript": "javascript",
    "ts": "typescript", "node": "node.js", "nodejs": "node.js", "node js": "node.js",
    "express": "express.js", "expressjs": "express.js", "express js": "express.js",
    "reactjs": "react", "react.js": "react", "react js": "react",
    "vuejs": "vue", "vue.js": "vue", "angularjs": "angular",
    "py": "python", "python3": "python", "python 3": "python",
    "rest": "rest api", "restful api": "rest api", "restful apis": "rest api",
    "rest apis": "rest api", "restful web services": "rest api", "restful": "rest api",
    "ml": "machine learning", "dl": "deep learning",
    "postgres": "postgresql", "postgre sql": "postgresql", "my sql": "mysql",
    "mongo": "mongodb", "mongo db": "mongodb",
    "html5": "html", "css3": "css", "bootstrap 5": "bootstrap", "bootstrap5": "bootstrap",
    "sklearn": "scikit-learn", "scikit learn": "scikit-learn", "sci-kit learn": "scikit-learn",
    "tf": "tensorflow", "golang": "go", "c sharp": "c#", "cpp": "c++",
    "ms excel": "excel", "microsoft excel": "excel", "powerbi": "power bi",
    "oops": "oop", "oops concepts": "oop", "object oriented programming": "oop",
    "object-oriented programming": "oop", "dsa": "data structures and algorithms",
    "data structures and algorithm": "data structures and algorithms",
    "ms sql server": "sql server", "tailwind": "tailwind css",
    "unit testing": "testing", "software testing": "testing",
    "ci cd": "ci/cd", "cicd": "ci/cd", "gcp": "google cloud",
    "responsive web design": "responsive design", "data viz": "data visualization",
    "problem-solving": "problem solving", "team work": "teamwork", "team player": "teamwork",
}


def normalize_skill(name):
    """'  Rest APIs. ' -> 'rest api'.  Used for every skill comparison."""
    s = (name or "").strip().lower()
    s = re.sub(r"\s*\(.*?\)", "", s)           # drop "(version control)"
    s = s.replace("&", " and ")
    s = re.sub(r"\s+", " ", s).strip(" .,;:-•*\t")
    return ALIASES.get(s, s)


def parse_skill_list(text, limit=60):
    """'Python, SQL; Git' -> ['Python', 'SQL', 'Git'] (no duplicates)."""
    seen, result = set(), []
    for part in re.split(r"[,;\n|•]+", text or ""):
        part = part.strip(" .-*\t")
        key = normalize_skill(part)
        if not part or not key or len(part) > 60 or key in seen:
            continue
        seen.add(key)
        result.append(part)
        if len(result) >= limit:
            break
    return result


def _variants(vocabulary):
    """Map each known skill key -> (display name, [spellings to look for])."""
    table = {}
    for display in vocabulary:
        key = normalize_skill(display)
        if len(key) < 2:
            continue
        entry = table.setdefault(key, (display, {key}))
        for alias, target in ALIASES.items():
            if target == key and len(alias) > 2:
                entry[1].add(alias)
    return table


def extract_skills_from_text(text, vocabulary):
    """Find known skills inside free text (a job description or resume)."""
    lowered = (text or "").lower()
    found = []
    for key, (display, spellings) in _variants(vocabulary).items():
        for spelling in spellings:
            pattern = r"(?<![a-z0-9+#.])" + re.escape(spelling) + r"(?![a-z0-9+#])"
            if re.search(pattern, lowered):
                found.append(display)
                break
    return found


def compare_skills(user_skill_names, required_skill_names):
    """Core calculation. Only exact (normalised) matches count."""
    user_keys = {normalize_skill(s) for s in user_skill_names if s and s.strip()}
    matched, missing, seen = [], [], set()
    for name in required_skill_names:
        key = normalize_skill(name)
        if not key or key in seen:
            continue
        seen.add(key)
        (matched if key in user_keys else missing).append(name.strip())
    total = len(matched) + len(missing)
    percentage = round(len(matched) / total * 100, 1) if total else 0.0
    required_keys = seen
    extra = [s for s in user_skill_names
             if normalize_skill(s) not in required_keys and s.strip()]
    return {"matched": matched, "missing": missing, "total": total,
            "percentage": percentage, "extra": extra}


def run_analysis(user, role):
    """Compare the student's saved skills with a job role and store the result.
    Returns the new SkillGapAnalysis, or None if the student has no skills yet."""
    user_skills = [s.name for s in Skill.query.filter_by(user_id=user.id).all()]
    if not user_skills:
        return None
    required = [r.skill_name for r in
                JobRequiredSkill.query.filter_by(job_role_id=role.id).order_by(JobRequiredSkill.id)]
    result = compare_skills(user_skills, required)
    analysis = SkillGapAnalysis(
        user_id=user.id, job_role_id=role.id, role_name=role.name,
        match_percentage=result["percentage"], total_required=result["total"],
        matched_skills=result["matched"], missing_skills=result["missing"])
    db.session.add(analysis)
    log_activity(user.id, "Skill analysis",
                 f"{role.name}: {result['percentage']}% match")
    return analysis
