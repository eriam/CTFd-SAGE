"""CTFd-SAGE plugin — integrates CTFd with SAGE-3 collaborative wall display."""

from CTFd.plugins import register_plugin_assets_directory

from .admin import sage_admin
from .api import sage_api
from .events import register_events
from .retry import RetryDaemon


def load(app):
    from CTFd.models import db
    with app.app_context():
        db.create_all()

    app.register_blueprint(sage_api, url_prefix="/api/sage")
    app.register_blueprint(sage_admin)

    register_events(app)

    RetryDaemon(app).start()

    register_plugin_assets_directory(app, base_path="/plugins/sage_wall/assets/")
