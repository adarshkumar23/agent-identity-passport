import os
from peewee import DatabaseProxy, Model, PostgresqlDatabase
from urllib.parse import urlparse

db = DatabaseProxy()

class BaseModel(Model):
    class Meta:
        database = db

def init_db(app):
    database_url = os.environ.get("DATABASE_URL", "")
    if database_url:
        # Strip postgres:// → postgresql://
        database_url = database_url.replace("postgres://", "postgresql://")
        parsed = urlparse(database_url)
        database = PostgresqlDatabase(
            parsed.path[1:],
            host=parsed.hostname,
            port=parsed.port or 5432,
            user=parsed.username,
            password=parsed.password,
        )
    else:
        database = PostgresqlDatabase(
            os.environ.get("DATABASE_NAME", "passport_db"),
            host=os.environ.get("DATABASE_HOST", "localhost"),
            port=int(os.environ.get("DATABASE_PORT", 5432)),
            user=os.environ.get("DATABASE_USER", "passport"),
            password=os.environ.get("DATABASE_PASSWORD", "passport123"),
        )
    db.initialize(database)

    @app.before_request
    def _db_connect():
        db.connect(reuse_if_open=True)

    @app.teardown_appcontext
    def _db_close(exc):
        if not db.is_closed():
            db.close()
