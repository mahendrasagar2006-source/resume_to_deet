import io
import time

import pytest
from docx import Document

import app as flask_app
import config
from database import db
from nlp.entity_extractor import parse_resume_text
from services import deet_mapper


RESUME_TEXT = """Jane Doe
jane@example.com | 9876543210
Hyderabad, Telangana
EDUCATION
B.Tech Computer Science, Osmania University 2024 85%
SKILLS
Python, Flask, SQL
"""


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(config, "USE_TRANSFORMER", False)
    flask_app.JOBS.clear()
    with flask_app.app.test_client() as test_client:
        yield test_client
    flask_app.JOBS.clear()


def make_job():
    extraction = parse_resume_text(RESUME_TEXT, ner_runner=lambda text: [])
    profile = extraction["profile"]
    return {
        "status": "complete",
        "progress": 100,
        "message": "Extraction complete.",
        "result": {
            "profile": profile,
            "text_length": len(RESUME_TEXT),
            "extraction_method": "docx",
            "warnings": [],
            "extraction_meta": extraction["extraction_meta"],
            "deet_mapping": deet_mapper.map_to_deet(profile),
        },
    }


def register_complete_job(client):
    flask_app.JOBS["test-job"] = make_job()
    with client.session_transaction() as session:
        session["job_id"] = "test-job"
    return "test-job"


def valid_form(**changes):
    form = {
        "personal-full_name": "Jane Doe",
        "personal-email": "jane@example.com",
        "personal-mobile": "9876543210",
        "personal-address": "Hyderabad",
        "personal-city": "Hyderabad",
        "personal-state": "Telangana",
        "personal-pincode": "500001",
        "personal-linkedin": "",
        "personal-github": "",
        "personal-portfolio": "",
        "is_fresher": "false",
        "education-0-qualification": "B.Tech",
        "education-0-specialization": "Computer Science",
        "education-0-institution": "Osmania University",
        "education-0-graduation_year": "2024",
        "education-0-percentage_or_cgpa": "85%",
        "skills-0-name": "Python",
        "skills-0-category": "Programming Languages",
        "languages_known": "English, Telugu",
        "career_interests": "Backend development",
        "highest_qualification": "B.Tech",
        "consent": "on",
    }
    form.update(changes)
    return form


def docx_bytes():
    document = Document()
    for line in RESUME_TEXT.splitlines():
        document.add_paragraph(line)
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def test_pages_render(client):
    for path in ["/", "/upload", "/static/css/style.css", "/static/js/script.js"]:
        assert client.get(path).status_code == 200

    flask_app.JOBS["queued-job"] = {"status": "queued", "progress": 5, "message": "Upload received."}
    processing = client.get("/processing/queued-job")
    assert processing.status_code == 200
    assert b"data-api-url=" in processing.data
    assert client.get("/api/job/queued-job").get_json()["status"] == "queued"
    assert client.get("/api/job/missing").status_code == 404


def test_upload_processing_preview_confirmation_and_download(client, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "UPLOAD_FOLDER", tmp_path)

    response = client.post(
        "/upload",
        data={"resume": (io.BytesIO(docx_bytes()), "resume.docx")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    job_id = response.headers["Location"].rsplit("/", 1)[-1]

    for _ in range(50):
        status = client.get(f"/api/job/{job_id}").get_json()
        if status["status"] in {"complete", "error"}:
            break
        time.sleep(0.1)
    assert status["status"] == "complete"

    preview = client.get(f"/preview?job_id={job_id}")
    assert preview.status_code == 200
    assert b"Jane Doe" in preview.data
    assert b'name="consent" required' in preview.data

    confirmed = client.post(f"/preview?job_id={job_id}", data=valid_form())
    assert confirmed.status_code == 302
    assert confirmed.headers["Location"].endswith("/confirmation")
    assert client.get("/confirmation").status_code == 200

    download = client.get("/download")
    assert download.status_code == 200
    assert b'"target_system": "DEET-compatible jobseeker profile"' in download.data


def test_preview_requires_consent_and_accepts_blank_optional_years(client):
    job_id = register_complete_job(client)

    missing_consent = valid_form()
    missing_consent.pop("consent")
    response = client.post(f"/preview?job_id={job_id}", data=missing_consent)
    assert response.status_code == 400
    assert b"Please confirm that you verified the information above." in response.data

    form = valid_form(
        **{
            "education-0-graduation_year": "",
            "skills-2-name": "Flask",
            "skills-2-category": "Frameworks and Libraries",
        }
    )
    response = client.post(f"/preview?job_id={job_id}", data=form)
    assert response.status_code == 302

    with client.session_transaction() as session:
        skills = session["final_profile"]["profile"]["skills"]
    assert "Flask" in skills


def test_upload_consent_enables_persistence_when_configured(client, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "UPLOAD_FOLDER", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "profiles.db")
    monkeypatch.setattr(config, "ENABLE_PERSISTENCE", True)
    db.init_db()

    upload = client.post(
        "/upload",
        data={"resume": (io.BytesIO(docx_bytes()), "resume.docx"), "consent": "on"},
        content_type="multipart/form-data",
    )
    assert upload.status_code == 302
    with client.session_transaction() as session:
        assert session["storage_consent"] is True

    job_id = register_complete_job(client)
    response = client.post(f"/preview?job_id={job_id}", data=valid_form())
    assert response.status_code == 302
    confirmation = client.get("/confirmation")
    assert b"saved locally because you opted in" in confirmation.data
