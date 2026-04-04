import eventlet
eventlet.monkey_patch()

from app import create_app

app, socketio = create_app()

if __name__ == "__main__":
    print("🛂 Agent Identity Passport v2.0 starting...")
    print("⚡ WebSocket enabled")
    print("🌐 Service Monitor enabled")
    print("🔐 Policy Engine enabled")
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
