from flask import Blueprint, request, jsonify, send_from_directory
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt
from playhouse.shortcuts import model_to_dict
from app.models.passport import Passport, AuditLog
from datetime import datetime, timedelta
import os

passport_bp = Blueprint("passport", __name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DASHBOARD_DIR = os.path.join(BASE_DIR, 'dashboard')

def _log(aid, name, action, target, result, valid):
    AuditLog.create(
        agent_id=aid, agent_name=name,
        action=action, target=target,
        result=result, passport_valid=valid
    )

@passport_bp.route("/")
def index():
    return send_from_directory(DASHBOARD_DIR, 'index.html')

@passport_bp.route("/health")
def health():
    return jsonify({"status": "healthy",
                    "service": "Agent Identity Passport",
                    "timestamp": datetime.utcnow().isoformat(),
                    "version": "1.0.0"})

@passport_bp.route("/passport/issue", methods=["POST"])
def issue_passport():
    data = request.json
    if not all(k in data for k in ["agent_name", "agent_type", "trust_level"]):
        return jsonify({"error": "Missing required fields"}), 400

    p = Passport.create(
        agent_name=data["agent_name"],
        agent_type=data["agent_type"],
        trust_level=data["trust_level"]
    )

    from flask import current_app
    token = create_access_token(
        identity=p.id,
        additional_claims={
            "agent_name": p.agent_name,
            "agent_type": p.agent_type,
            "trust_level": p.trust_level,
            "passport_id": p.id
        }
    )
    return jsonify({
        "passport_id": p.id, "token": token,
        "agent_name": p.agent_name,
        "trust_level": p.trust_level,
        "expires_at": p.expires_at
    }), 201

@passport_bp.route("/passport/verify", methods=["POST"])
@jwt_required()
def verify_passport():
    claims = get_jwt()
    pid = claims.get("passport_id")
    data = request.json or {}
    try:
        p = Passport.get_by_id(pid)
        if p.revoked:
            raise Exception("Revoked")
    except:
        _log(pid, claims.get("agent_name","?"),
             data.get("action","verify"), data.get("target","system"),
             "DENIED - invalid/revoked", 0)
        return jsonify({"verified": False, "reason": "Invalid or revoked"}), 403

    _log(pid, claims["agent_name"],
         data.get("action","verify"), data.get("target","system"),
         "VERIFIED", 1)
    return jsonify({"verified": True,
                    "agent_name": claims["agent_name"],
                    "trust_level": claims["trust_level"]})

@passport_bp.route("/agent/action", methods=["POST"])
@jwt_required()
def perform_action():
    claims = get_jwt()
    data = request.json or {}
    action = data.get("action","unknown")
    target = data.get("target","unknown")
    trust_order = {"LOW":1,"MEDIUM":2,"HIGH":3}
    required = {"restart_service":"HIGH","scale_up":"HIGH",
                "flush_cache":"MEDIUM","health_check":"LOW","rollback":"HIGH"}
    agent_trust = claims.get("trust_level","LOW")
    req_trust = required.get(action,"MEDIUM")
    if trust_order.get(agent_trust,0) < trust_order.get(req_trust,2):
        _log(claims.get("passport_id","?"), claims.get("agent_name","?"),
             action, target, f"DENIED - insufficient trust", 1)
        return jsonify({"success":False,
                        "reason":f"Need {req_trust}, agent has {agent_trust}"}), 403
    _log(claims.get("passport_id","?"), claims["agent_name"],
         action, target, "SUCCESS", 1)
    return jsonify({"success":True, "action":action, "target":target,
                    "executed_by":claims["agent_name"],
                    "timestamp":datetime.utcnow().isoformat()})

@passport_bp.route("/passport/revoke/<pid>", methods=["POST"])
def revoke(pid):
    Passport.update(revoked=True).where(Passport.id==pid).execute()
    return jsonify({"revoked":True, "passport_id":pid})

@passport_bp.route("/passports")
def list_passports():
    rows = Passport.select().order_by(Passport.issued_at.desc())
    return jsonify([model_to_dict(r) for r in rows])

@passport_bp.route("/audit/log")
def audit_log():
    rows = AuditLog.select().order_by(AuditLog.timestamp.desc()).limit(50)
    return jsonify([model_to_dict(r) for r in rows])

@passport_bp.route("/stats")
def stats():
    total = Passport.select().count()
    revoked = Passport.select().where(Passport.revoked==True).count()
    actions = AuditLog.select().count()
    denied = AuditLog.select().where(AuditLog.result.contains("DENIED")).count()
    return jsonify({"total_passports":total,"revoked":revoked,
                    "total_actions":actions,"denied_actions":denied,
                    "uptime":"99.98%"})

@passport_bp.route("/chaos/simulate", methods=["POST"])
def simulate_chaos():
    data = request.json or {}
    events = {
        "service_down":{"severity":"HIGH","affected":"api-service","required_action":"restart_service"},
        "memory_leak": {"severity":"MEDIUM","affected":"worker-pod","required_action":"scale_up"},
        "cache_miss":  {"severity":"LOW","affected":"redis-cache","required_action":"flush_cache"},
        "bad_deploy":  {"severity":"HIGH","affected":"frontend","required_action":"rollback"},
    }
    t = data.get("type","service_down")
    e = events.get(t, events["service_down"])
    return jsonify({"chaos_event":t,**e,"timestamp":datetime.utcnow().isoformat()})