from peewee import CharField, IntegerField, BooleanField, FloatField, TextField
from app.database import BaseModel
import uuid
from datetime import datetime, timedelta


class Organization(BaseModel):
    id = CharField(primary_key=True, default=lambda: str(uuid.uuid4()))
    name = CharField(unique=True)
    api_key = CharField(default=lambda: str(uuid.uuid4()).replace('-',''))
    created_at = CharField(default=lambda: datetime.utcnow().isoformat())
    is_active = BooleanField(default=True)


class Policy(BaseModel):
    id = CharField(primary_key=True, default=lambda: str(uuid.uuid4()))
    org_id = CharField(default="default")
    name = CharField()
    rules = TextField(default="{}")
    created_at = CharField(default=lambda: datetime.utcnow().isoformat())
    is_active = BooleanField(default=True)


class Passport(BaseModel):
    id = CharField(primary_key=True, default=lambda: str(uuid.uuid4()))
    org_id = CharField(default="default")
    agent_name = CharField()
    agent_type = CharField()
    trust_level = CharField()
    policy_id = CharField(default="")
    issued_at = CharField(default=lambda: datetime.utcnow().isoformat())
    expires_at = CharField(
        default=lambda: (datetime.utcnow() + timedelta(hours=2)).isoformat()
    )
    revoked = BooleanField(default=False)


class AuditLog(BaseModel):
    org_id = CharField(default="default")
    agent_id = CharField()
    agent_name = CharField()
    action = CharField()
    target = CharField()
    result = CharField()
    timestamp = CharField(default=lambda: datetime.utcnow().isoformat())
    passport_valid = IntegerField(default=1)


class Incident(BaseModel):
    id = CharField(primary_key=True, default=lambda: str(uuid.uuid4()))
    org_id = CharField(default="default")
    chaos_type = CharField()
    severity = CharField()
    affected_service = CharField()
    required_action = CharField()
    status = CharField(default="DETECTED")
    agent_name = CharField(default="")
    agent_id = CharField(default="")
    detected_at = CharField(default=lambda: datetime.utcnow().isoformat())
    dispatched_at = CharField(default="")
    resolved_at = CharField(default="")
    resolution_time_ms = IntegerField(default=0)


class AgentReputation(BaseModel):
    org_id = CharField(default="default")
    agent_name = CharField()
    total_actions = IntegerField(default=0)
    successful_actions = IntegerField(default=0)
    denied_actions = IntegerField(default=0)
    reputation_score = FloatField(default=100.0)
    last_active = CharField(default=lambda: datetime.utcnow().isoformat())
    is_blocked = BooleanField(default=False)


class ServiceMonitor(BaseModel):
    id = CharField(primary_key=True, default=lambda: str(uuid.uuid4()))
    org_id = CharField(default="default")
    name = CharField()
    url = CharField()
    status = CharField(default="UNKNOWN")
    last_checked = CharField(default="")
    last_status_code = IntegerField(default=0)
    response_time_ms = IntegerField(default=0)
    consecutive_failures = IntegerField(default=0)
    is_active = BooleanField(default=True)
