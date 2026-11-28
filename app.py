import io
import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

import config
from database import db
from services import data_validator, deet_mapper, profile_service, upload_validator
from nlp.education_extractor import highest_qualification
from nlp.skill_extractor import SKILL_CATEGORIES


app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_BYTES

JOBS = {}
JOBS_LOCK = threading.Lock()
db.init_db()


def _set_job(job_id: str, **changes) -> None:
    with JOBS_LOCK:
        JOBS.setdefault(job_id, {}).update(changes)


def _get_job(job_id: str) -> dict:
    with JOBS_LOCK:
        return dict(JOBS.get(job_id, {}))


def _process_job(job_id: str, file_path: Path) -> None:
    job = _get_job(job_id)
    _set_job(job_id, status="processing", progress=15, message="Reading and cleaning resume text.")

    def update_progress(progress: int, message: str) -> None:
        _set_job(job_id, progress=progress, message=message)

    try:
        result = profile_service.process_resume_file(
            str(file_path),
            job.get("filename", "resume"),
            progress_callback=update_progress,
        )
        _set_job(
            job_id,
            status="complete",
            progress=100,
            message="Extraction complete.",
            result=result,
            completed_at=datetime.now(timezone.utc).isoformat(),
        )
    except Exception as exc:
        _set_job(
            job_id,
            status="error",
            progress=0,
            message="Resume processing failed.",
            error=str(exc),
        )
    finally:
        try:
            file_path.unlink(missing_ok=True)
        except OSError:
            pass


def _parse_repeated(prefix: str, fields: list) -> list:
    pattern = re.compile(
        rf"^{re.escape(prefix)}-(\d+)-(?:{'|'.join(re.escape(field) for field in fields)})$"
    )
    indices = set()
    for key in request.form:
        match = pattern.match(key)
        if match:
            indices.add(int(match.group(1)))

    items = []
    for index in sorted(indices):
        item = {field: request.form.get(f"{prefix}-{index}-{field}", "").strip() for field in fields}
        if any(item.values()):
            items.append(item)
    return items


def _skill_items(profile: dict) -> list:
    items = []
    grouped = profile.get("skills_by_category") or {}
    for category, names in grouped.items():
        for name in names:
            items.append({"name": name, "category": category})
    listed = {item["name"] for item in items}
    for name in profile.get("skills", []):
        if name not in listed:
            items.append({"name": name, "category": "Other"})
    return items


def _preview_profile(profile: dict) -> dict:
    preview_profile = dict(profile)
    preview_profile["skill_items"] = _skill_items(profile)
    return preview_profile


def _profile_from_form(base_profile: dict) -> dict:
    personal = {}
    for field in [
        "full_name", "email", "mobile", "address", "city", "state",
        "pincode", "linkedin", "github", "portfolio",
    ]:
        personal[field] = request.form.get(f"personal-{field}", "").strip()

    education = _parse_repeated(
        "education",
        ["qualification", "specialization", "institution", "graduation_year", "percentage_or_cgpa"],
    )
    skill_items = _parse_repeated("skills", ["name", "category"])
    skills = [item["name"] for item in skill_items if item["name"]]
    skills_by_category = {category: [] for category in SKILL_CATEGORIES}
    skills_by_category["Other"] = []
    for item in skill_items:
        if not item["name"]:
            continue
        category = item["category"] or "Other"
        skills_by_category.setdefault(category, []).append(item["name"])

    experience = _parse_repeated("experience", ["job_title", "company", "duration", "responsibilities"])
    projects = _parse_repeated("projects", ["name", "description", "technologies", "link"])
    certifications = _parse_repeated("certifications", ["name", "issuer", "year"])
    internships = _parse_repeated("internships", ["role", "company", "duration", "description"])
    achievements = _parse_repeated("achievements", ["title", "description"])

    fresher_value = request.form.get("is_fresher", "unknown")
    is_fresher = {"true": True, "false": False}.get(fresher_value)

    languages = [value.strip() for value in request.form.get("languages_known", "").split(",") if value.strip()]
    interests = [value.strip() for value in request.form.get("career_interests", "").split(",") if value.strip()]

    qualification = request.form.get("highest_qualification", "").strip() or highest_qualification(education)

    return {
        "personal_details": personal,
        "highest_qualification": qualification,
        "education": education,
        "skills": skills,
        "skills_by_category": skills_by_category,
        "experience": experience,
        "projects": projects,
        "certifications": certifications,
        "internships": internships,
        "achievements": achievements,
        "is_fresher": is_fresher,
        "additional": {
            "languages_known": languages,
            "career_interests": interests,
        },
        "source_profile": base_profile.get("source_profile", {}),
    }


@app.route("/")
def index():
    return render_template("index.html", model_status=profile_service.profile_model_status())


@app.route("/upload", methods=["GET", "POST"])
def upload():
    if request.method == "GET":
        return render_template(
            "upload.html",
            error=request.args.get("error", ""),
            persistence_enabled=config.ENABLE_PERSISTENCE,
        )

    if "resume" not in request.files:
        return render_template(
            "upload.html",
            error="Please choose a resume file.",
            persistence_enabled=config.ENABLE_PERSISTENCE,
        ), 400

    uploaded = request.files["resume"]
    if not uploaded.filename:
        return render_template(
            "upload.html",
            error="Please choose a resume file.",
            persistence_enabled=config.ENABLE_PERSISTENCE,
        ), 400

    try:
        safe_name = upload_validator.validate_upload(uploaded)
    except ValueError as exc:
        return render_template(
            "upload.html",
            error=str(exc),
            persistence_enabled=config.ENABLE_PERSISTENCE,
        ), 400

    job_id = str(uuid.uuid4())
    file_path = config.UPLOAD_FOLDER / f"{job_id}_{safe_name}"
    uploaded.save(str(file_path))

    session.pop("final_profile", None)
    session.pop("persisted", None)
    session["storage_consent"] = config.ENABLE_PERSISTENCE and request.form.get("consent") == "on"

    _set_job(
        job_id,
        status="queued",
        progress=5,
        message="Upload received.",
        filename=safe_name,
    )
    thread = threading.Thread(target=_process_job, args=(job_id, file_path), daemon=True)
    thread.start()
    return redirect(url_for("processing", job_id=job_id))


@app.route("/processing/<job_id>")
def processing(job_id: str):
    job = _get_job(job_id)
    if not job:
        return redirect(url_for("upload", error="This processing session was not found."))
    return render_template("processing.html", job_id=job_id, job=job)


@app.route("/api/job/<job_id>")
def api_job(job_id: str):
    job = _get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found."}), 404
    return jsonify(
        {
            "status": job.get("status", "queued"),
            "progress": job.get("progress", 0),
            "message": job.get("message", ""),
            "error": job.get("error", ""),
            "complete": job.get("status") == "complete",
        }
    )


@app.route("/preview", methods=["GET", "POST"])
def preview():
    job_id = request.args.get("job_id") or session.get("job_id", "")
    job = _get_job(job_id)
    if not job or job.get("status") != "complete":
        return redirect(url_for("upload", error="Complete a resume extraction first."))
    result = job["result"]
    session["job_id"] = job_id
    session.pop("final_profile", None)
    session.pop("persisted", None)

    if request.method == "GET":
        return render_template(
            "preview.html",
            profile=_preview_profile(result["profile"]),
            skill_categories=list(SKILL_CATEGORIES),
            text_length=result.get("text_length", 0),
            extraction_method=result.get("extraction_method", "unknown"),
            meta=result["extraction_meta"],
            mapping=result["deet_mapping"],
            warnings=result["warnings"],
            errors=[],
            statuses=result["extraction_meta"]["field_status"],
        )

    base_profile = result["profile"]
    profile = _profile_from_form(base_profile)
    errors = data_validator.validate_profile(profile)
    consent = request.form.get("consent") == "on"
    if not consent:
        errors.append("Please confirm that you verified the information above.")

    if errors:
        return render_template(
            "preview.html",
            profile=_preview_profile(profile),
            skill_categories=list(SKILL_CATEGORIES),
            text_length=result.get("text_length", 0),
            extraction_method=result.get("extraction_method", "unknown"),
            meta=result["extraction_meta"],
            mapping=deet_mapper.map_to_deet(profile),
            warnings=result["warnings"],
            errors=errors,
            statuses=result["extraction_meta"]["field_status"],
        ), 400

    final_profile = profile_service.finalize_profile(profile)
    persisted = profile_service.persist_if_allowed(
        final_profile,
        consent or session.get("storage_consent", False),
    )
    session["final_profile"] = final_profile
    session["persisted"] = persisted
    return redirect(url_for("confirmation"))


@app.route("/confirmation")
def confirmation():
    final_profile = session.get("final_profile")
    if not final_profile:
        return redirect(url_for("upload", error="Confirm your profile before continuing."))
    return render_template(
        "confirmation.html",
        final_profile=final_profile,
        portal_url=config.DEET_PORTAL_URL,
        persisted=session.get("persisted", False),
        persistence_enabled=config.ENABLE_PERSISTENCE,
    )


@app.route("/download")
def download():
    final_profile = session.get("final_profile")
    if not final_profile:
        abort(404)
    payload = json.dumps(final_profile, indent=2, ensure_ascii=False)
    return send_file(
        io.BytesIO(payload.encode("utf-8")),
        mimetype="application/json",
        as_attachment=True,
        download_name="deet_profile.json",
    )


@app.route("/reset", methods=["POST"])
def reset():
    session.clear()
    return redirect(url_for("index"))


@app.errorhandler(413)
def file_too_large(_error):
    return render_template(
        "upload.html",
        error="The uploaded file is too large.",
        persistence_enabled=config.ENABLE_PERSISTENCE,
    ), 413


if __name__ == "__main__":
    app.run(debug=True)
