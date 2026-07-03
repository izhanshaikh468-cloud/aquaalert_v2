# test_day6.py
# Day 6 — Notifications bell + feed.
# Verifies: notifications created by existing flows (report submitted, case
# claimed, moved to In Progress, resolved) show up in the feed; the navbar
# badge shows the correct unread count; marking a single notification read
# (and redirecting to its case) and marking all as read both work; and a
# user cannot read or mark another user's notifications (access control).

import io
from PIL import Image as PILImage
from app import app, db
from models import User, OrganizationProfile, Complaint, ComplaintStatusHistory, Notification
from werkzeug.security import generate_password_hash

with app.app_context():
    db.drop_all()
    db.create_all()

client = app.test_client()


def check(label, condition):
    status = "✅ PASS" if condition else "❌ FAIL"
    print(f"{status} — {label}")
    return condition


print("=" * 60)
print("DAY 6 — NOTIFICATIONS BELL & FEED CHECK")
print("=" * 60)

# ---------------------------------------------------------------------------
# Seed: a citizen, an organization, and a case that will move through the
# whole lifecycle so several notifications get queued for the citizen.
# ---------------------------------------------------------------------------
with app.app_context():
    citizen = User(name="Izhan Shaikh", email="izhan@example.com",
                   password_hash=generate_password_hash("pass123"), role="citizen")
    other_citizen = User(name="Other Citizen", email="other@example.com",
                         password_hash=generate_password_hash("pass123"), role="citizen")
    org_user = User(name="Gov Contact", email="watercity@example.com",
                    password_hash=generate_password_hash("pass123"), role="organization")
    db.session.add_all([citizen, other_citizen, org_user])
    db.session.commit()

    db.session.add(OrganizationProfile(user_id=org_user.id, org_name="City Water Board",
                                       org_type="Government", area_covered="Sawantwadi"))
    db.session.commit()

    citizen_id = citizen.id
    other_citizen_id = other_citizen.id

    complaint = Complaint(citizen_id=citizen_id, description="Sewage mixing near the temple",
                          issue_type="Sewage Mixing", severity="Critical",
                          latitude=15.9, longitude=73.8, location_text="Sawantwadi",
                          status="Under Review")
    db.session.add(complaint)
    db.session.commit()
    db.session.add(ComplaintStatusHistory(complaint_id=complaint.id, stage="Reported",
                                          note="Citizen submitted the report."))
    db.session.commit()
    complaint_id = complaint.id

    # A notification not tied to any complaint, to check the "Mark Read"
    # (rather than "View Case") fallback link text.
    db.session.add(Notification(user_id=citizen_id, complaint_id=None,
                                message="Welcome to AquaAlert."))
    db.session.commit()

# ---------------------------------------------------------------------------
# 1. Claiming, progressing, and resolving the case queues three more
#    notifications for the citizen (on top of the welcome one seeded above).
# ---------------------------------------------------------------------------
client.post("/login", data={"email": "watercity@example.com", "password": "pass123"})
client.post(f"/organization/claim/{complaint_id}", follow_redirects=True)
client.post(f"/organization/progress/{complaint_id}",
            data={"note": "Team dispatched."}, follow_redirects=True)

after_img = io.BytesIO()
PILImage.new("RGB", (80, 80), color=(80, 160, 130)).save(after_img, format="JPEG")
after_img.seek(0)
client.post(f"/organization/resolve/{complaint_id}", data={
    "resolution_notes": "Line sealed and re-tested clean.",
    "after_photo": (after_img, "after.jpg"),
}, content_type="multipart/form-data", follow_redirects=True)

with app.app_context():
    unread_count = Notification.query.filter_by(user_id=citizen_id, is_read=False).count()
    check("Citizen has 4 unread notifications (welcome + claim + progress + resolve)",
          unread_count == 4)

client.get("/logout")

# ---------------------------------------------------------------------------
# 2. The navbar badge shows the correct unread count for the citizen.
# ---------------------------------------------------------------------------
client.post("/login", data={"email": "izhan@example.com", "password": "pass123"})
r = client.get("/")
check("Homepage navbar shows the unread badge with count 4",
      b'class="nav-bell-badge">4<' in r.data)

# ---------------------------------------------------------------------------
# 3. The notifications feed page lists every notification, newest first,
#    with unread ones visually flagged.
# ---------------------------------------------------------------------------
r = client.get("/notifications")
check("Notifications feed loads (200 OK)", r.status_code == 200)
check("Feed shows the claim notification", b"has claimed your case" in r.data)
check("Feed shows the progress notification", b"Work has started" in r.data)
check("Feed shows the resolve notification", b"has been resolved" in r.data)
check("Feed shows the welcome notification", b"Welcome to AquaAlert." in r.data)
check("Feed has 4 unread notif-item rows", r.data.count(b"notif-item is-unread") == 4)
check("Feed shows a 'Mark All As Read' button", b"Mark All As Read" in r.data)

# ---------------------------------------------------------------------------
# 4. Marking a single (complaint-linked) notification as read redirects
#    straight to that case, and flips its is_read flag — without touching
#    the others.
# ---------------------------------------------------------------------------
with app.app_context():
    claim_notif = Notification.query.filter_by(user_id=citizen_id).filter(
        Notification.message.like("%claimed%")).first()
    claim_notif_id = claim_notif.id

r = client.post(f"/notifications/{claim_notif_id}/read", follow_redirects=True)
check("Marking a case-linked notification read redirects to the case detail page",
      r.request.path == f"/citizen/complaint/{complaint_id}")
with app.app_context():
    check("That notification is now marked read",
          Notification.query.get(claim_notif_id).is_read is True)
    remaining_unread = Notification.query.filter_by(user_id=citizen_id, is_read=False).count()
    check("Exactly 3 notifications remain unread", remaining_unread == 3)

# ---------------------------------------------------------------------------
# 5. Marking a notification with no linked complaint just returns to the feed.
# ---------------------------------------------------------------------------
with app.app_context():
    welcome_notif = Notification.query.filter_by(user_id=citizen_id).filter(
        Notification.message.like("%Welcome%")).first()
    welcome_notif_id = welcome_notif.id

r = client.post(f"/notifications/{welcome_notif_id}/read", follow_redirects=True)
check("Marking a non-case notification read succeeds and lands back on the feed",
      r.status_code == 200 and b"Your case updates." in r.data)

# ---------------------------------------------------------------------------
# 6. Mark-all-as-read clears every remaining unread notification.
# ---------------------------------------------------------------------------
r = client.post("/notifications/read-all", follow_redirects=True)
check("Mark-all-as-read confirms with a flash", b"All notifications marked as read" in r.data)
with app.app_context():
    check("Zero unread notifications remain",
          Notification.query.filter_by(user_id=citizen_id, is_read=False).count() == 0)

r = client.get("/")
check("Navbar badge disappears once everything is read",
      b"nav-bell-badge" not in r.data)

# ---------------------------------------------------------------------------
# 7. Access control: a user can't read or mark another user's notification.
# ---------------------------------------------------------------------------
with app.app_context():
    stray_notif = Notification(user_id=other_citizen_id, complaint_id=None,
                               message="This belongs to someone else.")
    db.session.add(stray_notif)
    db.session.commit()
    stray_notif_id = stray_notif.id

r = client.post(f"/notifications/{stray_notif_id}/read")
check("Trying to mark another user's notification read is refused (403)",
      r.status_code == 403)

# ---------------------------------------------------------------------------
# 8. Access control: notifications require login.
# ---------------------------------------------------------------------------
client.get("/logout")
r = client.get("/notifications", follow_redirects=True)
check("Anonymous visitors are redirected to log in before viewing notifications",
      b"log in" in r.data.lower())

print("=" * 60)
print("DAY 6 CHECK COMPLETE")
print("=" * 60)
