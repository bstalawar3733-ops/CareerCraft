"""Student profile data, resume snapshots and PDF upload analysis."""
import re

import fitz  # PyMuPDF

from extensions import db
from models import (Achievement, Certification, Education, Internship, Language, Project, Resume,
                    ResumeTemplate, Skill, UserProfile, WorkExperience)
from services.language_check import check_language
from services.skill_analysis import (compare_skills, extract_skills_from_text, normalize_skill,
                                     parse_skill_list)
from utils import EMAIL_RE, PHONE_RE, clean, normalize_url

MAX_ENTRIES = 10
SECTION_KEYS = ("education", "projects", "internships", "experience", "certifications")
CONTENT_KEYS = ("full_name", "email", "phone", "location", "linkedin", "github", "summary",
                "technical_skills", "soft_skills", "languages", "achievements") + SECTION_KEYS


def bullets(text):
    """Split text into clean lines (removes leading '-', '*', bullet characters)."""
    lines = []
    for line in (text or "").splitlines():
        line = re.sub(r"^\s*[-\u2022*\u2013]+\s*", "", line).strip()
        if line:
            lines.append(line)
    return lines


def add_text_fields(d):
    """Add the plain-text versions of list fields that the HTML forms need."""
    d["technical_skills_text"] = ", ".join(d["technical_skills"])
    d["soft_skills_text"] = ", ".join(d["soft_skills"])
    d["languages_text"] = ", ".join(d["languages"])
    d["achievements_text"] = "\n".join(d["achievements"])
    return d


# ------------------------------------------------------------------ profile <-> dict
def profile_to_dict(user):
    """Everything the student saved in their profile, in one dictionary."""
    p = user.profile
    d = {
        "full_name": user.full_name, "email": user.email,
        "phone": (p.phone if p else "") or "", "location": (p.location if p else "") or "",
        "linkedin": (p.linkedin_url if p else "") or "", "github": (p.github_url if p else "") or "",
        "summary": (p.summary if p else "") or "",
        "technical_skills": [s.name for s in user.skills if s.category == "technical"],
        "soft_skills": [s.name for s in user.skills if s.category == "soft"],
        "languages": [l.name for l in user.languages],
        "achievements": [a.text for a in user.achievements],
        "education": [{"institution": e.institution, "degree": e.degree,
                       "field_of_study": e.field_of_study or "", "start_year": e.start_year or "",
                       "end_year": e.end_year or "", "grade": e.grade or ""} for e in user.education],
        "projects": [{"title": x.title, "tech_stack": x.tech_stack or "",
                      "description": x.description or "", "link": x.link or ""} for x in user.projects],
        "internships": [{"company": i.company, "role": i.role, "duration": i.duration or "",
                         "description": i.description or ""} for i in user.internships],
        "experience": [{"company": w.company, "role": w.role, "duration": w.duration or "",
                        "description": w.description or ""} for w in user.experiences],
        "certifications": [{"name": c.name, "issuer": c.issuer or "", "year": c.year or ""}
                           for c in user.certifications],
    }
    return add_text_fields(d)


def profile_completeness(user):
    """Returns (percent, list of things still missing)."""
    p = user.profile
    checks = [
        ("contact details", bool(p and p.phone and p.location)),
        ("professional summary", bool(p and p.summary)),
        ("education", bool(user.education)),
        ("technical skills", any(s.category == "technical" for s in user.skills)),
        ("soft skills", any(s.category == "soft" for s in user.skills)),
        ("projects", bool(user.projects)),
        ("internships or work experience", bool(user.internships or user.experiences)),
        ("certifications", bool(user.certifications)),
        ("achievements", bool(user.achievements)),
        ("languages", bool(user.languages)),
    ]
    done = sum(1 for _, ok in checks if ok)
    return round(done / len(checks) * 100), [name for name, ok in checks if not ok]


def summary_context(d):
    """Facts used to draft a summary (only what the student entered)."""
    edu = d["education"][0] if d["education"] else {}
    degree = edu.get("degree", "")
    if degree and edu.get("field_of_study"):
        degree += " in " + edu["field_of_study"]
    return {"degree": degree, "institution": edu.get("institution", ""),
            "skills": d["technical_skills"][:8], "projects": [p["title"] for p in d["projects"][:3]]}


# ------------------------------------------------------------------ form parsing
def _rows(form, prefix, fields, required, label, errors, long_fields=()):
    columns = {f: form.getlist(f"{prefix}_{f}") for f in fields}
    count = max((len(v) for v in columns.values()), default=0)
    rows = []
    for i in range(count):
        row = {}
        for f in fields:
            limit = 1500 if f in long_fields else 150
            row[f] = clean(columns[f][i], limit) if i < len(columns[f]) else ""
        if not any(row.values()):
            continue  # completely empty row, ignore
        missing = [f.replace("_", " ") for f in required if not row[f]]
        if missing:
            errors.append(f"{label} #{len(rows) + 1}: please fill in {', '.join(missing)}.")
        rows.append(row)
    if len(rows) > MAX_ENTRIES:
        errors.append(f"{label}: at most {MAX_ENTRIES} entries are allowed.")
    return rows


def parse_profile_form(form, require_education=False):
    """Validate the profile/resume form. Returns (data, errors)."""
    errors = []
    data = {
        "full_name": clean(form.get("full_name"), 100),
        "email": clean(form.get("email"), 120).lower(),
        "phone": clean(form.get("phone"), 20),
        "location": clean(form.get("location"), 120),
        "summary": clean(form.get("summary"), 1500),
        "technical_skills": parse_skill_list(clean(form.get("technical_skills"), 1500)),
        "soft_skills": parse_skill_list(clean(form.get("soft_skills"), 1000)),
        "languages": parse_skill_list(clean(form.get("languages"), 300), limit=15),
        "achievements": [line[:300] for line in bullets(clean(form.get("achievements"), 3000))][:20],
    }
    if len(data["full_name"]) < 2:
        errors.append("Full name is required.")
    if not EMAIL_RE.match(data["email"]):
        errors.append("Enter a valid email address.")
    if data["phone"] and not PHONE_RE.match(data["phone"]):
        errors.append("Phone number may only contain digits, spaces, + - and brackets.")
    for field, domain, label in (("linkedin", "linkedin.com", "LinkedIn"),
                                 ("github", "github.com", "GitHub")):
        url = normalize_url(form.get(field), domain)
        if url is None:
            errors.append(f"Enter a valid {label} URL (for example https://{domain}/yourname).")
            url = ""
        data[field] = url

    data["education"] = _rows(form, "edu", ["institution", "degree", "field_of_study",
                                            "start_year", "end_year", "grade"],
                              ["institution", "degree"], "Education", errors)
    if require_education and not data["education"]:
        errors.append("Add at least one education record.")
    data["projects"] = _rows(form, "proj", ["title", "tech_stack", "description", "link"],
                             ["title"], "Project", errors, long_fields=("description",))
    data["internships"] = _rows(form, "intern", ["company", "role", "duration", "description"],
                                ["company", "role"], "Internship", errors, long_fields=("description",))
    data["experience"] = _rows(form, "exp", ["company", "role", "duration", "description"],
                               ["company", "role"], "Work experience", errors, long_fields=("description",))
    data["certifications"] = _rows(form, "cert", ["name", "issuer", "year"],
                                   ["name"], "Certification", errors)
    for project in data["projects"]:
        if project["link"]:
            project["link"] = normalize_url(project["link"]) or ""
    return data, errors


def parse_resume_form(form):
    """Profile fields plus the resume title and template."""
    data, errors = parse_profile_form(form, require_education=True)
    data["title"] = clean(form.get("title"), 120) or (
        f"{data['full_name']} - Resume" if data["full_name"] else "My Resume")
    template = ResumeTemplate.query.filter_by(slug=clean(form.get("template"), 30)).first()
    if not template:
        errors.append("Choose a resume template.")
    data["template_id"] = template.id if template else None
    data["template"] = template.slug if template else "classic"
    return data, errors


# ------------------------------------------------------------------ saving
def replace_skills(user, technical, soft):
    for skill in list(user.skills):
        db.session.delete(skill)
    db.session.flush()
    for names, category in ((technical, "technical"), (soft, "soft")):
        for name in names:
            db.session.add(Skill(user_id=user.id, name=name[:100],
                                 normalized_name=normalize_skill(name)[:100], category=category))


def save_profile(user, data):
    """Write the profile and all its sections to the database (caller commits)."""
    profile = user.profile
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.session.add(profile)
    user.full_name, user.email = data["full_name"], data["email"]
    profile.phone, profile.location = data["phone"], data["location"]
    profile.linkedin_url, profile.github_url = data["linkedin"], data["github"]
    profile.summary = data["summary"]
    user.education = [Education(**row) for row in data["education"]]
    user.projects = [Project(**row) for row in data["projects"]]
    user.internships = [Internship(**row) for row in data["internships"]]
    user.experiences = [WorkExperience(**row) for row in data["experience"]]
    user.certifications = [Certification(**row) for row in data["certifications"]]
    user.achievements = [Achievement(text=t) for t in data["achievements"]]
    user.languages = [Language(name=n[:60]) for n in data["languages"]]
    replace_skills(user, data["technical_skills"], data["soft_skills"])


def sync_user_skills(user, technical, soft):
    """Add skills used in a saved resume to the profile (never removes any)."""
    existing = {(s.normalized_name, s.category) for s in user.skills}
    for names, category in ((technical, "technical"), (soft, "soft")):
        for name in names:
            key = normalize_skill(name)
            if key and (key, category) not in existing:
                db.session.add(Skill(user_id=user.id, name=name[:100],
                                     normalized_name=key[:100], category=category))
                existing.add((key, category))


def save_resume(user, resume, data):
    """Create or update a resume (a snapshot of the content) (caller commits)."""
    if resume is None:
        resume = Resume(user_id=user.id)
        db.session.add(resume)
    resume.title = data["title"]
    resume.template_id = data["template_id"]
    resume.content = {k: data[k] for k in CONTENT_KEYS}
    sync_user_skills(user, data["technical_skills"], data["soft_skills"])
    return resume


def resume_to_dict(resume):
    """A saved resume as one dictionary (used by the form, the preview and the PDF)."""
    content = resume.content or {}
    d = {k: content.get(k, [] if k in SECTION_KEYS + ("technical_skills", "soft_skills", "languages",
                                                      "achievements") else "") for k in CONTENT_KEYS}
    d.update(id=resume.id, title=resume.title, template_id=resume.template_id,
             template=resume.template.slug if resume.template else "classic")
    return add_text_fields(d)


# ------------------------------------------------------------------ PDF upload analysis
SECTION_ALIASES = {
    "summary": ["summary", "professional summary", "career objective", "objective", "profile", "about me"],
    "education": ["education", "educational qualifications", "academic qualifications",
                  "academics", "qualifications", "educational background"],
    "skills": ["skills", "technical skills", "key skills", "core competencies", "skills summary",
               "soft skills", "technical proficiency"],
    "projects": ["projects", "academic projects", "personal projects", "project work"],
    "experience": ["experience", "work experience", "professional experience",
                   "employment history", "work history"],
    "internships": ["internships", "internship", "internship experience"],
    "certifications": ["certifications", "certification", "certificates", "courses",
                       "licenses and certifications"],
    "achievements": ["achievements", "accomplishments", "awards", "awards and achievements", "honors"],
    "languages": ["languages", "language proficiency"],
}
HEADING_LOOKUP = {alias: sec for sec, aliases in SECTION_ALIASES.items() for alias in aliases}
ACTION_VERBS = {"developed", "built", "designed", "implemented", "created", "managed", "led",
                "analyzed", "analysed", "improved", "optimized", "automated", "deployed", "tested",
                "collaborated", "organized", "organised", "coordinated", "presented", "integrated",
                "engineered", "documented", "configured", "trained", "reduced", "increased"}
EMAIL_FIND = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_FIND = re.compile(r"(\+?\d[\d\s\-()]{8,}\d)")


def extract_pdf_text(data, max_pages):
    """Return text from PDF bytes. Raises ValueError with a friendly message."""
    if not data.startswith(b"%PDF"):
        raise ValueError("This file is not a valid PDF.")
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception:
        raise ValueError("This PDF could not be opened. It may be damaged.")
    with doc:
        if doc.needs_pass:
            raise ValueError("This PDF is password protected. Remove the password and try again.")
        if doc.page_count > max_pages:
            raise ValueError(f"This PDF has {doc.page_count} pages. The limit is {max_pages}.")
        text = "\n".join(page.get_text() for page in doc)
    text = re.sub(r"[ \t]+", " ", text).strip()
    if len(text) < 50:
        raise ValueError("No readable text was found. The PDF may be a scanned image; "
                         "upload a text-based PDF instead.")
    return text


def split_sections(text):
    sections, current = {}, "header"
    for line in (l.strip() for l in text.splitlines()):
        if not line:
            continue
        key = re.sub(r"[^a-z& ]", "", line.lower()).replace("&", "and").strip()
        if len(line) <= 40 and key in HEADING_LOOKUP:
            current = HEADING_LOOKUP[key]
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return sections


def analyze_resume_text(text, vocabulary, role=None, role_skills=None):
    """ATS-style check: structure, contact details, keywords and wording.
    This is a self-check guide only. It cannot predict whether anyone is shortlisted."""
    sections = split_sections(text)
    found_sections = [s for s in SECTION_ALIASES if sections.get(s)]
    words = re.findall(r"[A-Za-z']+", text)
    lowered = text.lower()
    email = bool(EMAIL_FIND.search(text))
    phone = bool(PHONE_FIND.search(text))
    linkedin, github = "linkedin.com" in lowered, "github.com" in lowered
    skills_found = extract_skills_from_text(text, vocabulary)
    verbs = sum(1 for w in words if w.lower() in ACTION_VERBS)
    numbers = len(re.findall(r"\d+\s*%|\b\d{2,}\+?\s*(?:users|students|records|projects|members|"
                             r"participants|hours|%)", lowered))

    def has(*names):
        return any(n in found_sections for n in names)

    breakdown = {
        "Contact details": (6 if email else 0) + (5 if phone else 0) + (4 if linkedin or github else 0),
        "Education section": 12 if has("education") else 0,
        "Skills section": 12 if has("skills") else 0,
        "Projects": 8 if has("projects") else 0,
        "Experience or internships": 8 if has("experience", "internships") else 0,
        "Summary or objective": 5 if has("summary") else 0,
        "Relevant keywords": round(min(len(skills_found), 12) / 12 * 20),
        "Length": 8 if 150 <= len(words) <= 900 else (4 if len(words) >= 80 else 0),
        "Action verbs": 6 if verbs >= 5 else (3 if verbs >= 2 else 0),
        "Measurable results": 6 if numbers >= 2 else (3 if numbers == 1 else 0),
    }
    score = min(sum(breakdown.values()), 100)

    suggestions = []
    if not email:
        suggestions.append("Add a professional email address at the top of the resume.")
    if not phone:
        suggestions.append("Add a phone number so recruiters can reach you.")
    if not (linkedin or github):
        suggestions.append("Add your LinkedIn or GitHub link.")
    for sec, message in (("education", "Add an Education section with your degree, college and years."),
                         ("skills", "Add a Skills section listing your technical skills."),
                         ("projects", "Add a Projects section describing what you built and the tools you used."),
                         ("summary", "Add a 2-3 line professional summary at the top.")):
        if sec not in found_sections:
            suggestions.append(message)
    if not has("experience", "internships"):
        suggestions.append("If you have any internship or work experience, add it. "
                           "If not, describe your projects in more detail.")
    if len(skills_found) < 6:
        suggestions.append("Few recognised skill keywords were found. List the specific tools "
                           "and technologies you have used.")
    if verbs < 5:
        suggestions.append("Start bullet points with action verbs such as Developed, Built or Implemented.")
    if numbers < 2:
        suggestions.append("Where it is true, add numbers (for example users, records or percentages) "
                           "to show the size or result of your work.")
    if len(words) < 150:
        suggestions.append("The resume looks short. Add more detail about projects and responsibilities.")
    elif len(words) > 900:
        suggestions.append("The resume is long. Aim for one or two pages by trimming older or minor items.")
    if not suggestions:
        suggestions.append("The structure looks solid. Re-read it for spelling and consistency before applying.")

    role_keywords = None
    if role and role_skills:
        result = compare_skills(skills_found, role_skills)
        role_keywords = {"role": role, "found": result["matched"], "missing": result["missing"],
                         "percentage": result["percentage"]}

    language = check_language(text, vocabulary)
    if language["spelling"]:
        suggestions.append(f"Fix {len(language['spelling'])} possible spelling mistake(s) listed below.")
    if language["wording"]:
        suggestions.append("Review the wording notes below to make bullet points stronger.")

    return {
        "language": language,
        "score": score, "breakdown": breakdown, "word_count": len(words),
        "sections_found": found_sections,
        "sections_missing": [s for s in SECTION_ALIASES if s not in found_sections],
        "sections": {s: "\n".join(sections[s])[:700] for s in found_sections},
        "contact": {"email": email, "phone": phone, "linkedin": linkedin, "github": github},
        "skills_found": skills_found, "suggestions": suggestions, "role_keywords": role_keywords,
    }
