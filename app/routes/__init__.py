def register_routes(app):
    from app.routes.passport import passport_bp
    app.register_blueprint(passport_bp)