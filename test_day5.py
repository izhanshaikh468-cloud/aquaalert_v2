# test_day5.py
# Day 5 — Organization dashboard + case lifecycle actions.
# Verifies: the severity-sorted open queue, claiming a case, marking it
# In Progress, resolving it (with required after-photo + note), the
# notifications/history written at each step, and the access-control rules
# (citizens can't claim; a non-assigned org can't update someone else's case).

import io
from PIL import Image as PILImage
from app import app, db, SEVERITY_RANK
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
print("DAY 5 — ORGANIZATION DASHBOARD & CASE LIFECYCLE CHECK")
print("=" * 60)

# ---------------------------------------------------------------------------
# Seed data directly in the DB (no dependence on the AI model at submit time).
# ---------------------------------------------------------------------------
CRIT_DESC = "Sewage mixing into the main drinking water line"
MED_DESC = "Water supply has been shut off for three days"
LOW_DESC = "Minor leak from a roadside pipe"

with app.app_context():
    citizen = User(name="Izhan Shaikh", email="izhan@example.com",
                   password_hash=generate_password_hash("pass123"), role="citizen")
    org1_user = User(name="Gov Contact", email="watercity@example.com",
                     password_hash=generate_password_hash("pass123"), role="organization")
    org2_user = User(name="NGO Contact", email="jalseva@example.com",
                     password_hash=generate_password_hash("pass123"), role="organization")
    db.session.add_all([citizen, org1_user, org2_user])
    db.session.commit()

    db.session.add(OrganizationProfile(user_id=org1_user.id, org_name="City Water Board",
                                       org_type="Government", area_covered="Sawantwadi"))
    db.session.add(OrganizationProfile(user_id=org2_user.id, org_name="Jal Seva Foundation",
                                       org_type="Independent NGO", area_covered="Sawantwadi"))
    db.session.commit()

    citizen_id = citizen.id
    org1_id = org1_user.id
    org2_id = org2_user.id

    def make_complaint(desc, issue, sev, status):
        c = Complaint(citizen_id=citizen_id, description=desc, issue_type=issue,
                      severity=sev, latitude=15.9, longitude=73.8,
                      location_text="Sawantwadi", status=status)
        db.session.add(c)
        db.session.commit()
        db.session.add(ComplaintStatusHistory(complaint_id=c.id, stage="Reported",
                                              note="Citizen submitted the report."))
        db.session.add(ComplaintStatusHistory(complaint_id=c.id, stage="Under Review",
                                              note=f"AI classified this as {issue} / {sev} severity."))
        db.session.commit()
        return c.id

    c_low = make_complaint(LOW_DESC, "Leakage", "Low", "Under Review")
    c_crit = make_complaint(CRIT_DESC, "Sewage Mixing", "Critical", "Under Review")
    c_med = make_complaint(MED_DESC, "Supply Shortage", "Medium", "Reported")

# ---------------------------------------------------------------------------
# 1. Organization dashboard loads and shows the org identity + open queue.
# ---------------------------------------------------------------------------
client.post("/login", data={"email": "watercity@example.com", "password": "pass123"})
r = client.get("/organization/dashboard")
check("Org dashboard loads (200 OK)", r.status_code == 200)
check("Dashboard shows the organization's name", b"city water board" in r.data.lower())
check("Dashboard shows the org type badge (Government)", b"Government" in r.data)
check("All three open cases appear in the queue",
      r.data.count(b'class="queue-item') >= 3)

# ---------------------------------------------------------------------------
# 2. Open queue is sorted by AI severity — Critical first, then Medium, Low.
# ---------------------------------------------------------------------------
pos_crit = r.data.find(CRIT_DESC.encode())
pos_med = r.data.find(MED_DESC.encode())
pos_low = r.data.find(LOW_DESC.encode())
check("SEVERITY_RANK orders Critical < Medium < Low",
      SEVERITY_RANK["Critical"] < SEVERITY_RANK["Medium"] < SEVERITY_RANK["Low"])
check("Critical case is listed before the Medium case", 0 <= pos_crit < pos_med)
check("Medium case is listed before the Low case", 0 <= pos_med < pos_low)

# ---------------------------------------------------------------------------
# 3. Claiming a case.
# ---------------------------------------------------------------------------
r = client.post(f"/organization/claim/{c_crit}", follow_redirects=True)
check("Claim succeeds and confirms with a flash", b"claimed case" in r.data)
with app.app_context():
    c = Complaint.query.get(c_crit)
    check("Claimed case is now Assigned", c.status == "Assigned")
    check("Claimed case is assigned to the claiming org", c.assigned_org_id == org1_id)
    hist = [h.stage for h in ComplaintStatusHistory.query.filter_by(complaint_id=c_crit).all()]
    check("An 'Assigned' history entry was written", "Assigned" in hist)
    notif = Notification.query.filter_by(user_id=citizen_id).filter(
        Notification.message.like("%claimed%")).first()
    check("Citizen was notified of the claim", notif is not None)

# Claimed case should drop out of the open queue.
r = client.get("/organization/dashboard")
check("Claimed case leaves the open queue",
      r.data.find(CRIT_DESC.encode(), r.data.find(b"Open Case Queue"),
                  r.data.find(b"Your Active Cases")) == -1)
check("Claimed case appears under 'Your Active Cases'", CRIT_DESC.encode() in r.data)

# ---------------------------------------------------------------------------
# 4. A second org cannot claim an already-claimed case, nor update it.
# ---------------------------------------------------------------------------
client.get("/logout")
client.post("/login", data={"email": "jalseva@example.com", "password": "pass123"})
r = client.post(f"/organization/claim/{c_crit}", follow_redirects=True)
check("A second org is refused an already-claimed case", b"already been claimed" in r.data)
with app.app_context():
    check("Ownership did not change after the refused claim",
          Complaint.query.get(c_crit).assigned_org_id == org1_id)

r = client.post(f"/organization/progress/{c_crit}", data={"note": "hijack"})
check("A non-assigned org gets 403 trying to update someone else's case",
      r.status_code == 403)

# ---------------------------------------------------------------------------
# 5. Assigned org moves the case to In Progress, then Resolved.
# ---------------------------------------------------------------------------
client.get("/logout")
client.post("/login", data={"email": "watercity@example.com", "password": "pass123"})

r = client.post(f"/organization/progress/{c_crit}",
                data={"note": "Team dispatched to inspect the line."}, follow_redirects=True)
check("Marking In Progress succeeds", b"In Progress" in r.data)
with app.app_context():
    c = Complaint.query.get(c_crit)
    check("Case status is now In Progress", c.status == "In Progress")
    hist = [h.stage for h in ComplaintStatusHistory.query.filter_by(complaint_id=c_crit).all()]
    check("An 'In Progress' history entry was written", "In Progress" in hist)

# Resolve requires a resolution note...
r = client.post(f"/organization/resolve/{c_crit}", data={"resolution_notes": ""},
                follow_redirects=True)
check("Resolving without a note is rejected", b"resolution note" in r.data)
with app.app_context():
    check("Case stays In Progress after the rejected resolve",
          Complaint.query.get(c_crit).status == "In Progress")

# ...and an after-photo.
r = client.post(f"/organization/resolve/{c_crit}",
                data={"resolution_notes": "Line sealed and flushed."}, follow_redirects=True)
check("Resolving without an after-photo is rejected", b"photo as proof" in r.data)

# Now resolve properly with a real image + note.
after_img = io.BytesIO()
PILImage.new("RGB", (80, 80), color=(80, 160, 130)).save(after_img, format="JPEG")
after_img.seek(0)
r = client.post(f"/organization/resolve/{c_crit}", data={
    "resolution_notes": "Contaminated line sealed, flushed, and re-tested clean.",
    "after_photo": (after_img, "after.jpg"),
}, content_type="multipart/form-data", follow_redirects=True)
check("Resolve with note + after-photo succeeds", r.status_code == 200)
with app.app_context():
    c = Complaint.query.get(c_crit)
    check("Case status is now Resolved", c.status == "Resolved")
    check("An after-photo filename was saved", bool(c.image_after))
    check("Resolution notes were saved", "re-tested clean" in (c.resolution_notes or ""))
    check("resolved_at timestamp was set", c.resolved_at is not None)
    hist = [h.stage for h in ComplaintStatusHistory.query.filter_by(complaint_id=c_crit).all()]
    check("A 'Resolved' history entry was written", "Resolved" in hist)
    notif = Notification.query.filter_by(user_id=citizen_id).filter(
        Notification.message.like("%resolved%")).first()
    check("Citizen was notified of the resolution", notif is not None)

# ---------------------------------------------------------------------------
# 6. Case detail action panel is role/stage-aware for organizations.
# ---------------------------------------------------------------------------
r = client.get(f"/citizen/complaint/{c_low}")   # unclaimed, org logged in
check("Org sees a 'Claim this case' action on an unclaimed case",
      b"Claim this case" in r.data)
r = client.get(f"/citizen/complaint/{c_crit}")   # resolved, owned by this org
check("Org sees a resolved/closed panel on its own resolved case",
      b"This case is closed." in r.data)

# ---------------------------------------------------------------------------
# 7. Citizens cannot claim cases (role guard).
# ---------------------------------------------------------------------------
client.get("/logout")
client.post("/login", data={"email": "izhan@example.com", "password": "pass123"})
r = client.post(f"/organization/claim/{c_low}", follow_redirects=True)
check("A citizen is blocked from claiming a case", b"Only organization accounts" in r.data)
with app.app_context():
    check("The case stayed unclaimed after the citizen attempt",
          Complaint.query.get(c_low).assigned_org_id is None)

print("=" * 60)
print("DAY 5 CHECK COMPLETE")
print("=" * 60)
