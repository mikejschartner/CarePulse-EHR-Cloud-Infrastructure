"""SQLAlchemy models for clinical data, auth, lab settings and performance tests."""
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32), index=True)  # doctor | patient | admin
    label: Mapped[str] = mapped_column(String(128))
    password_hash: Mapped[str] = mapped_column(String(512))
    patient_id: Mapped[Optional[str]] = mapped_column(String(32), ForeignKey("patients.id"), nullable=True)
    photo: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    home: Mapped[str] = mapped_column(String(64), default="dashboard")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    patient: Mapped[Optional["Patient"]] = relationship(back_populates="user_account")


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    age: Mapped[int] = mapped_column(Integer)
    sex: Mapped[str] = mapped_column(String(32))
    dob: Mapped[str] = mapped_column(String(64))
    phone: Mapped[str] = mapped_column(String(64))
    email: Mapped[str] = mapped_column(String(255))
    city: Mapped[str] = mapped_column(String(128))
    allergies: Mapped[str] = mapped_column(Text, default="None recorded")
    conditions: Mapped[str] = mapped_column(Text, default="None recorded")
    medications: Mapped[str] = mapped_column(Text, default="None recorded")
    status: Mapped[str] = mapped_column(String(32), default="Active")
    last_visit: Mapped[str] = mapped_column(String(64), default="")
    photo: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    user_account: Mapped[Optional[User]] = relationship(back_populates="patient")
    records: Mapped[list["ClinicalRecord"]] = relationship(back_populates="patient")
    appointments: Mapped[list["Appointment"]] = relationship(back_populates="patient")


class ClinicalRecord(Base):
    __tablename__ = "clinical_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.id"), index=True)
    title: Mapped[str] = mapped_column(String(512))
    type: Mapped[str] = mapped_column(String(64))
    date: Mapped[str] = mapped_column(String(64))
    author: Mapped[str] = mapped_column(String(255))
    note: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    patient: Mapped[Patient] = relationship(back_populates="records")


class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.id"), index=True)
    time: Mapped[str] = mapped_column(String(32))
    date: Mapped[str] = mapped_column(String(32), index=True)
    reason: Mapped[str] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(64), default="Confirmed")

    patient: Mapped[Patient] = relationship(back_populates="appointments")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.id"), index=True)
    sender_role: Mapped[str] = mapped_column(String(32))  # patient | doctor
    sender_name: Mapped[str] = mapped_column(String(255))
    text: Mapped[str] = mapped_column(Text)
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TeamThread(Base):
    __tablename__ = "team_threads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(512))
    updated_label: Mapped[str] = mapped_column(String(64), default="")


class TeamMessage(Base):
    __tablename__ = "team_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    thread_id: Mapped[int] = mapped_column(Integer, ForeignKey("team_threads.id"), index=True)
    text: Mapped[str] = mapped_column(Text)
    is_mine: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.id"), index=True)
    date: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(String(512))
    amount: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(32))


class InsuranceInfo(Base):
    __tablename__ = "insurance_info"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.id"), unique=True)
    plan_name: Mapped[str] = mapped_column(String(255))
    member_id: Mapped[str] = mapped_column(String(64))
    group_id: Mapped[str] = mapped_column(String(64))
    policy_holder: Mapped[str] = mapped_column(String(255))
    effective_date: Mapped[str] = mapped_column(String(64))
    renewal_date: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), default="Active")
    balance: Mapped[str] = mapped_column(String(32), default="$0.00")


class UserSettings(Base):
    __tablename__ = "user_settings"
    __table_args__ = (UniqueConstraint("user_id", name="uq_user_settings_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True)
    notifications: Mapped[bool] = mapped_column(Boolean, default=True)
    reminders: Mapped[bool] = mapped_column(Boolean, default=True)
    compact: Mapped[bool] = mapped_column(Boolean, default=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    time: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    actor: Mapped[str] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(255))
    result: Mapped[str] = mapped_column(String(64))
    detail: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    ip: Mapped[str] = mapped_column(String(64), default="local")
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class LabSettings(Base):
    __tablename__ = "lab_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    auto: Mapped[bool] = mapped_column(Boolean, default=True)
    min_replicas: Mapped[int] = mapped_column(Integer, default=1)
    max_replicas: Mapped[int] = mapped_column(Integer, default=4)
    target_cpu: Mapped[int] = mapped_column(Integer, default=65)
    cooldown: Mapped[int] = mapped_column(Integer, default=5)
    rate: Mapped[int] = mapped_column(Integer, default=25)
    duration: Mapped[int] = mapped_column(Integer, default=30)
    workload: Mapped[str] = mapped_column(String(128), default="Mixed clinical activity")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class PerformanceTest(Base):
    __tablename__ = "performance_tests"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    started: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="Running")  # Running|Completed|Stopped|Failed
    rate: Mapped[int] = mapped_column(Integer)
    duration: Mapped[int] = mapped_column(Integer)
    workload: Mapped[str] = mapped_column(String(128))
    fault: Mapped[str] = mapped_column(String(64), default="None")
    policy: Mapped[dict] = mapped_column(JSON, default=dict)
    elapsed: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[int] = mapped_column(Integer, default=0)
    avg_latency: Mapped[float] = mapped_column(Float, default=0)
    p95_latency: Mapped[float] = mapped_column(Float, default=0)
    p99_latency: Mapped[float] = mapped_column(Float, default=0)
    peak_latency: Mapped[float] = mapped_column(Float, default=0)
    peak_cpu: Mapped[float] = mapped_column(Float, default=0)
    peak_memory: Mapped[float] = mapped_column(Float, default=0)
    peak_replicas: Mapped[int] = mapped_column(Integer, default=1)
    samples: Mapped[list] = mapped_column(JSON, default=list)
    scale_events: Mapped[list] = mapped_column(JSON, default=list)
    fault_events: Mapped[list] = mapped_column(JSON, default=list)
    logs: Mapped[list] = mapped_column(JSON, default=list)
    recovery_results: Mapped[list] = mapped_column(JSON, default=list)


class SystemLog(Base):
    __tablename__ = "system_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    time: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    level: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
