from nlp.entity_extractor import parse_resume_text
from nlp.experience_extractor import extract_experience
from nlp.regex_extractor import URL_RE, find_phone, find_urls


RESUME_TEXT = """JANE DOE
Software Engineer
Hyderabad, Telangana | 500001
jane.doe@example.com | +91 98765 43210
linkedin.com/in/janedoe | github.com/janedoe

PROFESSIONAL SUMMARY
Python developer with experience building web applications.

EDUCATION
B.Tech in Computer Science and Engineering
Osmania University, Hyderabad
2018 - 2022 | 8.5 CGPA
Class XII
State Board, Telangana
2018 | 85%

TECHNICAL SKILLS
Programming Languages: Python, Java, C++, SQL
Frameworks: Flask, Django, React
Databases: PostgreSQL, MongoDB
Tools: Git, Docker, AWS

WORK EXPERIENCE
Software Engineer
Acme Technologies Pvt Ltd
Jan 2023 - Present
- Built REST APIs using Python and Flask.
- Deployed Docker containers on AWS.

Software Developer Intern
Beta Solutions
Jun 2022 - Dec 2022
- Developed React dashboards.

PROJECTS
Resume Parser
Python, Flask, PostgreSQL
https://github.com/janedoe/resume-parser

CERTIFICATIONS
AWS Certified Cloud Practitioner, AWS, 2023

ACHIEVEMENTS
Won hackathon 2021
"""


def parse(text):
    return parse_resume_text(text, ner_runner=lambda value: [])["profile"]


def test_personal_details_from_formatted_contact_line():
    profile = parse(RESUME_TEXT)
    personal = profile["personal_details"]

    assert personal["full_name"] == "Jane Doe"
    assert personal["mobile"] == "9876543210"
    assert personal["city"] == "Hyderabad"
    assert personal["state"] == "Telangana"
    assert personal["pincode"] == "500001"
    assert personal["linkedin"] == "https://linkedin.com/in/janedoe"
    assert personal["github"] == "https://github.com/janedoe"


def test_phone_and_url_patterns():
    assert find_phone("Call +91-98765-43210") == "9876543210"
    assert find_phone("Mobile: 9876543210") == "9876543210"
    assert URL_RE.search("https://github.com/user/project")
    assert find_urls("https://example.com/profile.")["portfolio"] == "https://example.com/profile"


def test_experience_entries_keep_title_company_duration_and_responsibilities():
    experience = parse(RESUME_TEXT)["experience"]

    assert len(experience) == 2
    assert experience[0] == {
        "job_title": "Software Engineer",
        "company": "Acme Technologies Pvt Ltd",
        "duration": "Jan 2023 - Present",
        "responsibilities": [
            "Built REST APIs using Python and Flask.",
            "Deployed Docker containers on AWS.",
        ],
    }
    assert experience[1]["job_title"] == "Software Developer Intern"
    assert experience[1]["company"] == "Beta Solutions"
    assert experience[1]["duration"] == "Jun 2022 - Dec 2022"


def test_internships_use_preview_field_names():
    internships = parse(RESUME_TEXT)["internships"]

    assert internships == [
        {
            "role": "Software Developer Intern",
            "company": "Beta Solutions",
            "duration": "Jun 2022 - Dec 2022",
            "description": "Developed React dashboards.",
        }
    ]


def test_projects_and_certifications_extract_details():
    profile = parse(RESUME_TEXT)

    assert profile["projects"][0]["name"] == "Resume Parser"
    assert profile["projects"][0]["technologies"] == "Python, Flask, PostgreSQL"
    assert profile["projects"][0]["link"] == "https://github.com/janedoe/resume-parser"
    assert profile["certifications"][0]["name"] == "AWS Certified Cloud Practitioner"
    assert profile["certifications"][0]["issuer"] == "AWS"
    assert profile["certifications"][0]["year"] == "2023"
    assert profile["education"][1]["institution"] == "State Board, Telangana"


def test_inline_role_company_and_date_are_grouped():
    experience, _ = extract_experience(
        "",
        sections={
            "experience": (
                "Software Engineer | Acme Technologies Pvt Ltd | Jan 2023 - Present\n"
                "- Built REST APIs using Python and Flask."
            )
        },
    )

    assert len(experience) == 1
    assert experience[0]["job_title"] == "Software Engineer"
    assert experience[0]["company"] == "Acme Technologies Pvt Ltd"
    assert experience[0]["duration"] == "Jan 2023 - Present"


def test_fresher_is_detected_without_experience_section():
    experience, is_fresher = extract_experience(
        "JANE DOE\nFresher with strong Python fundamentals."
    )

    assert experience == []
    assert is_fresher is True
