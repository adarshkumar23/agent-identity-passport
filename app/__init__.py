from flask import Flask
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from flask_socketio import SocketIO
import os

socketio = SocketIO()

def create_app():
    app = Flask(__name__)
    app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET", "agent-passport-secret-2024")
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "flask-secret-2024")

    JWTManager(app)
    CORS(app, resources={r"/*": {"origins": "*"}})
    socketio.init_app(app, cors_allowed_origins="*", async_mode="eventlet")

    try:
        from prometheus_flask_exporter import PrometheusMetrics
        PrometheusMetrics(app)
    except: pass

    from app.database import db, init_db
    init_db(app)

    from app.models.passport import (
        Organization, Policy, Passport,
        AuditLog, Incident, AgentReputation, ServiceMonitor
    )
    db.create_tables([
        Organization, Policy, Passport,
        AuditLog, Incident, AgentReputation, ServiceMonitor
    ], safe=True)

    # Seed default org + policies
    _seed_defaults()

    from app.routes import register_routes
    register_routes(app)

    return app, socketio


def _seed_defaults():
    from app.models.passport import Organization, Policy
    import json
    try:
        Organization.get_or_create(
            name="default",
            defaults={"id": "default", "api_key": "default-key-2024"}
        )
        Policy.get_or_create(
            name="strict-policy",
            defaults={
                "org_id": "default",
                "rules": json.dumps({
                    "healing":  {"allow": ["restart_service","health_check","flush_cache"], "max_per_hour": 20},
                    "monitor":  {"allow": ["health_check"], "deny": ["rollback","scale_up"], "max_per_hour": 100},
                    "scaler":   {"allow": ["scale_up","health_check"], "max_per_hour": 10},
                    "rollback": {"allow": ["rollback","health_check"], "max_per_hour": 5}
                })
            }
        )
        Policy.get_or_create(
            name="permissive-policy",
            defaults={
                "org_id": "default",
                "rules": json.dumps({
                    "healing":  {"allow": ["restart_service","health_check","flush_cache","scale_up","rollback"], "max_per_hour": 100},
                    "monitor":  {"allow": ["restart_service","health_check","flush_cache","scale_up","rollback"], "max_per_hour": 100},
                    "scaler":   {"allow": ["restart_service","health_check","flush_cache","scale_up","rollback"], "max_per_hour": 100},
                    "rollback": {"allow": ["restart_service","health_check","flush_cache","scale_up","rollback"], "max_per_hour": 100}
                })
            }
        )
    except: pass
