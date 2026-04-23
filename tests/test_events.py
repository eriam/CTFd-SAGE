"""Tests for SAGE-3 event listeners."""

from datetime import datetime
from unittest.mock import patch, MagicMock

from tests.conftest import db, set_config
from ctfd_plugin.models import SageTeamBoard
from ctfd_plugin.events import on_team_created, on_solve_created


class TestOnTeamCreated:
    def test_creates_board_on_success(self, app, teams_model):
        with app.app_context():
            team = teams_model(name="Alpha")
            db.session.add(team)
            db.session.flush()
            db.session.commit()

            set_config("sage_server_url", "https://sage.test")
            set_config("sage_service_token", "jwt-tok")
            set_config("sage_global_room_id", "room-001")

            mock_client = MagicMock()
            mock_client.create_board.return_value = {"_id": "board-abc"}
            mock_client.create_app.return_value = {"_id": "app-def"}

            with patch("ctfd_plugin.events.get_sage_client", return_value=mock_client):
                on_team_created(app, team.id, "Alpha")

            mock_client.create_board.assert_called_once_with("Team: Alpha", "room-001")
            mock_client.create_app.assert_called_once_with(
                "board-abc",
                "Scoreboard",
                {"teamId": team.id, "teamName": "Alpha"},
            )

            record = db.session.get(SageTeamBoard, team.id)
            assert record.status == "ok"
            assert record.board_id == "board-abc"

    def test_stores_error_on_failure(self, app, teams_model):
        with app.app_context():
            team = teams_model(name="Beta")
            db.session.add(team)
            db.session.flush()
            db.session.commit()

            set_config("sage_server_url", "https://sage.test")
            set_config("sage_service_token", "jwt-tok")
            set_config("sage_global_room_id", "room-001")

            mock_client = MagicMock()
            mock_client.create_board.side_effect = Exception("connection refused")

            with patch("ctfd_plugin.events.get_sage_client", return_value=mock_client):
                on_team_created(app, team.id, "Beta")

            record = db.session.get(SageTeamBoard, team.id)
            assert record.status == "error"
            assert record.retry_at is not None

    def test_skips_when_no_client(self, app, teams_model):
        with app.app_context():
            with patch("ctfd_plugin.events.get_sage_client", return_value=None):
                on_team_created(app, 99, "Ghost")

            assert db.session.get(SageTeamBoard, 99) is None

    def test_skips_when_no_room_id(self, app, teams_model):
        with app.app_context():
            set_config("sage_server_url", "https://sage.test")
            set_config("sage_service_token", "jwt-tok")
            # No sage_global_room_id set

            mock_client = MagicMock()
            with patch("ctfd_plugin.events.get_sage_client", return_value=mock_client):
                on_team_created(app, 99, "NoRoom")

            mock_client.create_board.assert_not_called()


class TestOnSolveCreated:
    def test_pushes_stickie_on_solve(self, app, teams_model):
        with app.app_context():
            team = teams_model(name="Gamma")
            db.session.add(team)
            db.session.flush()

            board = SageTeamBoard(team_id=team.id, board_id="board-xyz", status="ok")
            db.session.add(board)
            db.session.commit()

            mock_client = MagicMock()
            mock_client.create_app.return_value = {"_id": "app-note"}

            with patch("ctfd_plugin.events.get_sage_client", return_value=mock_client):
                on_solve_created(app, team.id, "Web Shell", "forensics", 200, "alice")

            mock_client.create_app.assert_called_once()
            call_args = mock_client.create_app.call_args
            assert call_args[0][0] == "board-xyz"
            assert call_args[0][1] == "Stickie"
            assert "Web Shell" in call_args[0][2]["text"]
            assert "alice" in call_args[0][2]["text"]
            assert "résolu par" in call_args[0][2]["text"]
            assert "✓" in call_args[0][2]["text"]

    def test_silent_on_missing_board(self, app, teams_model):
        with app.app_context():
            mock_client = MagicMock()
            with patch("ctfd_plugin.events.get_sage_client", return_value=mock_client):
                on_solve_created(app, 999, "Challenge", "cat", 100, "bob")

            mock_client.create_app.assert_not_called()

    def test_silent_on_api_error(self, app, teams_model):
        with app.app_context():
            team = teams_model(name="Delta")
            db.session.add(team)
            db.session.flush()

            board = SageTeamBoard(team_id=team.id, board_id="board-err", status="ok")
            db.session.add(board)
            db.session.commit()

            mock_client = MagicMock()
            mock_client.create_app.side_effect = Exception("timeout")

            with patch("ctfd_plugin.events.get_sage_client", return_value=mock_client):
                # Should not raise
                on_solve_created(app, team.id, "Hard", "pwn", 500, "carol")
