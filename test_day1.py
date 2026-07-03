# test_day1.py
# A quick end-to-end check: create a citizen, an organization, a complaint,
# a status history entry, and a notification — then read them all back
# through the relationships. If this prints correctly, Day 1 is solid.

from app import app, db
from models import User, OrganizationProfile, Complaint, ComplaintStatusHistory, Notification
from werkzeug.security import generate_password_hash

with app.app_context():
    # Clean slate for this test run
    db.drop_all()
    db.create_all()

    # ---- Create a citizen ----
    citizen = User(
        name="Izhan Shaikh",
        email="izhan@example.com",
        password_hash=generate_password_hash("testpass123"),
        role="citizen"
    )
    db.session.add(citizen)

    # ---- Create an organization user + its profile ----
    org_user = User(
        name="Jal Seva NGO Account",
        email="jalseva@example.com",
        password_hash=generate_password_hash("orgpass123"),
        role="organization"
    )
    db.session.add(org_user)
    db.session.commit()  # commit so org_user.id exists before linking the profile

    org_profile = OrganizationProfile(
        user_id=org_user.id,
        org_name="Jal Seva Foundation",
        org_type="Independent NGO",
        description="Community-driven clean water initiative",
        area_covered="Sawantwadi, Maharashtra"
    )
    db.session.add(org_profile)

    # ---- Create a complaint filed by the citizen ----
    complaint = Complaint(
        citizen_id=citizen.id,
        description="Sewage water is mixing into our drinking water supply",
        issue_type="Sewage Mixing",   # normally set by the AI model (Day 3)
        severity="Critical",
        latitude=15.9046,
        longitude=73.8033,
        location_text="Near Ganesh Mandir, Sawantwadi",
        status="Assigned",
        assigned_org_id=org_user.id
    )
    db.session.add(complaint)
    db.session.commit()

    # ---- Add stage history entries ----
    stages = [
        ("Reported", "Citizen submitted the report"),
        ("Under Review", "AI classified as Sewage Mixing / Critical"),
        ("Assigned", "Jal Seva Foundation claimed this case"),
    ]
    for stage, note in stages:
        db.session.add(ComplaintStatusHistory(complaint_id=complaint.id, stage=stage, note=note))

    # ---- Add a notification ----
    db.session.add(Notification(
        user_id=citizen.id,
        complaint_id=complaint.id,
        message="Your complaint has been assigned to Jal Seva Foundation"
    ))

    db.session.commit()

    # =====================================================================
    # Now read everything back through the RELATIONSHIPS (not raw SQL)
    # to prove the model design actually works the way we'll use it later.
    # =====================================================================
    print("=" * 60)
    print("READING DATA BACK THROUGH RELATIONSHIPS")
    print("=" * 60)

    fetched_citizen = User.query.filter_by(email="izhan@example.com").first()
    print(f"\nCitizen: {fetched_citizen.name} ({fetched_citizen.role})")
    print(f"Number of complaints filed: {len(fetched_citizen.complaints_filed)}")

    fetched_complaint = fetched_citizen.complaints_filed[0]
    print(f"\nComplaint #{fetched_complaint.id}: {fetched_complaint.description}")
    print(f"  Issue type: {fetched_complaint.issue_type}")
    print(f"  Severity:   {fetched_complaint.severity}")
    print(f"  Status:     {fetched_complaint.status}")
    print(f"  Location:   {fetched_complaint.location_text} "
          f"({fetched_complaint.latitude}, {fetched_complaint.longitude})")

    assigned_org_user = fetched_complaint.assigned_org
    print(f"\n  Assigned to: {assigned_org_user.organization_profile.org_name} "
          f"({assigned_org_user.organization_profile.org_type})")

    print(f"\n  Stage history ({len(fetched_complaint.status_history)} entries):")
    for h in fetched_complaint.status_history:
        print(f"    [{h.timestamp.strftime('%Y-%m-%d %H:%M')}] {h.stage} — {h.note}")

    print(f"\n  Notifications for this citizen: {len(fetched_citizen.notifications)}")
    for n in fetched_citizen.notifications:
        print(f"    - {n.message} (read: {n.is_read})")

    print("\n" + "=" * 60)
    print("✅ DAY 1 CHECK PASSED — all tables and relationships work correctly")
    print("=" * 60)
