# 🛂 Agent Identity Passport

> **Verifiable identity & trust framework for AI agents in production**
> Built for MLH Production Engineering Hackathon 2026

🌐 **Live Demo:** https://agent-identity-passport-production.up.railway.app

---

## 🚨 The Problem

AI agents are increasingly managing production infrastructure — restarting services, rolling back deployments, scaling pods. But when something goes wrong at 3am:

- **Who authorized that agent?**
- **Was it trusted to perform that action?**
- **What exactly did it do?**

Without identity, every agent is anonymous. Anonymous agents are a security and reliability disaster.

---

## ✅ The Solution

**Agent Identity Passport** issues every AI agent a cryptographically signed JWT passport before it can touch any production system.
Chaos Fires → Agent Requests Passport → System Verifies Trust
→ Action Performed → Audit Logged → Incident Resolved

---

## ✨ Features

| Feature | Description |
|---|---|
| 🛂 **Passport Issuance** | JWT-signed identity for every agent |
| 🔐 **Policy Engine** | JSON rules defining what each agent type can/cannot do |
| ⚡ **Auto-Healing** | Chaos fires → agent dispatched → resolved automatically |
| 🌐 **Service Monitor** | Real URL health monitoring with auto-recovery |
| 📊 **Incident Timeline** | Visual DETECTED → DISPATCHED → RESOLVED flow |
| 🏆 **Reputation Scoring** | Track agent reliability, auto-block bad agents |
| 🚫 **Instant Revocation** | Revoke compromised agents mid-flight |
| ⏰ **Passport Expiry** | Time-limited access enforcement |
| 🌍 **Multi-tenant** | Isolated environments per organization |
| 📋 **Audit Trail** | Immutable log of every agent action |
| 📈 **Prometheus Metrics** | Full observability at /metrics |
| 🔌 **WebSocket** | Real-time push updates to dashboard |

---

## 🏗️ Architecture
┌─────────────────────────────────────────────────┐
│           Agent Identity Passport                │
│                                                  │
│  ┌──────────┐    ┌──────────────────────────┐   │
│  │  Chaos   │───▶│    Passport Service       │   │
│  │Simulator │    │  Flask + JWT + PostgreSQL │   │
│  └──────────┘    └────────────┬─────────────┘   │
│                               │                  │
│  ┌──────────┐    ┌────────────▼─────────────┐   │
│  │Dashboard │◀───│    Auto-Healing Engine    │   │
│  │ 6 Tabs   │    │  Policy + Trust + Audit   │   │
│  └──────────┘    └──────────────────────────┘   │
│                                                  │
│  ┌──────────┐    ┌──────────────────────────┐   │
│  │Prometheus│    │     Service Monitor       │   │
│  │ Metrics  │    │  Real URL health checks   │   │
│  └──────────┘    └──────────────────────────┘   │
└─────────────────────────────────────────────────┘

---

## 🚀 Quick Start

### Run with Docker
```bash
git clone https://github.com/adarshkumar23/agent-identity-passport
cd agent-identity-passport
docker-compose up --build -d
```

### Run locally
```bash
# Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install deps
uv sync

# Start PostgreSQL
docker run -d --name db -e POSTGRES_DB=passport_db \
  -e POSTGRES_USER=passport -e POSTGRES_PASSWORD=passport123 \
  -p 5432:5432 postgres:15

# Run
uv run run.py
```

---

## 🌐 API Reference

### Issue a Passport
```bash
POST /passport/issue
{
  "agent_name": "RecoveryBot-1",
  "agent_type": "healing",
  "trust_level": "HIGH"
}
```

### Auto-Heal (Fire + Resolve)
```bash
POST /chaos/auto-heal
{ "type": "service_down" }
# → Returns: resolved in <15ms
```

### Perform Action
```bash
POST /agent/action
Authorization: Bearer <token>
{ "action": "restart_service", "target": "api-gateway" }
```

### Add Service to Monitor
```bash
POST /services
{ "name": "GitHub", "url": "https://github.com" }
```

### Revoke Passport
```bash
POST /passport/revoke/<passport_id>
```

---

## 🔐 Trust Level Matrix

| Action | Required Trust |
|---|---|
| `health_check` | LOW |
| `flush_cache` | MEDIUM |
| `restart_service` | HIGH |
| `scale_up` | HIGH |
| `rollback` | HIGH |

---

## 📊 Policy Engine

Define exactly what each agent type can do:
```json
{
  "healing":  { "allow": ["restart_service", "health_check"], "max_per_hour": 20 },
  "monitor":  { "allow": ["health_check"], "deny": ["rollback"], "max_per_hour": 100 },
  "scaler":   { "allow": ["scale_up", "health_check"], "max_per_hour": 10 },
  "rollback": { "allow": ["rollback", "health_check"], "max_per_hour": 5 }
}
```

---

## 📈 Load Test Results
Users:        100 concurrent
Duration:     60 seconds
Total Reqs:   4,553
Failures:     0 (0.00%)
Avg RPS:      76 req/sec
Avg Latency:  8ms
P99 Latency:  73ms

---

## 🔥 Chaos Scenarios

| Event | Severity | Auto-Resolution |
|---|---|---|
| `service_down` | CRITICAL | restart_service |
| `bad_deploy` | HIGH | rollback |
| `memory_leak` | MEDIUM | scale_up |
| `cache_miss` | LOW | flush_cache |

---

## 🛠️ Tech Stack

- **Backend**: Python 3.13, Flask, Peewee ORM
- **Database**: PostgreSQL
- **Auth**: JWT (signed passports)
- **Real-time**: WebSocket (Flask-SocketIO + Eventlet)
- **Monitoring**: Prometheus + Grafana
- **Load Testing**: Locust (100 users, 0% failure)
- **Deployment**: Railway (production) + Docker
- **Dashboard**: Vanilla JS, CSS animations, Canvas particles

---

## 📁 Project Structure
agent-identity-passport/
├── app/
│   ├── init.py          # App factory + WebSocket
│   ├── database.py          # PostgreSQL connection
│   ├── models/
│   │   └── passport.py      # All models
│   └── routes/
│       └── passport.py      # All API routes
├── dashboard/
│   └── index.html           # 6-tab live dashboard
├── load-test/
│   └── locustfile.py        # 100 user load test
├── monitoring/
│   └── prometheus.yml       # Metrics config
├── docker-compose.yml       # Full stack
├── Procfile                 # Railway deployment
└── run.py                   # Entry point

---

## 👥 Team

Built at MLH Production Engineering Hackathon 2026
by [@adarshkumar23](https://github.com/adarshkumar23)

---

## 📄 License

MIT
