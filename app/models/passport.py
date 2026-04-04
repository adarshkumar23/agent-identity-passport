from peewee import CharField, IntegerField, BooleanField
from app.database import BaseModel
import uuid
from datetime import datetime, timedelta

class Passport(BaseModel):
    id = CharField(primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_name = CharField()
    agent_type = CharField()
    trust_level = CharField()
    issued_at = CharField(default=lambda: datetime.utcnow().isoformat())
    expires_at = CharField(default=lambda: (datetime.utcnow() + timedelta(hours=2)).isoformat())
    revoked = BooleanField(default=False)

class AuditLog(BaseModel):
    agent_id = CharField()
    agent_name = CharField()
    action = CharField()
    target = CharField()
    result = CharField()
    timestamp = CharField(default=lambda: datetime.utcnow().isoformat())
    passport_valid = IntegerField(default=1)