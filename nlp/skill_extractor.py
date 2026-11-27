from nlp import regex_extractor


SKILL_CATEGORIES = {
    "Programming Languages": {
        "Python": ["Python"],
        "Java": ["Java"],
        "C": ["C"],
        "C++": ["C++", "CPP"],
        "C#": ["C#", "C Sharp"],
        "JavaScript": ["JavaScript", "JS"],
        "TypeScript": ["TypeScript", "TS"],
        "Go": ["Golang", "Go Language"],
        "Rust": ["Rust"],
        "PHP": ["PHP"],
        "Ruby": ["Ruby"],
        "R": ["R Language"],
        "SQL": ["SQL"],
        "Kotlin": ["Kotlin"],
        "Swift": ["Swift"],
        "Dart": ["Dart"],
    },
    "Frameworks and Libraries": {
        "Flask": ["Flask"],
        "Django": ["Django"],
        "FastAPI": ["FastAPI"],
        "Spring Boot": ["Spring Boot", "Spring"],
        "React": ["React", "ReactJS", "React.js"],
        "Angular": ["Angular"],
        "Vue.js": ["Vue", "Vue.js"],
        "Node.js": ["Node.js", "NodeJS", "Node"],
        "Express.js": ["Express.js", "Express"],
        "TensorFlow": ["TensorFlow"],
        "PyTorch": ["PyTorch", "Torch"],
        "Pandas": ["Pandas"],
        "NumPy": ["NumPy", "Numpy"],
        "Scikit-learn": ["Scikit-learn", "Sklearn", "SciKit Learn"],
    },
    "Databases": {
        "MySQL": ["MySQL"],
        "PostgreSQL": ["PostgreSQL", "Postgres"],
        "SQLite": ["SQLite"],
        "MongoDB": ["MongoDB", "Mongo DB"],
        "Redis": ["Redis"],
        "Oracle": ["Oracle DB", "Oracle"],
        "SQL Server": ["SQL Server", "MSSQL"],
    },
    "Tools and Platforms": {
        "Git": ["Git"],
        "GitHub": ["GitHub"],
        "Docker": ["Docker"],
        "Kubernetes": ["Kubernetes", "K8s"],
        "AWS": ["AWS", "Amazon Web Services"],
        "Azure": ["Azure", "Microsoft Azure"],
        "Google Cloud": ["Google Cloud", "GCP"],
        "Jenkins": ["Jenkins"],
        "Linux": ["Linux"],
        "Postman": ["Postman"],
        "Excel": ["MS Excel", "Microsoft Excel", "Excel"],
        "Power BI": ["Power BI", "PowerBI"],
        "Tableau": ["Tableau"],
        "Tesseract": ["Tesseract"],
        "Transformers": ["Transformers", "Hugging Face Transformers"],
    },
    "Soft Skills": {
        "Communication": ["Communication", "Communication Skills"],
        "Teamwork": ["Teamwork", "Team Player"],
        "Leadership": ["Leadership"],
        "Problem Solving": ["Problem Solving"],
        "Time Management": ["Time Management"],
        "Adaptability": ["Adaptability"],
    },
}


def _alias_pattern(alias: str) -> str:
    escaped = regex_extractor.unique([alias])[0]
    parts = [part for part in escaped.replace(".", r"\.").replace("+", r"\+").replace("#", r"\#").split(" ") if part]
    body = r"[\s\-/]*".join(parts)
    return rf"(?<![A-Za-z0-9+#]){body}(?![A-Za-z0-9+#])"


def extract_skills(text: str, section_text: str = "") -> list:
    search_text = section_text if section_text and section_text.strip() else text
    found = []
    for aliases in SKILL_CATEGORIES.values():
        for canonical, alias_values in aliases.items():
            for alias in alias_values:
                if regex_extractor.re.search(_alias_pattern(alias), search_text, regex_extractor.re.IGNORECASE):
                    found.append(canonical)
                    break
    return regex_extractor.unique(found)


def categorize_skills(skills: list) -> dict:
    result = {category: [] for category in SKILL_CATEGORIES}
    for skill in skills:
        normalized = skill.strip().lower()
        for category, aliases in SKILL_CATEGORIES.items():
            if normalized in {name.lower() for name in aliases}:
                result[category].append(skill)
                break
    return result
