"""Offline spelling and wording check for uploaded resumes (no AI key needed)."""
import re

from spellchecker import SpellChecker

# Words common on technical resumes that an ordinary English dictionary does not know.
EXTRA_WORDS = """
api apis backend frontend fullstack github gitlab linkedin javascript typescript mysql postgresql mongodb
nosql sql html css bootstrap flask django numpy pandas tensorflow pytorch sklearn jupyter dataset datasets
analytics dashboard dashboards workflow workflows responsive login signup username config repo repos devops
cicd ui ux ml ai nlp iot arduino ieee nss cgpa sdk ide json xml yaml url urls http https webapp webapps
debug debugging deployment deployed scalable codebase hackathon hackathons internship internships python
java kotlin tableau powerbi excel linux ubuntu docker kubernetes aws azure gcp oauth jwt crud orm mvc
ajax jquery nodejs reactjs vuejs angularjs scikit matplotlib seaborn opencv keras bluetooth wifi android
ios figma agile scrum jira postman selenium pytest junit maven gradle chatbot chatbots sqlite redis
reportlab pymysql sqlalchemy werkzeug bcrypt hashing encryption authentication authorization middleware
microservices frontend backend cloud serverless realtime iot embedded firmware raspberry
"""

_spell = None


def _checker():
    global _spell
    if _spell is None:
        _spell = SpellChecker()
        _spell.word_frequency.load_words(EXTRA_WORDS.split())
    return _spell


WORDING_RULES = [
    (r"\b(I|me|my|mine|myself)\b", "First-person pronoun",
     "Resumes normally leave out 'I' and 'my'. Start with an action verb instead (for example 'Built a ...')."),
    (r"\b(responsible for|duties included|tasked with)\b", "Passive phrase",
     "Replace it with what you actually did, such as 'Managed', 'Built' or 'Tested'."),
    (r"\b(worked on|helped with|helped to|was involved in|assisted in)\b", "Vague wording",
     "Say what you contributed, for example 'Developed the login module' instead of 'worked on the login module'."),
    (r"\b(hard[- ]?working|team player|go[- ]getter|self[- ]motivated|results[- ]oriented|"
     r"quick learner|detail[- ]oriented)\b", "Overused phrase",
     "Phrases like this are on almost every resume. Show the quality through a project or result instead."),
    (r"\b(\w+)\s+\1\b", "Repeated word", "The same word appears twice in a row."),
    (r"\betc\.?\b", "'etc.'", "Name the actual items. 'etc.' adds no information for a recruiter."),
    (r"\b(very|really|quite|basically)\b", "Filler word", "Remove filler words to keep the resume concise."),
]


def check_wording(text):
    issues = []
    for pattern, label, tip in WORDING_RULES:
        flags = 0 if label == "First-person pronoun" else re.I
        matches = list(re.finditer(pattern, text, flags))
        if label == "First-person pronoun":
            # a stand-alone capital 'I' after words like "Level" or "Part" is a numeral, not a pronoun
            matches = [m for m in matches if m.group(0) != "I" or
                       not re.search(r"(part|level|phase|grade|type|class|section|chapter|semester)\s+$",
                                     text[max(0, m.start() - 12):m.start()], re.I)]
        if matches:
            example = text[max(0, matches[0].start() - 25):matches[0].end() + 25].replace("\n", " ").strip()
            issues.append({"issue": label, "count": len(matches), "example": "..." + example + "...", "tip": tip})
    for line in text.splitlines():
        words = line.split()
        if len(words) > 40:
            issues.append({"issue": "Very long sentence", "count": 1,
                           "example": " ".join(words[:14]) + " ...",
                           "tip": "Split it into shorter bullet points (under about 25 words each)."})
            break
    return issues[:12]


def check_spelling(text, vocabulary=()):
    spell = _checker()
    known_extra = set()
    for item in vocabulary:
        known_extra.update(w.lower() for w in re.findall(r"[A-Za-z]+", item))
    cleaned = text.replace("-\n", "")                      # words broken across lines
    cleaned = re.sub(r"\S+@\S+|https?://\S+|www\.\S+|\b\S+\.(com|in|org|io|net)\S*", " ", cleaned)
    found, seen = [], set()
    lines = [l for l in cleaned.splitlines() if l.strip()]
    for index, line in enumerate(lines):
        if index < 2:          # name and contact lines
            continue
        for position, match in enumerate(re.finditer(r"[A-Za-z][A-Za-z']*", line)):
            word = re.sub(r"'s$", "", match.group(0))
            lower = word.lower()
            if len(word) < 4 or lower in seen or lower in known_extra or word.isupper():
                continue
            if any(c.isupper() for c in word[1:]):         # CamelCase names such as GitHub
                continue
            if word[0].isupper() and position > 0:         # proper nouns inside a sentence
                continue
            if spell.known([lower]):
                continue
            candidates = spell.candidates(lower) or set()
            candidates = [c for c in candidates if c != lower]
            if not candidates:                              # unknown but no likely correction
                continue
            seen.add(lower)
            best = sorted(candidates, key=lambda c: -spell.word_usage_frequency(c))[:3]
            found.append({"word": word, "suggestions": best})
            if len(found) >= 25:
                return found
    return found


def check_language(text, vocabulary=()):
    return {"spelling": check_spelling(text, vocabulary), "wording": check_wording(text)}
