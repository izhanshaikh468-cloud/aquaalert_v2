# app.py
# Day 3 adds: AI-powered complaint submission — text classification (issue
# type + severity), map location picking, and photo upload. Days 1-2
# (database, auth) stay untouched underneath this.

import os
import uuid
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from PIL import Image as PILImage
import joblib

from config import Config
from extensions import db, login_manager
from models import User, OrganizationProfile, Complaint, ComplaintStatusHistory, Notification

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "error"

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

# Create tables at import time (not just under __main__) so this also works
# when a production WSGI server like gunicorn imports app.py as a module
# instead of running it as a script (e.g. on Render: `gunicorn app:app`).
with app.app_context():
    db.create_all()

# =========================================================================
# AI Model Loading
# =========================================================================
# These were trained by model/train_model.py. We load them ONCE here at
# startup (not on every request) since loading a model from disk is slow
# and the model itself doesn't change while the app is running.
MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model")
AI_MODELS_LOADED = False

try:
    vectorizer = joblib.load(os.path.join(MODEL_DIR, "vectorizer.pkl"))
    issue_model = joblib.load(os.path.join(MODEL_DIR, "issue_model.pkl"))
    severity_model = joblib.load(os.path.join(MODEL_DIR, "severity_model.pkl"))
    AI_MODELS_LOADED = True
except FileNotFoundError:
    # This lets the app still start (so you can browse pages, register, etc.)
    # even if you forgot to run train_model.py — the report form will just
    # show a clear error instead of crashing the whole server.
    vectorizer = issue_model = severity_model = None


def classify_report(description_text):
    """Runs the trained AI models on a complaint's text and returns
    (issue_type, severity) — both predicted automatically, with no
    manual tagging by the citizen or any admin."""
    X = vectorizer.transform([description_text])
    issue_type = issue_model.predict(X)[0]
    severity = severity_model.predict(X)[0]
    return issue_type, severity


# Rule-based hint: which kind of organization TYPICALLY handles each issue
# type. This is intentionally simple and transparent (not a trained model)
# — public-health-risk issues (contamination, sewage) are usually a
# government/municipal responsibility, while maintenance-style issues
# (leakage, infrastructure) are commonly picked up by NGOs and local
# volunteer groups too. This is shown as a HINT to help organizations and
# citizens understand likely ownership — the actual assigned organization
# (Day 5) is always the authoritative answer once a case is claimed.
ORG_TYPE_HINTS = {
    "Contamination": "Government",
    "Sewage Mixing": "Government",
    "Supply Shortage": "Government",
    "Leakage": "Independent NGO",
    "Infrastructure Damage": "Independent NGO",
    "Other": "Either",
}


def suggest_org_type(issue_type):
    return ORG_TYPE_HINTS.get(issue_type, "Either")


SEVERITY_RANK = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}

# The 5 canonical stages every complaint moves through, in order. Used to
# build the visual tracker on the complaint detail page (Day 4).
STAGE_ORDER = ["Reported", "Under Review", "Assigned", "In Progress", "Resolved"]


def build_stage_timeline(complaint):
    """Returns a list of 5 dicts (one per stage in STAGE_ORDER) describing
    whether each stage is complete/current/upcoming, plus the matching
    status_history entry (note + timestamp) if that stage has happened yet.
    Keeping this logic in Python (not Jinja) makes it easy to test directly
    and keeps the template simple."""
    current_index = STAGE_ORDER.index(complaint.status) if complaint.status in STAGE_ORDER else 0

    # Map each stage name to its most recent matching history entry, if any.
    history_by_stage = {}
    for entry in complaint.status_history:
        history_by_stage[entry.stage] = entry  # later entries overwrite earlier ones

    timeline = []
    for i, stage_name in enumerate(STAGE_ORDER):
        timeline.append({
            "name": stage_name,
            "is_complete": i < current_index,
            "is_current": i == current_index,
            "is_upcoming": i > current_index,
            "entry": history_by_stage.get(stage_name),
        })
    return timeline

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


def allowed_image(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS


def save_uploaded_photo(file_storage):
    """Saves an uploaded photo with a safe, unique filename and shrinks it
    to a reasonable max size so the app stays fast and storage-friendly.
    Returns the saved filename, or None if no valid file was provided."""
    if not file_storage or file_storage.filename == "":
        return None
    if not allowed_image(file_storage.filename):
        return None

    ext = secure_filename(file_storage.filename).rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    save_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)

    image = PILImage.open(file_storage)
    image = image.convert("RGB") if image.mode in ("P", "RGBA") else image
    max_dim = 1280
    if max(image.size) > max_dim:
        ratio = max_dim / max(image.size)
        new_size = (int(image.size[0] * ratio), int(image.size[1] * ratio))
        image = image.resize(new_size)
    image.save(save_path, optimize=True, quality=85)

    return unique_name


@login_manager.user_loader
def load_user(user_id):
    """Tells Flask-Login how to load a logged-in user from their session."""
    return User.query.get(int(user_id))


@app.context_processor
def inject_unread_notification_count():
    """Makes the unread count available to every template (base.html reads
    it to draw the badge on the notification bell) without every route
    having to pass it in explicitly."""
    if current_user.is_authenticated:
        count = Notification.query.filter_by(
            user_id=current_user.id, is_read=False
        ).count()
        return {"unread_notification_count": count}
    return {"unread_notification_count": 0}


# =========================================================================
# Home
# =========================================================================
@app.route("/")
def home():
    # These power the homepage stats strip. Pulled from the REAL database
    # rather than hardcoded placeholder numbers — on a fresh install these
    # will honestly show 0 until real reports come in, which is the right
    # behavior for an academic submission (no fabricated metrics).
    total_reports = Complaint.query.count()
    total_resolved = Complaint.query.filter_by(status="Resolved").count()
    locations_covered = (
        db.session.query(Complaint.location_text)
        .filter(Complaint.location_text.isnot(None), Complaint.location_text != "")
        .distinct()
        .count()
    )
    active_orgs = User.query.filter_by(role="organization").count()

    resolved_with_times = Complaint.query.filter(
        Complaint.status == "Resolved", Complaint.resolved_at.isnot(None)
    ).all()
    if resolved_with_times:
        avg_days = sum(
            (c.resolved_at - c.created_at).total_seconds() for c in resolved_with_times
        ) / len(resolved_with_times) / 86400
        avg_response_days = round(avg_days, 1)
    else:
        avg_response_days = None

    stats = {
        "total_reports": total_reports,
        "total_resolved": total_resolved,
        "locations_covered": locations_covered,
        "active_orgs": active_orgs,
        "avg_response_days": avg_response_days,
    }
    return render_template("index.html", stats=stats)


# =========================================================================
# Registration
# =========================================================================
@app.route("/register")
def register_choice():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("register_choice.html")


@app.route("/register/citizen", methods=["GET", "POST"])
def register_citizen():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # ---- Validation ----
        if not name or not email or not password:
            flash("Please fill in all fields.", "error")
            return redirect(url_for("register_citizen"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("register_citizen"))

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return redirect(url_for("register_citizen"))

        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists. Please log in instead.", "error")
            return redirect(url_for("login"))

        # ---- Create the citizen account ----
        new_user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
            role="citizen"
        )
        db.session.add(new_user)
        db.session.commit()

        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register_citizen.html")


@app.route("/register/organization", methods=["GET", "POST"])
def register_organization():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        org_name = request.form.get("org_name", "").strip()
        org_type = request.form.get("org_type", "")
        description = request.form.get("description", "").strip()
        area_covered = request.form.get("area_covered", "").strip()

        # ---- Validation ----
        if not all([name, email, password, org_name, org_type]):
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("register_organization"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("register_organization"))

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return redirect(url_for("register_organization"))

        if org_type not in ("Government", "Independent NGO"):
            flash("Please select a valid organization type.", "error")
            return redirect(url_for("register_organization"))

        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists. Please log in instead.", "error")
            return redirect(url_for("login"))

        # ---- Create the user account first (so it gets an id) ----
        new_user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
            role="organization"
        )
        db.session.add(new_user)
        db.session.commit()

        # ---- Then create its organization profile, linked by user_id ----
        new_profile = OrganizationProfile(
            user_id=new_user.id,
            org_name=org_name,
            org_type=org_type,
            description=description,
            area_covered=area_covered
        )
        db.session.add(new_profile)
        db.session.commit()

        flash("Organization account created successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register_organization.html")


# =========================================================================
# Login / Logout
# =========================================================================
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            flash(f"Welcome back, {user.name}!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")
        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))


# =========================================================================
# Dashboards (role-based redirect happens here)
# =========================================================================
@app.route("/dashboard")
@login_required
def dashboard():
    """A single entry point that sends each logged-in user to the
    dashboard that matches their role."""
    if current_user.role == "citizen":
        return redirect(url_for("citizen_dashboard"))
    elif current_user.role == "organization":
        return redirect(url_for("organization_dashboard"))
    abort(403)


@app.route("/citizen/dashboard")
@login_required
def citizen_dashboard():
    if current_user.role != "citizen":
        flash("That page is only available to citizen accounts.", "error")
        return redirect(url_for("dashboard"))

    complaints = (
        Complaint.query.filter_by(citizen_id=current_user.id)
        .order_by(Complaint.created_at.desc())
        .all()
    )
    return render_template("citizen_dashboard.html", complaints=complaints)


@app.route("/citizen/report", methods=["GET", "POST"])
@login_required
def submit_report():
    if current_user.role != "citizen":
        flash("Only citizen accounts can submit reports.", "error")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        if not AI_MODELS_LOADED:
            flash(
                "The AI classifier isn't trained yet. Run 'python train_model.py' "
                "inside the model folder, then restart the app.", "error"
            )
            return redirect(url_for("submit_report"))

        description = request.form.get("description", "").strip()
        location_text = request.form.get("location_text", "").strip()
        latitude = request.form.get("latitude", "").strip()
        longitude = request.form.get("longitude", "").strip()

        if not description:
            flash("Please describe the issue before submitting.", "error")
            return redirect(url_for("submit_report"))

        if not latitude or not longitude:
            flash("Please select a location on the map before submitting.", "error")
            return redirect(url_for("submit_report"))

        # ---- AI classification happens here, instantly, on submission ----
        issue_type, severity = classify_report(description)

        # ---- Photo upload (optional but recommended) ----
        photo_file = request.files.get("photo")
        saved_filename = None
        if photo_file and photo_file.filename:
            saved_filename = save_uploaded_photo(photo_file)
            if saved_filename is None:
                flash("Photo must be a PNG, JPG, or WEBP file under 5MB.", "error")
                return redirect(url_for("submit_report"))

        new_complaint = Complaint(
            citizen_id=current_user.id,
            description=description,
            issue_type=issue_type,
            severity=severity,
            latitude=float(latitude),
            longitude=float(longitude),
            location_text=location_text or None,
            image_before=saved_filename,
            status="Under Review",
        )
        db.session.add(new_complaint)
        db.session.commit()

        # ---- Stage history: Reported, then instantly Under Review (AI ran) ----
        db.session.add(ComplaintStatusHistory(
            complaint_id=new_complaint.id, stage="Reported",
            note="Citizen submitted the report."
        ))
        db.session.add(ComplaintStatusHistory(
            complaint_id=new_complaint.id, stage="Under Review",
            note=f"AI classified this as {issue_type} / {severity} severity."
        ))
        db.session.add(Notification(
            user_id=current_user.id, complaint_id=new_complaint.id,
            message=f"Your report has been classified as {issue_type} ({severity} severity) "
                    f"and is now under review."
        ))
        db.session.commit()

        return render_template(
            "report_result.html",
            complaint=new_complaint,
            suggested_org_type=suggest_org_type(issue_type)
        )

    return render_template("report_form.html")


@app.route("/citizen/complaint/<int:complaint_id>")
@login_required
def complaint_detail(complaint_id):
    complaint = Complaint.query.get_or_404(complaint_id)
    if current_user.role == "citizen" and complaint.citizen_id != current_user.id:
        abort(403)
    return render_template(
        "complaint_detail.html",
        complaint=complaint,
        suggested_org_type=suggest_org_type(complaint.issue_type),
        stage_timeline=build_stage_timeline(complaint)
    )


def _notify(user_id, complaint_id, message):
    """Small helper — queues an in-app notification row (the bell UI that
    reads these lands on Day 6; the table is written to now)."""
    db.session.add(Notification(user_id=user_id, complaint_id=complaint_id, message=message))


@app.route("/organization/dashboard")
@login_required
def organization_dashboard():
    if current_user.role != "organization":
        flash("That page is only available to organization accounts.", "error")
        return redirect(url_for("dashboard"))

    # Open, unclaimed cases any organization can pick up. Sorted by AI
    # severity (Critical first) so the most urgent work surfaces at the top;
    # ties broken by most-recent so fresh reports lead within a severity band.
    open_complaints = Complaint.query.filter(
        Complaint.assigned_org_id.is_(None),
        Complaint.status.in_(["Reported", "Under Review"]),
    ).all()
    open_complaints.sort(key=lambda c: (SEVERITY_RANK.get(c.severity, 99), -c.id))

    # This organization's own workload.
    my_active = (
        Complaint.query.filter(
            Complaint.assigned_org_id == current_user.id,
            Complaint.status != "Resolved",
        )
        .order_by(Complaint.created_at.desc())
        .all()
    )
    my_resolved = (
        Complaint.query.filter(
            Complaint.assigned_org_id == current_user.id,
            Complaint.status == "Resolved",
        )
        .order_by(Complaint.resolved_at.desc())
        .all()
    )

    return render_template(
        "organization_dashboard.html",
        open_complaints=open_complaints,
        my_active=my_active,
        my_resolved=my_resolved,
    )


@app.route("/organization/claim/<int:complaint_id>", methods=["POST"])
@login_required
def claim_complaint(complaint_id):
    """An organization claims an open case: it becomes Assigned to them and
    the reporting citizen is notified."""
    if current_user.role != "organization":
        flash("Only organization accounts can claim cases.", "error")
        return redirect(url_for("dashboard"))

    complaint = Complaint.query.get_or_404(complaint_id)

    # Guard against two orgs racing to claim the same case.
    if complaint.assigned_org_id is not None:
        flash("That case has already been claimed by another organization.", "error")
        return redirect(url_for("organization_dashboard"))

    org_name = current_user.organization_profile.org_name
    org_type = current_user.organization_profile.org_type

    complaint.assigned_org_id = current_user.id
    complaint.status = "Assigned"
    db.session.add(ComplaintStatusHistory(
        complaint_id=complaint.id, stage="Assigned",
        note=f"{org_name} ({org_type}) claimed this case."
    ))
    _notify(complaint.citizen_id, complaint.id,
            f"{org_name} has claimed your case #{complaint.id} and will begin work.")
    db.session.commit()

    flash(f"You've claimed case #{complaint.id}. It's now assigned to your organization.", "success")
    return redirect(url_for("complaint_detail", complaint_id=complaint.id))


@app.route("/organization/progress/<int:complaint_id>", methods=["POST"])
@login_required
def update_progress(complaint_id):
    """The assigned organization marks work as started (In Progress),
    optionally with a note."""
    if current_user.role != "organization":
        flash("Only organization accounts can update cases.", "error")
        return redirect(url_for("dashboard"))

    complaint = Complaint.query.get_or_404(complaint_id)
    if complaint.assigned_org_id != current_user.id:
        abort(403)  # only the org handling this case may update it

    if complaint.status not in ("Assigned", "In Progress"):
        flash("This case can't be moved to In Progress from its current stage.", "error")
        return redirect(url_for("complaint_detail", complaint_id=complaint.id))

    note = request.form.get("note", "").strip()
    complaint.status = "In Progress"
    db.session.add(ComplaintStatusHistory(
        complaint_id=complaint.id, stage="In Progress",
        note=note or "Work has started on this case."
    ))
    _notify(complaint.citizen_id, complaint.id,
            f"Work has started on your case #{complaint.id}.")
    db.session.commit()

    flash(f"Case #{complaint.id} marked as In Progress.", "success")
    return redirect(url_for("complaint_detail", complaint_id=complaint.id))


@app.route("/organization/resolve/<int:complaint_id>", methods=["POST"])
@login_required
def resolve_complaint(complaint_id):
    """The assigned organization closes the case: an 'after' photo + a
    resolution note are required, then the citizen is notified."""
    if current_user.role != "organization":
        flash("Only organization accounts can resolve cases.", "error")
        return redirect(url_for("dashboard"))

    complaint = Complaint.query.get_or_404(complaint_id)
    if complaint.assigned_org_id != current_user.id:
        abort(403)

    resolution_notes = request.form.get("resolution_notes", "").strip()
    if not resolution_notes:
        flash("Please add a short resolution note describing what was done.", "error")
        return redirect(url_for("complaint_detail", complaint_id=complaint.id))

    # An "after" photo is required — no case is marked Resolved without
    # photographic proof, which is the promise the homepage makes.
    photo_file = request.files.get("after_photo")
    if not photo_file or not photo_file.filename:
        flash("Please attach an 'after' photo as proof before resolving.", "error")
        return redirect(url_for("complaint_detail", complaint_id=complaint.id))

    saved_filename = save_uploaded_photo(photo_file)
    if saved_filename is None:
        flash("The after photo must be a PNG, JPG, or WEBP file under 5MB.", "error")
        return redirect(url_for("complaint_detail", complaint_id=complaint.id))

    complaint.image_after = saved_filename
    complaint.resolution_notes = resolution_notes
    complaint.status = "Resolved"
    complaint.resolved_at = datetime.utcnow()
    db.session.add(ComplaintStatusHistory(
        complaint_id=complaint.id, stage="Resolved", note=resolution_notes
    ))
    _notify(complaint.citizen_id, complaint.id,
            f"Your case #{complaint.id} has been resolved — before/after photos are now on the case page.")
    db.session.commit()

    flash(f"Case #{complaint.id} resolved. The citizen has been notified.", "success")
    return redirect(url_for("complaint_detail", complaint_id=complaint.id))


# =========================================================================
# Notifications (Day 6)
# =========================================================================
@app.route("/notifications")
@login_required
def notifications():
    """The bell icon in the navbar links here. Shows every notification for
    the logged-in user, newest first, with unread ones visually highlighted."""
    all_notifications = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    return render_template("notifications.html", notifications=all_notifications)


@app.route("/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_notification_read(notification_id):
    """Marks a single notification as read, then sends the user on to the
    related case (if any) so clicking a notification feels like a shortcut
    straight to the thing it's about."""
    notification = Notification.query.get_or_404(notification_id)
    if notification.user_id != current_user.id:
        abort(403)  # can't touch someone else's notifications

    notification.is_read = True
    db.session.commit()

    if notification.complaint_id:
        return redirect(url_for("complaint_detail", complaint_id=notification.complaint_id))
    return redirect(url_for("notifications"))


@app.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_all_notifications_read():
    """Bulk 'mark all as read' action shown at the top of the feed page."""
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("notifications"))


if __name__ == "__main__":
    print("✅ Database ready")
    app.run(debug=True, port=5000)
