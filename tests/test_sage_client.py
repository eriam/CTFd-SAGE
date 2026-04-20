"""Tests for SAGE-3 HTTP client."""

from unittest.mock import patch, MagicMock

import pytest
import requests

from ctfd_plugin.sage_client import SageClient, get_sage_client
from tests.conftest import db, set_config


class TestSageClient:
    def test_create_board(self):
        client = SageClient("https://sage.example.com", "jwt-token-123")
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"_id": "board-abc", "name": "Team Alpha"}
        mock_resp.raise_for_status = MagicMock()

        with patch("ctfd_plugin.sage_client.requests.post", return_value=mock_resp) as mock_post:
            result = client.create_board("Team Alpha", "room-xyz")

        mock_post.assert_called_once_with(
            "https://sage.example.com/api/boards",
            json={"name": "Team Alpha", "roomId": "room-xyz"},
            headers={
                "Authorization": "Bearer jwt-token-123",
                "Content-Type": "application/json",
            },
            timeout=(5, 10),
        )
        assert result == {"_id": "board-abc", "name": "Team Alpha"}

    def test_create_app(self):
        client = SageClient("https://sage.example.com/", "jwt-token-123")
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"_id": "app-def"}
        mock_resp.raise_for_status = MagicMock()

        with patch("ctfd_plugin.sage_client.requests.post", return_value=mock_resp) as mock_post:
            result = client.create_app("board-abc", "Scoreboard", {"ctfd_url": "http://ctfd"})

        mock_post.assert_called_once_with(
            "https://sage.example.com/api/apps",
            json={
                "boardId": "board-abc",
                "type": "Scoreboard",
                "state": {"ctfd_url": "http://ctfd"},
            },
            headers={
                "Authorization": "Bearer jwt-token-123",
                "Content-Type": "application/json",
            },
            timeout=(5, 10),
        )
        assert result == {"_id": "app-def"}

    def test_trailing_slash_stripped(self):
        client = SageClient("https://sage.example.com///", "tok")
        assert client.base_url == "https://sage.example.com"

    def test_http_error_raised(self):
        client = SageClient("https://sage.example.com", "tok")
        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = requests.HTTPError("500 Server Error")

        with patch("ctfd_plugin.sage_client.requests.post", return_value=mock_resp):
            with pytest.raises(requests.HTTPError):
                client.create_board("Fail", "room")

    def test_timeout_error_raised(self):
        client = SageClient("https://sage.example.com", "tok")

        with patch(
            "ctfd_plugin.sage_client.requests.post",
            side_effect=requests.Timeout("Connection timed out"),
        ):
            with pytest.raises(requests.Timeout):
                client.create_board("Timeout", "room")


class TestGetSageClient:
    def test_returns_client_when_configured(self, app):
        with app.app_context():
            set_config("sage_server_url", "https://sage.test")
            set_config("sage_service_token", "jwt-abc")

            client = get_sage_client()
            assert client is not None
            assert client.base_url == "https://sage.test"
            assert client.token == "jwt-abc"

    def test_returns_none_when_unconfigured(self, app):
        with app.app_context():
            client = get_sage_client()
            assert client is None

    def test_returns_none_when_partial(self, app):
        with app.app_context():
            set_config("sage_server_url", "https://sage.test")
            client = get_sage_client()
            assert client is None
