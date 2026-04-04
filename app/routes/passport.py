from flask import Blueprint, request, jsonify, send_from_directory
from flask_jwt_extended import create_access_token, jwt_required, get_jwt
from flask_socketio import emit
from playhouse.shortcuts import model_to_dict
from app.models.passport import (
    Organization, Policy, Passport, AuditLog,
    Incident, AgentReputation, ServiceMonitor
)
from datetime import datetime, timedelta
import os, uuid, json, requests as req_lib, threading, time

passport_bp = Blueprint("passport", __name__)
BASE_DIR = "/workspaces/agent-identity-passport"
DASHBOARD_DIR = os.path.join(BASE_DIR, "dashboard")

# ── HELPERS ──────────────────────────────────────────

def get_socketio():
    from app import socketio
    return socketio

def ws_emit(event, data):
    try:
        get_socketio().emit(event, data)
    except: pass

def _log(aid, name, action, target, result, valid, org_id="default"):
    AuditLog.create(org_id=org_id, agent_id=aid, agent_name=name,
                    action=action, target=target, result=result,
                    passport_valid=valid)
    _update_reputation(name, result, org_id)
    ws_emit('audit_event', {
        'agent_name': name, 'action': action,
        'target': target, 'result': result,
        'timestamp': datetime.utcnow().isoformat()
    })

def _update_reputation(agent_name, result, org_id="default"):
    try:
        rep, _ = AgentReputation.get_or_create(
            agent_name=agent_name, org_id=org_id,
            defaults={"reputation_score": 100.0}
        )
        rep.total_actions += 1
        rep.last_active = datetime.utcnow().isoformat()
        if "SUCCESS" in result or "VERIFIED" in result:
            rep.successful_actions += 1
        elif "DENIED" in result:
            rep.denied_actions += 1
        if rep.total_actions > 5:
            rep.reputation_score = round(
                (rep.successful_actions / rep.total_actions) * 100, 1
            )
        if rep.reputation_score < 30 and rep.total_actions > 10:
            rep.is_blocked = True
        rep.save()
    except: pass

def _check_policy(agent_type, action, org_id="default"):
    try:
        policy = Policy.select().where(
            Policy.org_id == org_id,
            Policy.is_active == True
        ).first()
        if not policy:
            return True, None
        rules = json.loads(policy.rules)
        agent_rules = rules.get(agent_type, {})
        allowed = agent_rules.get("allow", [])
        denied = agent_rules.get("deny", [])
        if action in denied:
            return False, f"Policy '{policy.name}' denies {action} for {agent_type}"
        if allowed and action not in allowed:
            return False, f"Policy '{policy.name}' does not allow {action} for {agent_type}"
        return True, None
    except:
        return True, None

def _check_expiry(passport_id):
    try:
        p = Passport.get_by_id(passport_id)
        if datetime.utcnow() > datetime.fromisoformat(p.expires_at):
            p.revoked = True
            p.save()
            return True
    except: pass
    return False

# ── STATIC ───────────────────────────────────────────

@passport_bp.route("/")
def index():
    if not os.path.exists(os.path.join(DASHBOARD_DIR, "index.html")):
        return jsonify({"status": "running", "service": "Agent Identity Passport"})
    return send_from_directory(DASHBOARD_DIR, "index.html")

@passport_bp.route("/health")
def health():
    return jsonify({
        "status": "healthy",
        "service": "Agent Identity Passport",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "2.0.0",
        "features": ["jwt-passports","policy-engine","service-monitor","websocket","multi-tenant"]
    })

# ── ORGANIZATIONS ─────────────────────────────────────

@passport_bp.route("/orgs", methods=["GET"])
def list_orgs():
    orgs = Organization.select()
    return jsonify([model_to_dict(o) for o in orgs])

@passport_bp.route("/orgs", methods=["POST"])
def create_org():
    data = request.json or {}
    name = data.get("name","")
    if not name:
        return jsonify({"error": "name required"}), 400
    org, created = Organization.get_or_create(name=name)
    return jsonify({
        "id": org.id, "name": org.name,
        "api_key": org.api_key,
        "created": created
    }), 201

# ── POLICIES ──────────────────────────────────────────

@passport_bp.route("/policies", methods=["GET"])
def list_policies():
    org_id = request.args.get("org_id", "default")
    policies = Policy.select().where(Policy.org_id == org_id)
    return jsonify([model_to_dict(p) for p in policies])

@passport_bp.route("/policies", methods=["POST"])
def create_policy():
    data = request.json or {}
    if not data.get("name"):
        return jsonify({"error": "name required"}), 400
    p = Policy.create(
        org_id=data.get("org_id", "default"),
        name=data["name"],
        rules=json.dumps(data.get("rules", {}))
    )
    return jsonify(model_to_dict(p)), 201

# ── PASSPORTS ─────────────────────────────────────────

@passport_bp.route("/passport/issue", methods=["POST"])
def issue_passport():
    data = request.json or {}
    if not all(k in data for k in ["agent_name", "agent_type", "trust_level"]):
        return jsonify({"error": "Missing fields"}), 400
    org_id = data.get("org_id", "default")
    try:
        rep = AgentReputation.get(
            AgentReputation.agent_name == data["agent_name"],
            AgentReputation.org_id == org_id
        )
        if rep.is_blocked:
            return jsonify({
                "error": f"Agent {data['agent_name']} BLOCKED — reputation score {rep.reputation_score}%"
            }), 403
    except: pass
    p = Passport.create(
        org_id=org_id,
        agent_name=data["agent_name"],
        agent_type=data["agent_type"],
        trust_level=data["trust_level"]
    )
    token = create_access_token(identity=p.id, additional_claims={
        "agent_name": p.agent_name, "agent_type": p.agent_type,
        "trust_level": p.trust_level, "passport_id": p.id,
        "org_id": org_id
    })
    ws_emit('passport_issued', {
        'agent_name': p.agent_name,
        'trust_level': p.trust_level,
        'org_id': org_id,
        'timestamp': datetime.utcnow().isoformat()
    })
    return jsonify({
        "passport_id": p.id, "token": token,
        "agent_name": p.agent_name, "trust_level": p.trust_level,
        "org_id": org_id, "expires_at": p.expires_at
    }), 201

@passport_bp.route("/passport/verify", methods=["POST"])
@jwt_required()
def verify_passport():
    claims = get_jwt()
    pid = claims.get("passport_id")
    data = request.json or {}
    org_id = claims.get("org_id", "default")
    if _check_expiry(pid):
        _log(pid, claims.get("agent_name","?"), "verify", "system",
             "DENIED - expired", 0, org_id)
        return jsonify({"verified": False, "reason": "Passport expired"}), 403
    try:
        p = Passport.get_by_id(pid)
        if p.revoked:
            raise Exception("Revoked")
    except:
        _log(pid, claims.get("agent_name","?"), "verify", "system",
             "DENIED - invalid", 0, org_id)
        return jsonify({"verified": False, "reason": "Invalid or revoked"}), 403
    _log(pid, claims["agent_name"], "verify", "system", "VERIFIED", 1, org_id)
    return jsonify({"verified": True, "agent_name": claims["agent_name"],
                    "trust_level": claims["trust_level"], "org_id": org_id})

@passport_bp.route("/agent/action", methods=["POST"])
@jwt_required()
def perform_action():
    claims = get_jwt()
    data = request.json or {}
    action = data.get("action", "unknown")
    target = data.get("target", "unknown")
    incident_id = data.get("incident_id", "")
    org_id = claims.get("org_id", "default")
    agent_type = claims.get("agent_type", "healing")
    if _check_expiry(claims.get("passport_id","")):
        return jsonify({"success": False, "reason": "Passport expired"}), 403
    # Policy check
    allowed, reason = _check_policy(agent_type, action, org_id)
    if not allowed:
        _log(claims.get("passport_id","?"), claims.get("agent_name","?"),
             action, target, f"DENIED - policy: {reason}", 1, org_id)
        return jsonify({"success": False, "reason": reason}), 403
    # Trust check
    trust_order = {"LOW":1,"MEDIUM":2,"HIGH":3}
    required = {"restart_service":"HIGH","scale_up":"HIGH",
                "flush_cache":"MEDIUM","health_check":"LOW","rollback":"HIGH"}
    agent_trust = claims.get("trust_level","LOW")
    req_trust = required.get(action,"MEDIUM")
    if trust_order.get(agent_trust,0) < trust_order.get(req_trust,2):
        _log(claims.get("passport_id","?"), claims.get("agent_name","?"),
             action, target, f"DENIED - need {req_trust} have {agent_trust}", 1, org_id)
        return jsonify({"success": False,
                        "reason": f"Need {req_trust}, have {agent_trust}"}), 403
    _log(claims.get("passport_id","?"), claims["agent_name"],
         action, target, "SUCCESS", 1, org_id)
    if incident_id:
        try:
            inc = Incident.get_by_id(incident_id)
            ms = int((datetime.utcnow() - datetime.fromisoformat(inc.detected_at)).total_seconds()*1000)
            Incident.update(status="RESOLVED",
                            resolved_at=datetime.utcnow().isoformat(),
                            resolution_time_ms=ms).where(Incident.id==incident_id).execute()
            ws_emit('incident_resolved', {'incident_id': incident_id, 'ms': ms})
        except: pass
    return jsonify({"success": True, "action": action, "target": target,
                    "executed_by": claims["agent_name"],
                    "timestamp": datetime.utcnow().isoformat()})

@passport_bp.route("/passport/revoke/<pid>", methods=["POST"])
def revoke(pid):
    Passport.update(revoked=True).where(Passport.id==pid).execute()
    ws_emit('passport_revoked', {'passport_id': pid})
    return jsonify({"revoked": True, "passport_id": pid})

@passport_bp.route("/passports")
def list_passports():
    org_id = request.args.get("org_id", "default")
    rows = Passport.select().where(
        Passport.org_id == org_id
    ).order_by(Passport.issued_at.desc())
    return jsonify([model_to_dict(r) for r in rows])

@passport_bp.route("/audit/log")
def audit_log():
    org_id = request.args.get("org_id", "default")
    rows = AuditLog.select().where(
        AuditLog.org_id == org_id
    ).order_by(AuditLog.timestamp.desc()).limit(50)
    return jsonify([model_to_dict(r) for r in rows])

@passport_bp.route("/stats")
def stats():
    org_id = request.args.get("org_id", "default")
    total   = Passport.select().where(Passport.org_id==org_id).count()
    revoked = Passport.select().where(Passport.org_id==org_id, Passport.revoked==True).count()
    actions = AuditLog.select().where(AuditLog.org_id==org_id).count()
    denied  = AuditLog.select().where(AuditLog.org_id==org_id, AuditLog.result.contains("DENIED")).count()
    incidents = Incident.select().where(Incident.org_id==org_id).count()
    resolved  = Incident.select().where(Incident.org_id==org_id, Incident.status=="RESOLVED").count()
    services  = ServiceMonitor.select().where(ServiceMonitor.org_id==org_id).count()
    healthy   = ServiceMonitor.select().where(ServiceMonitor.org_id==org_id, ServiceMonitor.status=="UP").count()
    return jsonify({
        "total_passports": total, "revoked": revoked,
        "total_actions": actions, "denied_actions": denied,
        "total_incidents": incidents, "resolved_incidents": resolved,
        "total_services": services, "healthy_services": healthy,
        "uptime": "99.98%"
    })

# ── CHAOS ─────────────────────────────────────────────

@passport_bp.route("/chaos/simulate", methods=["POST"])
def simulate_chaos():
    data = request.json or {}
    org_id = data.get("org_id", "default")
    events = {
        "service_down": {"severity":"CRITICAL","affected":"api-service","required_action":"restart_service"},
        "memory_leak":  {"severity":"MEDIUM",  "affected":"worker-pod", "required_action":"scale_up"},
        "cache_miss":   {"severity":"LOW",     "affected":"redis-cache","required_action":"flush_cache"},
        "bad_deploy":   {"severity":"HIGH",    "affected":"frontend",   "required_action":"rollback"},
    }
    t = data.get("type","service_down")
    e = events.get(t, events["service_down"])
    inc = Incident.create(org_id=org_id, chaos_type=t, severity=e["severity"], affected_service=e["affected"], required_action=e["required_action"], status="DETECTED")
    ws_emit('chaos_event', {"type": t, "incident_id": str(inc.id), **e,
                             "timestamp": datetime.utcnow().isoformat()})
    return jsonify({"chaos_event": t, **e,
                    "incident_id": str(inc.id),
                    "timestamp": datetime.utcnow().isoformat()})

@passport_bp.route("/chaos/auto-heal", methods=["POST"])
def auto_heal():
    data = request.json or {}
    org_id = data.get("org_id", "default")
    chaos_type = data.get("type","service_down")
    events = {
        "service_down": {"severity":"CRITICAL","affected":"api-service","required_action":"restart_service"},
        "memory_leak":  {"severity":"MEDIUM",  "affected":"worker-pod", "required_action":"scale_up"},
        "cache_miss":   {"severity":"LOW",     "affected":"redis-cache","required_action":"flush_cache"},
        "bad_deploy":   {"severity":"HIGH",    "affected":"frontend",   "required_action":"rollback"},
    }
    e = events.get(chaos_type, events["service_down"])
    inc = Incident.create(org_id=org_id, chaos_type=chaos_type, severity=e["severity"], affected_service=e["affected"], required_action=e["required_action"], status="DETECTED")
    ws_emit('chaos_event', {"type": chaos_type, "incident_id": str(inc.id), **e})
    HEALER = {"agent_name":"AutoHealer-AI","agent_type":"healing","trust_level":"HIGH"}
    p = Passport.create(org_id=org_id, **HEALER)
    token = create_access_token(identity=p.id, additional_claims={
        "agent_name": p.agent_name, "agent_type": p.agent_type,
        "trust_level": p.trust_level, "passport_id": p.id, "org_id": org_id
    })
    Incident.update(status="DISPATCHED", agent_name=HEALER["agent_name"],
                    agent_id=str(p.id),
                    dispatched_at=datetime.utcnow().isoformat()).where(Incident.id==inc.id).execute()
    ws_emit('agent_dispatched', {"agent": HEALER["agent_name"], "incident_id": str(inc.id)})
    _log(str(p.id), HEALER["agent_name"], e["required_action"],
         e["affected"], "SUCCESS", 1, org_id)
    ms = int((datetime.utcnow() - datetime.fromisoformat(inc.detected_at)).total_seconds()*1000)
    Incident.update(status="RESOLVED",
                    resolved_at=datetime.utcnow().isoformat(),
                    resolution_time_ms=ms).where(Incident.id==inc.id).execute()
    ws_emit('incident_resolved', {"incident_id": str(inc.id), "ms": ms})
    return jsonify({"auto_healed": True, "chaos_type": chaos_type,
                    "incident_id": str(inc.id), "agent": HEALER["agent_name"],
                    "action_taken": e["required_action"],
                    "affected_service": e["affected"],
                    "resolution_time_ms": ms, "status": "RESOLVED"})

# ── INCIDENTS ─────────────────────────────────────────

@passport_bp.route("/incidents")
def list_incidents():
    org_id = request.args.get("org_id","default")
    rows = Incident.select().where(
        Incident.org_id==org_id
    ).order_by(Incident.detected_at.desc()).limit(20)
    return jsonify([model_to_dict(r) for r in rows])

# ── REPUTATION ────────────────────────────────────────

@passport_bp.route("/reputation")
def reputation():
    org_id = request.args.get("org_id","default")
    rows = AgentReputation.select().where(
        AgentReputation.org_id==org_id
    ).order_by(AgentReputation.reputation_score.desc())
    return jsonify([model_to_dict(r) for r in rows])

# ── SERVICE MONITOR ───────────────────────────────────

@passport_bp.route("/services", methods=["GET"])
def list_services():
    org_id = request.args.get("org_id","default")
    rows = ServiceMonitor.select().where(ServiceMonitor.org_id==org_id)
    return jsonify([model_to_dict(r) for r in rows])

@passport_bp.route("/services", methods=["POST"])
def add_service():
    data = request.json or {}
    if not all(k in data for k in ["name","url"]):
        return jsonify({"error": "name and url required"}), 400
    s = ServiceMonitor.create(
        org_id=data.get("org_id","default"),
        name=data["name"], url=data["url"]
    )
    return jsonify(model_to_dict(s)), 201

@passport_bp.route("/services/<sid>/check", methods=["POST"])
def check_service(sid):
    try:
        svc = ServiceMonitor.get_by_id(sid)
        start = time.time()
        try:
            r = req_lib.get(svc.url, timeout=5)
            ms = int((time.time()-start)*1000)
            status = "UP" if r.status_code < 400 else "DOWN"
            svc.status = status
            svc.last_status_code = r.status_code
            svc.response_time_ms = ms
            svc.last_checked = datetime.utcnow().isoformat()
            if status == "DOWN":
                svc.consecutive_failures += 1
            else:
                svc.consecutive_failures = 0
            svc.save()
            ws_emit('service_status', {
                'name': svc.name, 'status': status,
                'ms': ms, 'url': svc.url
            })
            if status == "DOWN" and svc.consecutive_failures >= 2:
                _trigger_auto_heal(svc)
            return jsonify(model_to_dict(svc))
        except Exception as ex:
            svc.status = "DOWN"
            svc.consecutive_failures += 1
            svc.last_checked = datetime.utcnow().isoformat()
            svc.save()
            if svc.consecutive_failures >= 2:
                _trigger_auto_heal(svc)
            return jsonify({"status":"DOWN","error":str(ex),"name":svc.name})
    except:
        return jsonify({"error":"Service not found"}), 404

@passport_bp.route("/services/check-all", methods=["POST"])
def check_all_services():
    org_id = request.args.get("org_id","default")
    services = ServiceMonitor.select().where(
        ServiceMonitor.org_id==org_id,
        ServiceMonitor.is_active==True
    )
    results = []
    for svc in services:
        start = time.time()
        try:
            r = req_lib.get(svc.url, timeout=5)
            ms = int((time.time()-start)*1000)
            status = "UP" if r.status_code < 400 else "DOWN"
            svc.status = status
            svc.last_status_code = r.status_code
            svc.response_time_ms = ms
            svc.last_checked = datetime.utcnow().isoformat()
            svc.consecutive_failures = 0 if status=="UP" else svc.consecutive_failures+1
            svc.save()
            ws_emit('service_status', {'name':svc.name,'status':status,'ms':ms})
            if status=="DOWN" and svc.consecutive_failures>=2:
                _trigger_auto_heal(svc)
        except:
            svc.status = "DOWN"
            svc.consecutive_failures += 1
            svc.last_checked = datetime.utcnow().isoformat()
            svc.save()
        results.append({"name":svc.name,"status":svc.status,"ms":svc.response_time_ms})
    return jsonify(results)

def _trigger_auto_heal(svc):
    try:
        inc = Incident.create(
            org_id=svc.org_id, chaos_type="service_down",
            severity="CRITICAL", affected_service=svc.name,
            required_action="restart_service", status="DETECTED"
        )
        p = Passport.create(
            org_id=svc.org_id,
            agent_name="AutoHealer-AI",
            agent_type="healing", trust_level="HIGH"
        )
        _log(str(p.id), "AutoHealer-AI", "restart_service",
             svc.name, "SUCCESS", 1, svc.org_id)
        ms = 100
        Incident.update(
            status="RESOLVED", agent_name="AutoHealer-AI",
            resolved_at=datetime.utcnow().isoformat(),
            resolution_time_ms=ms
        ).where(Incident.id==inc.id).execute()
        ws_emit('auto_heal', {
            'service': svc.name, 'incident_id': str(inc.id),
            'message': f'AutoHealer-AI dispatched for {svc.name}'
        })
    except: pass
