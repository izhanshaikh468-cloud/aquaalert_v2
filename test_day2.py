# test_day2.py
# End-to-end check of registration, login, password hashing, and
# role-based dashboard redirects. Run this anytime to confirm auth works.

from app import app, db
from models import User, OrganizationProfile

with app.app_context():
    db.drop_all()
    db.create_all()

client = app.test_client()


def check(label, condition):
    status = "✅ PASS" if condition else "❌ FAIL"
    print(f"{status} — {label}")
    return condition


print("=" * 60)
print("DAY 2 AUTHENTICATION CHECK")
print("=" * 60)

# ---- 1. Citizen registration ----
r = client.post("/register/citizen", data={
    "name": "Izhan Shaikh",
    "email": "izhan@example.com",
    "password": "testpass123",
    "confirm_password": "testpass123"
}, follow_redirects=True)
check("Citizen registration succeeds (200 OK)", r.status_code == 200)

with app.app_context():
    citizen = User.query.filter_by(email="izhan@example.com").first()
    check("Citizen exists in database", citizen is not None)
    check("Citizen role is 'citizen'", citizen.role == "citizen")
    check("Password is hashed, not stored as plain text",
          citizen.password_hash != "testpass123")

# ---- 2. Duplicate email should be rejected ----
r = client.post("/register/citizen", data={
    "name": "Someone Else",
    "email": "izhan@example.com",
    "password": "anotherpass",
    "confirm_password": "anotherpass"
}, follow_redirects=True)
with app.app_context():
    count = User.query.filter_by(email="izhan@example.com").count()
    check("Duplicate email is NOT allowed to create a second account", count == 1)

# ---- 3. Mismatched passwords should be rejected ----
r = client.post("/register/citizen", data={
    "name": "Bad Match",
    "email": "badmatch@example.com",
    "password": "abc123",
    "confirm_password": "different123"
}, follow_redirects=True)
with app.app_context():
    exists = User.query.filter_by(email="badmatch@example.com").first()
    check("Mismatched confirm-password is rejected", exists is None)

# ---- 4. Organization registration ----
r = client.post("/register/organization", data={
    "name": "Org Contact Person",
    "email": "jalseva@example.com",
    "password": "orgpass123",
    "confirm_password": "orgpass123",
    "org_name": "Jal Seva Foundation",
    "org_type": "Independent NGO",
    "area_covered": "Sawantwadi, Maharashtra",
    "description": "Community-driven clean water initiative"
}, follow_redirects=True)
check("Organization registration succeeds (200 OK)", r.status_code == 200)

with app.app_context():
    org_user = User.query.filter_by(email="jalseva@example.com").first()
    check("Organization user exists", org_user is not None)
    check("Organization role is 'organization'", org_user.role == "organization")
    profile = OrganizationProfile.query.filter_by(user_id=org_user.id).first()
    check("Organization profile was created and linked", profile is not None)
    check("Organization type stored correctly", profile.org_type == "Independent NGO")

# ---- 5. Login with wrong password should fail ----
r = client.post("/login", data={
    "email": "izhan@example.com",
    "password": "wrongpassword"
}, follow_redirects=True)
check("Wrong password is rejected", b"Invalid email or password" in r.data)

# ---- 6. Login with correct credentials (citizen) ----
r = client.post("/login", data={
    "email": "izhan@example.com",
    "password": "testpass123"
}, follow_redirects=True)
check("Citizen login succeeds", b"Welcome back" in r.data or r.status_code == 200)
check("Citizen is redirected to the citizen dashboard URL",
      r.request.path == "/citizen/dashboard")

# ---- 7. Citizen should NOT be able to access org dashboard ----
r = client.get("/organization/dashboard", follow_redirects=True)
check("Citizen blocked from organization dashboard",
      b"only available to organization accounts" in r.data)

# ---- 8. Logout ----
r = client.get("/logout", follow_redirects=True)
check("Logout succeeds", b"logged out" in r.data.lower())

# ---- 9. Dashboard should be unreachable while logged out ----
r = client.get("/dashboard", follow_redirects=True)
check("Logged-out user is redirected away from /dashboard (to login)",
      b"log in" in r.data.lower())

# ---- 10. Login as organization and confirm correct redirect ----
r = client.post("/login", data={
    "email": "jalseva@example.com",
    "password": "orgpass123"
}, follow_redirects=True)
check("Organization login redirects to organization dashboard",
      b"jal seva foundation" in r.data.lower())

# ---- 11. Organization should NOT be able to access citizen dashboard ----
r = client.get("/citizen/dashboard", follow_redirects=True)
check("Organization blocked from citizen dashboard",
      b"only available to citizen accounts" in r.data)

print("=" * 60)
print("DAY 2 CHECK COMPLETE")
print("=" * 60)
