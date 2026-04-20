"""Tests for SAGE admin blueprint."""

import pytest

from tests.conftest import db, set_config, get_config
from ctfd_plugin.admin import sage_admin


@pytest.fixture()
def admin_app(app):
    app.register_blueprint(sage_admin)
    return app


@pytest.fixture()
def admin_client(admin_app):
    return admin_app.test_client()


class TestConfigView:
    def test_renders_form(self, admin_app, admin_client):
        resp = admin_client.get("/admin/sage/config")
        assert resp.status_code == 200
        html = resp.data.decode()
        assert "sage_server_url" in html
        assert "sage_service_token" in html
        assert "sage_api_key" in html
        assert "sage_global_room_id" in html

    def test_shows_existing_values(self, admin_app, admin_client):
        with admin_app.app_context():
            set_config("sage_server_url", "https://sage.test")

        resp = admin_client.get("/admin/sage/config")
        assert b"https://sage.test" in resp.data


class TestConfigSave:
    def test_saves_values(self, admin_app, admin_client):
        resp = admin_client.post(
            "/admin/sage/config",
            data={
                "sage_server_url": "https://sage.new",
                "sage_service_token": "jwt-new",
                "sage_api_key": "key-new",
                "sage_global_board_id": "board-new",
                "sage_global_room_id": "room-new",
            },
            follow_redirects=False,
        )
        assert resp.status_code in (301, 302, 303)

        with admin_app.app_context():
            assert get_config("sage_server_url") == "https://sage.new"
            assert get_config("sage_service_token") == "jwt-new"
            assert get_config("sage_api_key") == "key-new"
            assert get_config("sage_global_board_id") == "board-new"
            assert get_config("sage_global_room_id") == "room-new"

    def test_strips_whitespace(self, admin_app, admin_client):
        admin_client.post(
            "/admin/sage/config",
            data={"sage_server_url": "  https://sage.space  "},
            follow_redirects=True,
        )

        with admin_app.app_context():
            assert get_config("sage_server_url") == "https://sage.space"

    def test_flash_message(self, admin_app, admin_client):
        resp = admin_client.post(
            "/admin/sage/config",
            data={"sage_server_url": "https://sage.flash"},
            follow_redirects=True,
        )
        assert b"SAGE configuration saved" in resp.data
