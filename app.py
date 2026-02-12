import hmac
import os
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

import db

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
ALLOWED_MIMETYPES = {"application/pdf", "image/jpeg", "image/png"}
MAX_FILES = 3
MAX_FILE_SIZE = 5 * 1024 * 1024
STATUS_OPTIONS = ["Reçue", "En cours", "En analyse", "Traitée", "Clôturée"]

MAX_LENGTHS = {
    "full_name": 120,
    "service_role": 120,
    "contact": 120,
    "nature": 120,
    "date_lieu": 180,
    "persons": 500,
    "description": 5000,
}

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-only-change-me")
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASS = os.getenv("ADMIN_PASS", "admin123")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def allowed_file(filename: str) -> bool:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return ext in ALLOWED_EXTENSIONS


def sanitize_text(value: str, field_name: str) -> str:
    value = (value or "").strip()
    max_len = MAX_LENGTHS[field_name]
    if len(value) > max_len:
        raise ValueError(f"Le champ '{field_name}' depasse {max_len} caracteres.")
    return value


def generate_tracking_code() -> str:
    while True:
        token = secrets.token_urlsafe(12)
        token = "".join(ch for ch in token if ch.isalnum()).upper()
        token = token[:12]
        if len(token) < 10:
            continue
        code = f"ALR-{token}"
        if not db.complaint_code_exists(code):
            return code


def admin_required():
    if not session.get("admin_logged_in"):
        abort(403)


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.errorhandler(403)
def forbidden(_):
    return "Acces refuse.", 403


@app.errorhandler(404)
def not_found(_):
    return "Page introuvable.", 404


@app.errorhandler(413)
def too_large(_):
    return "Fichier trop volumineux.", 413


@app.route("/", methods=["GET"])
def home():
    return render_template("home.html")


@app.route("/complaint/new", methods=["GET", "POST"])
def complaint_new():
    if request.method == "GET":
        return render_template("new.html")

    try:
        is_anonymous = 1 if request.form.get("is_anonymous") == "on" else 0
        full_name = sanitize_text(request.form.get("full_name", ""), "full_name")
        service_role = sanitize_text(request.form.get("service_role", ""), "service_role")
        contact = sanitize_text(request.form.get("contact", ""), "contact")
        nature = sanitize_text(request.form.get("nature", ""), "nature")
        date_lieu = sanitize_text(request.form.get("date_lieu", ""), "date_lieu")
        persons = sanitize_text(request.form.get("persons", ""), "persons")
        description = sanitize_text(request.form.get("description", ""), "description")

        declaration_ok = request.form.get("declaration_honneur") == "on"
        data_ok = request.form.get("data_protection") == "on"

        if not declaration_ok or not data_ok:
            raise ValueError("Vous devez cocher les deux cases obligatoires.")
        if not nature:
            raise ValueError("La nature est obligatoire.")
        if not description:
            raise ValueError("La description est obligatoire.")
        if not is_anonymous and not full_name:
            raise ValueError("Le nom est obligatoire si vous n'etes pas anonyme.")

        files = [f for f in request.files.getlist("attachments") if f and f.filename.strip()]
        if len(files) > MAX_FILES:
            raise ValueError("Maximum 3 fichiers autorises.")

        code = generate_tracking_code()
        created_at = now_iso()
        complaint_id = db.insert_complaint(
            code=code,
            created_at=created_at,
            is_anonymous=is_anonymous,
            full_name=full_name if not is_anonymous else "",
            service_role=service_role,
            contact=contact if not is_anonymous else "",
            nature=nature,
            date_lieu=date_lieu,
            persons=persons,
            description=description,
            status="Reçue",
        )

        for file in files:
            original_name = secure_filename(file.filename)
            if not original_name or not allowed_file(original_name):
                raise ValueError("Type de fichier non autorise (pdf/jpg/png).")

            mimetype = (file.mimetype or "").lower()
            if mimetype not in ALLOWED_MIMETYPES:
                raise ValueError("MIME type non autorise (pdf/jpg/png).")

            data = file.read()
            if len(data) > MAX_FILE_SIZE:
                raise ValueError("Un fichier depasse 5MB.")

            ext = original_name.rsplit(".", 1)[-1].lower()
            stored_name = f"{uuid.uuid4().hex}.{ext}"
            stored_path = (UPLOAD_DIR / stored_name).resolve()

            if UPLOAD_DIR.resolve() not in stored_path.parents:
                raise ValueError("Chemin de fichier invalide.")

            with open(stored_path, "wb") as f:
                f.write(data)

            db.insert_attachment(
                complaint_id=complaint_id,
                filename=original_name,
                stored_path=stored_name,
                uploaded_at=now_iso(),
            )

        return render_template("new.html", tracking_code=code)

    except ValueError as exc:
        flash(str(exc), "error")
        return render_template("new.html"), 400
    except Exception:
        flash("Erreur serveur inattendue.", "error")
        return render_template("new.html"), 500


@app.route("/track", methods=["GET"])
def track_page():
    return render_template("track.html")


@app.route("/api/track", methods=["POST"])
def track_api():
    payload = request.get_json(silent=True) or {}
    code = (payload.get("code") or request.form.get("code") or "").strip().upper()
    if not code:
        return jsonify({"ok": False, "message": "Code requis."}), 400

    complaint = db.get_complaint_by_code(code)
    if not complaint:
        return jsonify({"ok": False, "message": "Code introuvable."}), 404

    return jsonify(
        {
            "ok": True,
            "code": complaint["code"],
            "status": complaint["status"],
            "created_at": complaint["created_at"],
            "nature": complaint["nature"],
        }
    )


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "GET":
        return render_template("admin_login.html")

    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""

    valid_user = hmac.compare_digest(username, ADMIN_USER)
    valid_pass = hmac.compare_digest(password, ADMIN_PASS)

    if valid_user and valid_pass:
        session["admin_logged_in"] = True
        return redirect(url_for("admin_complaints"))

    flash("Identifiants invalides.", "error")
    return render_template("admin_login.html"), 401


@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


@app.route("/admin/complaints", methods=["GET"])
def admin_complaints():
    admin_required()
    complaints = db.list_complaints()
    return render_template("admin_list.html", complaints=complaints)


@app.route("/admin/complaints/<int:complaint_id>", methods=["GET"])
def admin_complaint_detail(complaint_id: int):
    admin_required()
    complaint = db.get_complaint_by_id(complaint_id)
    if not complaint:
        abort(404)
    attachments = db.get_attachments_for_complaint(complaint_id)
    return render_template(
        "admin_detail.html",
        complaint=complaint,
        attachments=attachments,
        status_options=STATUS_OPTIONS,
    )


@app.route("/admin/complaints/<int:complaint_id>/status", methods=["POST"])
def admin_update_status(complaint_id: int):
    admin_required()
    new_status = (request.form.get("status") or "").strip()
    if new_status not in STATUS_OPTIONS:
        flash("Statut invalide.", "error")
        return redirect(url_for("admin_complaint_detail", complaint_id=complaint_id))

    updated = db.update_complaint_status(complaint_id, new_status)
    if not updated:
        abort(404)

    flash("Statut mis a jour.", "success")
    return redirect(url_for("admin_complaint_detail", complaint_id=complaint_id))


@app.route("/admin/download/<int:attachment_id>", methods=["GET"])
def admin_download_attachment(attachment_id: int):
    admin_required()
    attachment = db.get_attachment_by_id(attachment_id)
    if not attachment:
        abort(404)

    stored_name = attachment["stored_path"]
    safe_name = os.path.basename(stored_name)
    file_path = (UPLOAD_DIR / safe_name).resolve()

    if UPLOAD_DIR.resolve() not in file_path.parents:
        abort(403)
    if not file_path.exists():
        abort(404)

    return send_from_directory(
        UPLOAD_DIR,
        safe_name,
        as_attachment=True,
        download_name=attachment["filename"],
    )


if __name__ == "__main__":
    db.init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
else:
    db.init_db()

