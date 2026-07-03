# test_day3.py
# End-to-end check: citizen logs in, submits a report with a real test
# image and a map location, AI classifies it, and it shows up correctly
# on the dashboard and detail page.

import io
from PIL import Image as PILImage
from app import app, db, AI_MODELS_LOADED
from models import User, Complaint, ComplaintStatusHistory, Notification

with app.app_context():
    db.drop_all()
    db.create_all()

client = app.test_client()


def check(label, condition):
    status = "✅ PASS" if condition else "❌ FAIL"
    print(f"{status} — {label}")
    return condition


print("=" * 60)
print("DAY 3 — AI CLASSIFICATION & COMPLAINT SUBMISSION CHECK")
print("=" * 60)

check("AI models loaded successfully at startup", AI_MODELS_LOADED)

# ---- Register + login a citizen ----
client.post("/register/citizen", data={
    "name": "Izhan Shaikh", "email": "izhan@example.com",
    "password": "testpass123", "confirm_password": "testpass123"
})
client.post("/login", data={"email": "izhan@example.com", "password": "testpass123"})

# ---- Build a tiny in-memory fake JPEG to simulate a photo upload ----
fake_image = io.BytesIO()
PILImage.new("RGB", (50, 50), color=(120, 90, 40)).save(fake_image, format="JPEG")
fake_image.seek(0)

# ---- Submit a CRITICAL-leaning report with a photo + map coordinates ----
r = client.post("/citizen/report", data={
    "description": "Sewage water is mixing into our drinking water tank, very bad smell, children fell sick",
    "location_text": "Near Ganesh Mandir, Sawantwadi",
    "latitude": "15.9046",
    "longitude": "73.8033",
    "photo": (fake_image, "test_photo.jpg"),
}, content_type="multipart/form-data", follow_redirects=True)

check("Report submission returns 200 OK", r.status_code == 200)
check("Result page shows an AI-assigned issue type", b"tag-type" in r.data)
check("Result page shows Critical severity for a sewage report",
      b"Critical" in r.data)
check("Result page shows the org-type hint", b"typically handled by" in r.data)

with app.app_context():
    complaint = Complaint.query.first()
    check("Complaint was saved to the database", complaint is not None)
    check("Issue type was set by AI (not blank)", bool(complaint.issue_type))
    check("Severity was set by AI (not blank)", bool(complaint.severity))
    check("Severity correctly identified as Critical for sewage+illness report",
          complaint.severity == "Critical")
    check("Latitude/longitude were saved correctly",
          abs(complaint.latitude - 15.9046) < 0.001)
    check("Status was set to 'Under Review' after AI ran",
          complaint.status == "Under Review")
    check("Photo was saved with a filename", bool(complaint.image_before))

    history = ComplaintStatusHistory.query.filter_by(complaint_id=complaint.id).all()
    check("Two status history entries created (Reported, Under Review)",
          len(history) == 2)

    notif = Notification.query.filter_by(user_id=complaint.citizen_id).first()
    check("A notification was created for the citizen", notif is not None)

# ---- Try submitting WITHOUT a location (should be rejected) ----
r = client.post("/citizen/report", data={
    "description": "Test report with no location",
    "location_text": "",
    "latitude": "",
    "longitude": "",
}, follow_redirects=True)
check("Submission without a map location is rejected",
      b"select a location on the map" in r.data)

# ---- Try submitting an invalid file type (should be rejected) ----
fake_txt = io.BytesIO(b"not an image")
r = client.post("/citizen/report", data={
    "description": "Test report with bad file type",
    "location_text": "Test Area",
    "latitude": "15.9",
    "longitude": "73.8",
    "photo": (fake_txt, "not_an_image.txt"),
}, content_type="multipart/form-data", follow_redirects=True)
check("Invalid file type (.txt) for photo is rejected",
      b"must be a PNG, JPG" in r.data)

# ---- Dashboard should now list the one valid complaint ----
r = client.get("/citizen/dashboard")
check("Dashboard shows the submitted complaint", b"Sewage water is mixing" in r.data)

# ---- Complaint detail page should load correctly ----
with app.app_context():
    complaint = Complaint.query.first()
r = client.get(f"/citizen/complaint/{complaint.id}")
check("Complaint detail page loads (200 OK)", r.status_code == 200)
check("Detail page shows the uploaded photo", b"/static/uploads/" in r.data)
check("Detail page shows status timeline entries", b"Reported" in r.data and b"AI classified" in r.data)

# ---- A second citizen should NOT be able to view someone else's complaint ----
client.get("/logout")
client.post("/register/citizen", data={
    "name": "Other Citizen", "email": "other@example.com",
    "password": "otherpass123", "confirm_password": "otherpass123"
})
client.post("/login", data={"email": "other@example.com", "password": "otherpass123"})
r = client.get(f"/citizen/complaint/{complaint.id}")
check("Other citizens are blocked (403) from viewing someone else's complaint",
      r.status_code == 403)

print("=" * 60)
print("DAY 3 CHECK COMPLETE")
print("=" * 60)
