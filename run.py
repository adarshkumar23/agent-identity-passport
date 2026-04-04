import eventlet
eventlet.monkey_patch()

from app import create_app
import os

app, socketio = create_app()

if __name__ == "__main__":
    print("🛂 Agent Identity Passport v2.0 starting...")
    print("⚡ WebSocket enabled")
    print("🌐 Service Monitor enabled")
    print("🔐 Policy Engine enabled")
    port = int(os.getenv("PORT", 5000))
    socketio.run(app, host="0.0.0.0", port=port, debug=False)
