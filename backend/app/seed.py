"""Seed fictional demo accounts and clinical sample data."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Appointment,
    ClinicalRecord,
    InsuranceInfo,
    Invoice,
    LabSettings,
    Patient,
    TeamMessage,
    TeamThread,
    User,
    UserSettings,
)
from app.security import hash_password

DEMO_PASSWORD = "CarePulseDemo2026!"


def seed_all(db: Session) -> None:
    if db.scalar(select(User).limit(1)):
        return

    patients = [
        Patient(
            id="10045872",
            name="Lucas Bennett",
            age=42,
            sex="Male",
            dob="Mar 8, 1982",
            phone="(555) 010-9204",
            email="lucas.bennett@example.test",
            city="Rivermere, OR",
            allergies="Penicillin",
            conditions="Hypertension, Asthma",
            medications="Lisinopril, Albuterol",
            status="Active",
            last_visit="Jan 14, 2025",
            photo="assets/patient.webp",
        ),
        Patient(
            id="10045873",
            name="Emily Carter",
            age=36,
            sex="Female",
            dob="Feb 4, 1988",
            phone="(555) 010-9205",
            email="emily@example.test",
            city="Rivermere, OR",
            allergies="None recorded",
            conditions="Hypertension",
            medications="None recorded",
            status="Active",
            last_visit="Jan 10, 2025",
        ),
        Patient(
            id="10045874",
            name="Marcus Hill",
            age=51,
            sex="Male",
            dob="May 9, 1973",
            phone="(555) 010-9206",
            email="marcus@example.test",
            city="Rivermere, OR",
            allergies="None recorded",
            conditions="Routine care",
            medications="None recorded",
            status="Active",
            last_visit="Jan 3, 2025",
        ),
        Patient(
            id="10045875",
            name="Natalie Brooks",
            age=47,
            sex="Female",
            dob="Sep 18, 1977",
            phone="(555) 010-9207",
            email="natalie@example.test",
            city="Rivermere, OR",
            allergies="Sulfa drugs",
            conditions="Type 2 diabetes",
            medications="Metformin",
            status="Active",
            last_visit="Jan 12, 2025",
        ),
        Patient(
            id="10045876",
            name="Sophie Reed",
            age=29,
            sex="Female",
            dob="Jul 22, 1995",
            phone="(555) 010-9208",
            email="sophie@example.test",
            city="Rivermere, OR",
            allergies="None recorded",
            conditions="Routine care",
            medications="None recorded",
            status="Inactive",
            last_visit="Dec 9, 2024",
        ),
    ]
    db.add_all(patients)

    pwd = hash_password(DEMO_PASSWORD)
    users = [
        User(
            email="elena.carter@example.test",
            name="Dr. Elena Carter",
            role="doctor",
            label="Physician",
            password_hash=pwd,
            home="dashboard",
            photo="assets/doctor.webp",
        ),
        User(
            email="lucas.bennett@example.test",
            name="Lucas Bennett",
            role="patient",
            label="Patient",
            password_hash=pwd,
            home="portal",
            patient_id="10045872",
            photo="assets/patient.webp",
        ),
        User(
            email="admin@example.test",
            name="Alex Morgan",
            role="admin",
            label="System administrator",
            password_hash=pwd,
            home="operations",
        ),
    ]
    db.add_all(users)
    db.flush()

    for u in users:
        db.add(UserSettings(user_id=u.id))

    records = [
        ClinicalRecord(
            id="R-1001",
            patient_id="10045872",
            title="Follow-up Visit – Hypertension",
            type="Visit note",
            date="Jan 14, 2025",
            author="Dr. E. Carter",
            note="Routine follow-up. Fictional demonstration record.",
        ),
        ClinicalRecord(
            id="R-1002",
            patient_id="10045872",
            title="Lab Results – Comprehensive Metabolic Panel",
            type="Lab result",
            date="Jan 14, 2025",
            author="Dr. E. Carter",
            note="Synthetic lab report for UI demonstration.",
        ),
        ClinicalRecord(
            id="R-1003",
            patient_id="10045872",
            title="Medication Renewal – Lisinopril 10 mg",
            type="Prescription",
            date="Jan 10, 2025",
            author="Dr. E. Carter",
            note="Fictional medication renewal.",
        ),
        ClinicalRecord(
            id="R-1004",
            patient_id="10045872",
            title="Annual Physical – Visit Note",
            type="Visit note",
            date="Jan 3, 2025",
            author="Dr. E. Carter",
            note="Synthetic annual physical note.",
        ),
    ]
    db.add_all(records)

    appts = [
        Appointment(id="A-4", patient_id="10045872", time="11:00 AM", date="2025-01-16", reason="Routine follow-up", status="Confirmed"),
        Appointment(id="A-1", patient_id="10045873", time="9:00 AM", date="2025-01-15", reason="Follow-up · Hypertension", status="Confirmed"),
        Appointment(id="A-2", patient_id="10045874", time="9:30 AM", date="2025-01-15", reason="Annual Physical", status="Confirmed"),
        Appointment(id="A-3", patient_id="10045875", time="10:15 AM", date="2025-01-15", reason="Diabetes Follow-up", status="Check-in Due"),
    ]
    db.add_all(appts)

    t1 = TeamThread(name="Nora Mitchell, RN", subject="Morning patient handoff", updated_label="8:42 AM")
    t2 = TeamThread(name="James Patel, MD", subject="Lab review", updated_label="Yesterday")
    t3 = TeamThread(name="Amelia Ross", subject="Scheduling update", updated_label="Yesterday")
    db.add_all([t1, t2, t3])
    db.flush()
    db.add_all(
        [
            TeamMessage(thread_id=t1.id, text="The morning charts are ready for review. All appointment information has been updated.", is_mine=False),
            TeamMessage(thread_id=t2.id, text="The sample lab report is available for review in the records tab.", is_mine=False),
            TeamMessage(thread_id=t3.id, text="The afternoon appointment schedule has been updated.", is_mine=False),
        ]
    )

    db.add(
        InsuranceInfo(
            patient_id="10045872",
            plan_name="Meadow Health PPO",
            member_id="DEMO-784936",
            group_id="4421-OR",
            policy_holder="Lucas Bennett",
            effective_date="Jan 1, 2025",
            renewal_date="Jan 1, 2026",
            status="Active",
            balance="$0.00",
        )
    )
    db.add_all(
        [
            Invoice(id="INV-2041", patient_id="10045872", date="Jan 14, 2025", description="Office visit", amount="$125.00", status="Paid"),
            Invoice(id="INV-2038", patient_id="10045872", date="Jan 14, 2025", description="Laboratory services", amount="$42.50", status="Pending"),
            Invoice(id="INV-2029", patient_id="10045872", date="Jan 3, 2025", description="Annual physical", amount="$180.00", status="Paid"),
        ]
    )
    db.add(LabSettings())
    db.commit()
