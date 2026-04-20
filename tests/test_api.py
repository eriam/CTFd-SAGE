"""Tests for SAGE API endpoints."""

from datetime import datetime

import pytest

from tests.conftest import db, set_config
from ctfd_plugin.api import sage_api


@pytest.fixture()
def api_app(app):
    app.register_blueprint(sage_api, url_prefix="/api/sage")
    return app


@pytest.fixture()
def api_client(api_app):
    return api_app.test_client()


def _auth_headers():
    return {"X-SAGE-Token": "test-api-key"}


class TestAuth:
    def test_rejects_missing_token(self, api_app, api_client):
        with api_app.app_context():
            set_config("sage_api_key", "test-api-key")
        resp = api_client.get("/api/sage/scoreboard")
        assert resp.status_code == 401

    def test_rejects_wrong_token(self, api_app, api_client):
        with api_app.app_context():
            set_config("sage_api_key", "test-api-key")
        resp = api_client.get(
            "/api/sage/scoreboard",
            headers={"X-SAGE-Token": "wrong"},
        )
        assert resp.status_code == 401

    def test_500_when_no_key_configured(self, api_app, api_client):
        resp = api_client.get(
            "/api/sage/scoreboard",
            headers={"X-SAGE-Token": "anything"},
        )
        assert resp.status_code == 500


class TestScoreboard:
    def test_returns_ranked_teams(self, api_app, api_client, teams_model, challenges_model, solves_model, users_model):
        with api_app.app_context():
            set_config("sage_api_key", "test-api-key")

            t1 = teams_model(name="Alpha")
            t2 = teams_model(name="Beta")
            db.session.add_all([t1, t2])
            db.session.flush()

            u1 = users_model(name="alice", team_id=t1.id)
            u2 = users_model(name="bob", team_id=t2.id)
            db.session.add_all([u1, u2])
            db.session.flush()

            c1 = challenges_model(name="Web", category="web", value=100)
            c2 = challenges_model(name="Crypto", category="crypto", value=200)
            db.session.add_all([c1, c2])
            db.session.flush()

            # Alpha solves both (300pts), Beta solves one (200pts)
            db.session.add(solves_model(user_id=u1.id, team_id=t1.id, challenge_id=c1.id))
            db.session.add(solves_model(user_id=u1.id, team_id=t1.id, challenge_id=c2.id))
            db.session.add(solves_model(user_id=u2.id, team_id=t2.id, challenge_id=c2.id))
            db.session.commit()

        resp = api_client.get("/api/sage/scoreboard", headers=_auth_headers())
        assert resp.status_code == 200

        data = resp.get_json()
        assert len(data) == 2
        assert data[0]["rank"] == 1
        assert data[0]["name"] == "Alpha"
        assert data[0]["score"] == 300
        assert data[0]["solves"] == 2
        assert data[1]["rank"] == 2
        assert data[1]["name"] == "Beta"
        assert data[1]["score"] == 200

    def test_empty_scoreboard(self, api_app, api_client):
        with api_app.app_context():
            set_config("sage_api_key", "test-api-key")

        resp = api_client.get("/api/sage/scoreboard", headers=_auth_headers())
        assert resp.status_code == 200
        assert resp.get_json() == []


class TestTeamSolves:
    def test_returns_team_solves(self, api_app, api_client, teams_model, challenges_model, solves_model, users_model):
        with api_app.app_context():
            set_config("sage_api_key", "test-api-key")

            team = teams_model(name="Gamma")
            db.session.add(team)
            db.session.flush()

            user = users_model(name="carol", team_id=team.id)
            db.session.add(user)
            db.session.flush()

            ch = challenges_model(name="Forensics", category="dfir", value=150)
            db.session.add(ch)
            db.session.flush()

            db.session.add(solves_model(
                user_id=user.id, team_id=team.id, challenge_id=ch.id
            ))
            db.session.commit()
            team_id = team.id

        resp = api_client.get(f"/api/sage/teams/{team_id}/solves", headers=_auth_headers())
        assert resp.status_code == 200

        data = resp.get_json()
        assert len(data) == 1
        assert data[0]["challenge"] == "Forensics"
        assert data[0]["value"] == 150
        assert data[0]["user"] == "carol"

    def test_empty_for_unknown_team(self, api_app, api_client):
        with api_app.app_context():
            set_config("sage_api_key", "test-api-key")

        resp = api_client.get("/api/sage/teams/999/solves", headers=_auth_headers())
        assert resp.status_code == 200
        assert resp.get_json() == []


class TestStatus:
    def test_unconfigured(self, api_app, api_client):
        with api_app.app_context():
            set_config("sage_api_key", "test-api-key")

        resp = api_client.get("/api/sage/status", headers=_auth_headers())
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["status"] == "unconfigured"

    def test_configured(self, api_app, api_client):
        with api_app.app_context():
            set_config("sage_api_key", "test-api-key")
            set_config("sage_server_url", "https://sage.test")
            set_config("sage_service_token", "jwt-abc")

        resp = api_client.get("/api/sage/status", headers=_auth_headers())
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["status"] == "configured"
        assert data["server"] == "https://sage.test"
