# test_day4.py
# Day 5 (org claiming/updating) doesn't exist yet, so this test manually
# creates complaints at each of the 5 stages directly in the database to
# verify the Day 4 tracker renders correctly for every possible state.

import io
from datetime import datetime
from PIL import Image as PILImage
from app import app, db, build_stage_timeline, STAGE_ORDER
from models import User, OrganizationProfile, Complaint, ComplaintStatusHistory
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
print("DAY 4 — STAGE TRACKER CHECK")
print("=" * 60)

with app.app_context():
    citizen = User(name="Izhan Shaikh", email="izhan@example.com",
                    password_hash=generate_password_hash("pass123"), role="citizen")
    db.session.add(citizen)

    org_user = User(name="Org Contact", email="jalseva@example.com",
                     password_hash=generate_password_hash("pass123"), role="organization")
    db.session.add(org_user)
    db.session.commit()

    org_profile = OrganizationProfile(
        user_id=org_user.id, org_name="Jal Seva Foundation",
        org_type="Independent NGO", area_covered="Sawantwadi"
    )
    db.session.add(org_profile)
    db.session.commit()

    # ---- Complaint 1: freshly reported, only AI has run (Under Review) ----
    c1 = Complaint(
        citizen_id=citizen.id, description="Leaking pipe near the market",
        issue_type="Leakage", severity="Low",
        latitude=15.9, longitude=73.8, status="Under Review"
    )
    db.session.add(c1)
    db.session.commit()
    db.session.add(ComplaintStatusHistory(complaint_id=c1.id, stage="Reported", note="Citizen submitted the report."))
    db.session.add(ComplaintStatusHistory(complaint_id=c1.id, stage="Under Review", note="AI classified this as Leakage / Low severity."))
    db.session.commit()
    c1_id = c1.id

    # ---- Complaint 2: assigned to an organization ----
    c2 = Complaint(
        citizen_id=citizen.id, description="Sewage mixing into drinking water",
        issue_type="Sewage Mixing", severity="Critical",
        latitude=15.9, longitude=73.8, status="Assigned", assigned_org_id=org_user.id
    )
    db.session.add(c2)
    db.session.commit()
    db.session.add(ComplaintStatusHistory(complaint_id=c2.id, stage="Reported", note="Citizen submitted the report."))
    db.session.add(ComplaintStatusHistory(complaint_id=c2.id, stage="Under Review", note="AI classified this as Sewage Mixing / Critical severity."))
    db.session.add(ComplaintStatusHistory(complaint_id=c2.id, stage="Assigned", note="Jal Seva Foundation claimed this case."))
    db.session.commit()
    c2_id = c2.id

    # ---- Complaint 3: fully resolved with before/after photos ----
    fake_before = io.BytesIO()
    PILImage.new("RGB", (60, 60), color=(120, 90, 40)).save(fake_before, format="JPEG")
    fake_after = io.BytesIO()
    PILImage.new("RGB", (60, 60), color=(80, 160, 130)).save(fake_after, format="JPEG")

    from app import save_uploaded_photo
    from werkzeug.datastructures import FileStorage
    with app.test_request_context():
        before_name = save_uploaded_photo(FileStorage(fake_before, filename="before.jpg"))
        after_name = save_uploaded_photo(FileStorage(fake_after, filename="after.jpg"))

    c3 = Complaint(
        citizen_id=citizen.id, description="Contaminated water in community tank",
        issue_type="Contamination", severity="High",
        latitude=15.9, longitude=73.8, status="Resolved",
        assigned_org_id=org_user.id,
        image_before=before_name, image_after=after_name,
        resolution_notes="Tank cleaned and disinfected on site.",
        resolved_at=datetime.utcnow()
    )
    db.session.add(c3)
    db.session.commit()
    for stage, note in [
        ("Reported", "Citizen submitted the report."),
        ("Under Review", "AI classified this as Contamination / High severity."),
        ("Assigned", "Jal Seva Foundation claimed this case."),
        ("In Progress", "Team dispatched to inspect the tank."),
        ("Resolved", "Tank cleaned and disinfected on site."),
    ]:
        db.session.add(ComplaintStatusHistory(complaint_id=c3.id, stage=stage, note=note))
    db.session.commit()
    c3_id = c3.id

# ---- Unit test the timeline builder directly (no HTTP needed) ----
with app.app_context():
    c1_fresh = Complaint.query.get(c1_id)
    timeline1 = build_stage_timeline(c1_fresh)
    check("STAGE_ORDER has exactly 5 stages", len(STAGE_ORDER) == 5)
    check("Complaint 1 (Under Review): 'Reported' marked complete",
          timeline1[0]["is_complete"] is True)
    check("Complaint 1 (Under Review): 'Under Review' marked current",
          timeline1[1]["is_current"] is True)
    check("Complaint 1 (Under Review): 'Assigned' marked upcoming",
          timeline1[2]["is_upcoming"] is True)
    check("Complaint 1: upcoming stages have no history entry",
          timeline1[2]["entry"] is None)

    c3_fresh = Complaint.query.get(c3_id)
    timeline3 = build_stage_timeline(c3_fresh)
    check("Complaint 3 (Resolved): ALL stages marked complete",
          all(s["is_complete"] or s["is_current"] for s in timeline3[:4]) and timeline3[4]["is_current"])
    check("Complaint 3: 'Resolved' stage has a matching history entry",
          timeline3[4]["entry"] is not None)
    check("Complaint 3: 'Resolved' entry note matches what was logged",
          "cleaned and disinfected" in timeline3[4]["entry"].note)

# ---- Login and check each complaint's detail page renders correctly ----
client.post("/login", data={"email": "izhan@example.com", "password": "pass123"})

r = client.get(f"/citizen/complaint/{c1_id}")
check("Complaint 1 detail page loads (200 OK)", r.status_code == 200)
check("Tracker shows 5 numbered/checked nodes", r.data.count(b"tracker-node-wrap") == 5)
check("Page shows 'not yet claimed' note (no org assigned)", b"not yet claimed" in r.data)
check("Page does NOT show a before/after comparison (no photos on this one)",
      b"compare-grid" not in r.data)

r = client.get(f"/citizen/complaint/{c2_id}")
check("Complaint 2 detail page loads (200 OK)", r.status_code == 200)
check("Assigned organization name is shown", b"Jal Seva Foundation" in r.data)
check("Organization type is shown", b"Independent NGO" in r.data)

r = client.get(f"/citizen/complaint/{c3_id}")
check("Complaint 3 (Resolved) detail page loads (200 OK)", r.status_code == 200)
check("Before/after comparison grid is rendered", b"compare-grid" in r.data)
check("Both 'Before' and 'After' tags are shown", b">Before<" in r.data and b">After<" in r.data)
check("Resolution note is displayed", b"cleaned and disinfected" in r.data)
check("Both uploaded images are referenced in the page", r.data.count(b"/static/uploads/") == 2)

# ---- Access control still holds from Day 3 ----
client.get("/logout")
client.post("/register/citizen", data={"name": "Other Person", "email": "other@example.com",
                                        "password": "pass123", "confirm_password": "pass123"})
client.post("/login", data={"email": "other@example.com", "password": "pass123"})
r = client.get(f"/citizen/complaint/{c1_id}")
check("A different citizen is still blocked (403) from viewing someone else's case",
      r.status_code == 403)

print("=" * 60)
print("DAY 4 CHECK COMPLETE")
print("=" * 60)
