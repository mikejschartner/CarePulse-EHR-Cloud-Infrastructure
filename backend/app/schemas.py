from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class LoginRequest(BaseModel):
    # Use plain str so fictional .test demo addresses validate locally
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class UserOut(BaseModel):
    email: str
    name: str
    role: str
    label: str
    home: str
    photo: Optional[str] = None
    patient_id: Optional[str] = None

    model_config = {"from_attributes": True}


class PatientOut(BaseModel):
    id: str
    name: str
    age: int
    sex: str
    dob: str
    phone: str
    email: str
    city: str
    allergies: str
    conditions: str
    medications: str
    status: str
    last: str
    photo: Optional[str] = None

    model_config = {"from_attributes": True}


class PatientCreate(BaseModel):
    name: str
    age: int = Field(ge=0, le=130)
    sex: str
    dob: str
    email: str
    phone: str
    city: str = "Rivermere, OR"
    conditions: str = "None recorded"
    allergies: str = "None recorded"
    medications: str = "None recorded"


class RecordOut(BaseModel):
    id: str
    patient: str
    title: str
    type: str
    date: str
    author: str
    note: str

    model_config = {"from_attributes": True}


class RecordCreate(BaseModel):
    patient: str
    title: str = Field(min_length=1, max_length=512)
    type: str
    note: str = Field(min_length=1, max_length=20000)
    id: Optional[str] = None


class AppointmentOut(BaseModel):
    id: str
    patient: str
    time: str
    date: str
    reason: str
    status: str

    model_config = {"from_attributes": True}


class AppointmentCreate(BaseModel):
    patient: str
    date: str
    time: str
    reason: str = Field(min_length=1, max_length=512)


class AppointmentStatusUpdate(BaseModel):
    status: str


class MessageOut(BaseModel):
    id: int
    patient_id: str
    from_role: str
    text: str
    time: datetime
    read: bool


class MessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    thread_id: Optional[int] = None


class ThreadOut(BaseModel):
    id: int
    name: str
    subject: str
    time: str
    messages: list[dict[str, Any]]


class SettingsOut(BaseModel):
    notifications: bool
    reminders: bool
    compact: bool


class SettingsUpdate(BaseModel):
    notifications: Optional[bool] = None
    reminders: Optional[bool] = None
    compact: Optional[bool] = None


class AuditOut(BaseModel):
    time: datetime
    action: str
    result: str
    actor: str


class BillingOut(BaseModel):
    balance: str
    insurance: dict[str, Any]
    invoices: list[dict[str, Any]]


class LabSettingsOut(BaseModel):
    auto: bool
    min: int
    max: int
    target: int
    cooldown: int
    rate: int
    duration: int
    workload: str


class LabSettingsUpdate(BaseModel):
    auto: Optional[bool] = None
    min: Optional[int] = Field(default=None, ge=1, le=6)
    max: Optional[int] = Field(default=None, ge=1, le=6)
    target: Optional[int] = Field(default=None, ge=20, le=95)
    cooldown: Optional[int] = Field(default=None, ge=1, le=60)
    rate: Optional[int] = Field(default=None, ge=1, le=100)
    duration: Optional[int] = Field(default=None, ge=5, le=120)
    workload: Optional[str] = None


class TestStartRequest(BaseModel):
    rate: int = Field(ge=1, le=100)
    duration: int = Field(ge=5, le=120)
    workload: str = "Mixed clinical activity"
    fault: str = "None"


class TrafficUpdate(BaseModel):
    rate: int = Field(ge=1, le=100)


class ScaleRequest(BaseModel):
    delta: Optional[int] = None
    replicas: Optional[int] = Field(default=None, ge=1, le=6)


class FaultRequest(BaseModel):
    fault: str  # None | API delay | Database slowdown | Database unavailable | Application error


class MetricsOut(BaseModel):
    requests_total: int
    requests_per_second: float
    errors_total: int
    latency_ms_avg: float
    latency_ms_p95: float
    latency_ms_p99: float
    cpu_percent: float
    memory_percent: float
    replicas: int
    services: list[dict[str, Any]]
    timestamp: str
    test_running: bool
    elapsed: int
    duration: int
    fault: str
    throughput: float


class LogOut(BaseModel):
    time: str
    level: str
    text: str


class TestReportOut(BaseModel):
    id: str
    started: datetime
    ended: Optional[datetime]
    status: str
    rate: int
    duration: int
    workload: str
    fault: str
    policy: dict[str, Any]
    elapsed: int
    total: int
    errors: int
    avgLatency: float
    p95Latency: float
    p99Latency: float
    peakLatency: float
    peakCpu: float
    peakMemory: float
    peakReplicas: int
    samples: list[dict[str, Any]]
    scaleEvents: list[dict[str, Any]]
    faultEvents: list[dict[str, Any]]
    logs: list[dict[str, Any]]
    recoveryResults: list[dict[str, Any]] = []
