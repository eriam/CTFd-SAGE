"""
Test fixtures for CTFd-SAGE plugin.

Since CTFd runs in Docker, we create a minimal Flask + SQLAlchemy environment
that mirrors CTFd's core models just enough to test the plugin logic.
"""

import sys
import types
from unittest.mock import MagicMock

import pytest
from flask import Flask
from flask_sqlalchemy import SQLAlchemy

# ---------------------------------------------------------------------------
# Stub the CTFd package so plugin imports resolve without a real CTFd install
# ---------------------------------------------------------------------------

db = SQLAlchemy()

_teams_model = None
_users_model = None
_challenges_model = None
_solves_model = None
_configs_model = None


def _build_models():
    global _teams_model, _users_model, _challenges_model, _solves_model, _configs_model
    if _teams_model is not None:
        return

    class Teams(db.Model):
        __tablename__ = "teams"
        id = db.Column(db.Integer, primary_key=True)
        name = db.Column(db.String(128))

    class Users(db.Model):
        __tablename__ = "users"
        id = db.Column(db.Integer, primary_key=True)
        name = db.Column(db.String(128))
        team_id = db.Column(db.Integer, db.ForeignKey("teams.id", ondelete="CASCADE"), nullable=True)

    class Challenges(db.Model):
        __tablename__ = "challenges"
        id = db.Column(db.Integer, primary_key=True)
        name = db.Column(db.String(128))
        category = db.Column(db.String(128))
        value = db.Column(db.Integer, default=0)

    class Solves(db.Model):
        __tablename__ = "solves"
        id = db.Column(db.Integer, primary_key=True)
        user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"))
        team_id = db.Column(db.Integer, db.ForeignKey("teams.id", ondelete="CASCADE"))
        challenge_id = db.Column(db.Integer, db.ForeignKey("challenges.id", ondelete="CASCADE"))
        date = db.Column(db.DateTime, server_default=db.func.now())

    class Configs(db.Model):
        __tablename__ = "configs"
        id = db.Column(db.Integer, primary_key=True)
        key = db.Column(db.String(128), unique=True)
        value = db.Column(db.Text)

    _teams_model = Teams
    _users_model = Users
    _challenges_model = Challenges
    _solves_model = Solves
    _configs_model = Configs


def get_config(key, default=None):
    """Stub for CTFd.utils.get_config — reads from Configs table."""
    _build_models()
    row = _configs_model.query.filter_by(key=key).first()
    if row is None:
        return default
    return row.value


def set_config(key, value):
    """Stub for CTFd.utils.set_config — writes to Configs table."""
    _build_models()
    row = _configs_model.query.filter_by(key=key).first()
    if row is None:
        db.session.add(_configs_model(key=key, value=str(value)))
    else:
        row.value = str(value)
    db.session.commit()


def _setup_ctfd_stubs():
    """Install fake CTFd modules into sys.modules."""
    # CTFd.models
    models_mod = types.ModuleType("CTFd.models")
    models_mod.db = db
    models_mod.Teams = None  # patched after app context
    models_mod.Users = None
    models_mod.Challenges = None
    models_mod.Solves = None

    # CTFd.plugins
    plugins_mod = types.ModuleType("CTFd.plugins")
    plugins_mod.override_template = MagicMock()
    plugins_mod.register_plugin_assets_directory = MagicMock()

    # CTFd.utils
    utils_mod = types.ModuleType("CTFd.utils")
    utils_mod.get_config = get_config
    utils_mod.set_config = set_config

    # CTFd.utils.user
    utils_user_mod = types.ModuleType("CTFd.utils.user")
    utils_user_mod.get_current_team = MagicMock(return_value=None)

    # CTFd.utils.decorators
    utils_decorators_mod = types.ModuleType("CTFd.utils.decorators")

    def admins_only(f):
        return f

    utils_decorators_mod.admins_only = admins_only

    # Wire up the package hierarchy
    ctfd_mod = types.ModuleType("CTFd")
    ctfd_mod.models = models_mod
    ctfd_mod.plugins = plugins_mod

    sys.modules["CTFd"] = ctfd_mod
    sys.modules["CTFd.models"] = models_mod
    sys.modules["CTFd.plugins"] = plugins_mod
    sys.modules["CTFd.utils"] = utils_mod
    sys.modules["CTFd.utils.user"] = utils_user_mod
    sys.modules["CTFd.utils.decorators"] = utils_decorators_mod


# Install stubs before any plugin import
_setup_ctfd_stubs()

# Now we can import plugin modules
from ctfd_plugin.models import SageTeamBoard  # noqa: E402


@pytest.fixture()
def app():
    """Create a minimal Flask app with SQLite in-memory DB."""
    test_app = Flask(__name__)
    test_app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    test_app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    test_app.config["TESTING"] = True
    test_app.config["SECRET_KEY"] = "test-secret"

    db.init_app(test_app)

    # Enable FK constraints in SQLite
    from sqlalchemy import event as sa_event, engine as sa_engine

    @sa_event.listens_for(sa_engine.Engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Provide a minimal admin/base.html for template rendering
    import os
    import tempfile

    import jinja2

    templates_dir = tempfile.mkdtemp()
    admin_dir = os.path.join(templates_dir, "admin")
    os.makedirs(admin_dir, exist_ok=True)
    with open(os.path.join(admin_dir, "base.html"), "w") as f:
        f.write("{% block content %}{% endblock %}")

    test_app.jinja_loader = jinja2.ChoiceLoader([
        jinja2.FileSystemLoader([templates_dir]),
        test_app.jinja_loader,
    ])

    with test_app.app_context():
        _build_models()
        # Patch CTFd.models references
        sys.modules["CTFd.models"].Teams = _teams_model
        sys.modules["CTFd.models"].Users = _users_model
        sys.modules["CTFd.models"].Challenges = _challenges_model
        sys.modules["CTFd.models"].Solves = _solves_model
        db.create_all()
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def teams_model():
    _build_models()
    return _teams_model


@pytest.fixture()
def users_model():
    _build_models()
    return _users_model


@pytest.fixture()
def challenges_model():
    _build_models()
    return _challenges_model


@pytest.fixture()
def solves_model():
    _build_models()
    return _solves_model
