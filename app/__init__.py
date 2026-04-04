from flask import Flask
from flask_jwt_extended import JWTManager
from flask_cors import CORS
import os


def create_app():
    app = Flask(__name__)

    app.config["JWT_SECRET_KEY"] = os.getenv(
        "JWT_SECRET", "agent-passport-secret-2024"
    )

    JWTManager(app)
    CORS(app)

    try:
        from prometheus_flask_exporter import PrometheusMetrics
        PrometheusMetrics(app)
    except:
        pass

    from app.database import db, init_db
    init_db(app)

    from app.models.passport import Passport, AuditLog
    db.create_tables([Passport, AuditLog], safe=True)

    from app.routes import register_routes
    register_routes(app)

    return app