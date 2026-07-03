# models.py
# Defines every database table in the project as a Python class.
# Flask-SQLAlchemy turns each class into a real SQLite table.

from datetime import datetime
from flask_login import UserMixin
from extensions import db


class User(UserMixin, db.Model):
    """
    One row per person who can log in — covers BOTH citizens and
    organizations. The 'role' column tells us which one they are.
    UserMixin (from Flask-Login) adds the login-session behavior
    we'll wire up on Day 2.
    """
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # "citizen" or "organization"
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # ---- Relationships (let us write things like user.complaints) ----
    organization_profile = db.relationship(
        "OrganizationProfile", backref="user", uselist=False,
        cascade="all, delete-orphan"
    )
    complaints_filed = db.relationship(
        "Complaint", backref="citizen", foreign_keys="Complaint.citizen_id"
    )
    notifications = db.relationship(
        "Notification", backref="user", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<User {self.email} ({self.role})>"


class OrganizationProfile(db.Model):
    """
    Extra profile info that ONLY exists for users with role='organization'.
    Kept as a separate table (instead of cramming these columns onto User)
    so the User table stays clean and applies equally to citizens too.
    """
    __tablename__ = "organization_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    org_name = db.Column(db.String(150), nullable=False)
    org_type = db.Column(db.String(30), nullable=False)  # "Government" or "Independent NGO"
    description = db.Column(db.Text)
    area_covered = db.Column(db.String(150))

    def __repr__(self):
        return f"<OrganizationProfile {self.org_name} ({self.org_type})>"


class Complaint(db.Model):
    """
    One row per water-issue report submitted by a citizen.
    issue_type and severity are filled in automatically by the AI
    classifier (built on Day 3) — they start empty when a report is
    first created.
    """
    __tablename__ = "complaints"

    id = db.Column(db.Integer, primary_key=True)
    citizen_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    description = db.Column(db.Text, nullable=False)
    issue_type = db.Column(db.String(50))     # set by AI
    severity = db.Column(db.String(20))       # set by AI

    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    location_text = db.Column(db.String(255))

    image_before = db.Column(db.String(255))  # filename of citizen's photo
    image_after = db.Column(db.String(255))   # filename of org's "resolved" photo
    resolution_notes = db.Column(db.Text)

    # One of: Reported, Under Review, Assigned, In Progress, Resolved
    status = db.Column(db.String(30), default="Reported")

    assigned_org_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)

    # ---- Relationships ----
    status_history = db.relationship(
        "ComplaintStatusHistory", backref="complaint",
        cascade="all, delete-orphan", order_by="ComplaintStatusHistory.timestamp"
    )
    assigned_org = db.relationship("User", foreign_keys=[assigned_org_id])

    def __repr__(self):
        return f"<Complaint #{self.id} - {self.issue_type or 'Unclassified'} ({self.status})>"


class ComplaintStatusHistory(db.Model):
    """
    A timeline entry every time a complaint moves to a new stage.
    This is what powers the Amazon-delivery-style tracker: each row
    is one step the citizen can click on to see what happened and when.
    """
    __tablename__ = "complaint_status_history"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(db.Integer, db.ForeignKey("complaints.id"), nullable=False)
    stage = db.Column(db.String(30), nullable=False)
    note = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<StatusHistory complaint={self.complaint_id} stage={self.stage}>"


class Notification(db.Model):
    """
    In-app alerts. A new row is created here whenever something a user
    cares about happens (their complaint moved stages, got assigned, etc).
    """
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    complaint_id = db.Column(db.Integer, db.ForeignKey("complaints.id"))
    message = db.Column(db.String(255), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Notification to user={self.user_id}: {self.message}>"
