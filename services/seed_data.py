"""Starter data: resume templates, job roles and their required skills."""

RESUME_TEMPLATES = [
    ("classic", "Classic", "Centered header, serif type. Traditional and ATS-friendly."),
    ("modern", "Modern", "Left-aligned header with a blue accent. Clean sans-serif."),
    ("compact", "Compact", "Tighter spacing with section labels on the left. Fits more on a page."),
]

ROLE_DESCRIPTIONS = {
    "Python Developer": "Builds back-end services and tools in Python.",
    "Java Developer": "Builds enterprise and back-end applications in Java.",
    "Web Developer": "Builds responsive websites and web interfaces.",
    "Full Stack Developer": "Works on both the front end and back end of web applications.",
    "Data Analyst": "Collects, cleans and analyses data to support decisions.",
    "Software Engineer": "Designs, builds and tests software using sound engineering practice.",
    "Machine Learning Engineer": "Builds and deploys machine learning models.",
    "Database Administrator": "Designs, secures and maintains databases.",
}

ROLE_SKILLS = {
    "Python Developer": ["Python", "SQL", "Flask", "Git", "REST API"],
    "Java Developer": ["Java", "OOP", "Spring Boot", "SQL", "Git", "REST API", "Maven", "JUnit"],
    "Web Developer": ["HTML", "CSS", "JavaScript", "Bootstrap", "Git", "React",
                      "Responsive Design", "REST API"],
    "Full Stack Developer": ["HTML", "CSS", "JavaScript", "React", "Node.js", "Express.js",
                             "SQL", "MongoDB", "Git", "REST API"],
    "Data Analyst": ["Python", "SQL", "Excel", "Pandas", "NumPy", "Data Visualization",
                     "Statistics", "Power BI"],
    "Software Engineer": ["Data Structures and Algorithms", "OOP", "Git", "SQL",
                          "Problem Solving", "Testing", "System Design", "Agile"],
    "Machine Learning Engineer": ["Python", "Machine Learning", "Scikit-learn", "TensorFlow",
                                  "Pandas", "NumPy", "Statistics", "Deep Learning", "SQL", "Git"],
    "Database Administrator": ["SQL", "MySQL", "PostgreSQL", "Database Design",
                               "Backup and Recovery", "Performance Tuning", "Indexing", "Linux"],
}

# Extra skills used only to recognise skills inside pasted job descriptions and PDF resumes.
COMMON_SKILLS = [
    "Python", "Java", "C", "C++", "C#", "JavaScript", "TypeScript", "PHP", "Go", "Kotlin", "Swift",
    "HTML", "CSS", "Bootstrap", "Tailwind CSS", "React", "Angular", "Vue", "Node.js", "Express.js",
    "Flask", "Django", "FastAPI", "Spring Boot", "REST API", "GraphQL", "SQL", "MySQL",
    "PostgreSQL", "MongoDB", "SQLite", "Oracle", "Redis", "Git", "GitHub", "Docker", "Kubernetes",
    "Linux", "AWS", "Azure", "Google Cloud", "CI/CD", "Jenkins", "Agile", "Scrum", "JUnit",
    "Maven", "Testing", "Selenium", "Pytest", "OOP", "Data Structures and Algorithms",
    "System Design", "Problem Solving", "Machine Learning", "Deep Learning", "TensorFlow",
    "PyTorch", "Scikit-learn", "Pandas", "NumPy", "Matplotlib", "Data Visualization",
    "Statistics", "Excel", "Power BI", "Tableau", "NLP", "Computer Vision", "Data Cleaning",
    "Database Design", "Indexing", "Performance Tuning", "Backup and Recovery", "Responsive Design",
    "Figma", "Android", "Flutter", "Networking", "Cyber Security", "Communication", "Teamwork",
    "Leadership", "Time Management", "Critical Thinking", "Arduino", "IoT", "Embedded C",
]
