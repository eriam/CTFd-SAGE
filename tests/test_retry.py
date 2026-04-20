"""Tests for retry daemon."""

from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

from tests.conftest import db, set_config
from ctfd_plugin.models import SageTeamBoard
from ctfd_plugin.retry import RetryDaemon, _next_retry


class TestNextRetry:
    def test_first_retry_is_5min(self):
        result = _next_retry(None)
        diff = (result - datetime.utcnow()).total_seconds()
        assert 290 < diff < 310  # ~5 minutes

    def test_backoff_increases(self):
        past = datetime.utcnow() - timedelta(minutes=10)
        result = _next_retry(past)
        diff = (result - datetime.utcnow()).total_seconds()
        assert diff > 0  # some future time

    def test_capped_at_30min(self):
        very_old = datetime.utcnow() - timedelta(hours=2)
        result = _next_retry(very_old)
        diff = (result - datetime.utcnow()).total_seconds() / 60
        assert diff <= 31  # max 30 + small margin


class TestRetryDaemon:
    def test_retries_failed_boards(self, app, teams_model):
        with app.app_context():
            set_config("sage_server_url", "https://sage.test")
            set_config("sage_service_token", "jwt-tok")
            set_config("sage_global_room_id", "room-001")

            team = teams_model(name="FailTeam")
            db.session.add(team)
            db.session.flush()

            record = SageTeamBoard(
                team_id=team.id,
                status="error",
                retry_at=datetime.utcnow() - timedelta(minutes=1),
            )
            db.session.add(record)
            db.session.commit()

            mock_client = MagicMock()
            mock_client.create_board.return_value = {"_id": "board-retry"}
            mock_client.create_app.return_value = {"_id": "app-retry"}

            daemon = RetryDaemon(app, interval=1)

            with patch("ctfd_plugin.retry.get_sage_client", return_value=mock_client):
                daemon._retry_failed()

            updated = db.session.get(SageTeamBoard, team.id)
            assert updated.status == "ok"
            assert updated.board_id == "board-retry"
            assert updated.retry_at is None

    def test_skips_not_yet_due(self, app, teams_model):
        with app.app_context():
            set_config("sage_server_url", "https://sage.test")
            set_config("sage_service_token", "jwt-tok")
            set_config("sage_global_room_id", "room-001")

            team = teams_model(name="FutureTeam")
            db.session.add(team)
            db.session.flush()

            record = SageTeamBoard(
                team_id=team.id,
                status="error",
                retry_at=datetime.utcnow() + timedelta(hours=1),
            )
            db.session.add(record)
            db.session.commit()

            mock_client = MagicMock()

            daemon = RetryDaemon(app, interval=1)

            with patch("ctfd_plugin.retry.get_sage_client", return_value=mock_client):
                daemon._retry_failed()

            mock_client.create_board.assert_not_called()
            assert db.session.get(SageTeamBoard, team.id).status == "error"

    def test_updates_retry_at_on_failure(self, app, teams_model):
        with app.app_context():
            set_config("sage_server_url", "https://sage.test")
            set_config("sage_service_token", "jwt-tok")
            set_config("sage_global_room_id", "room-001")

            team = teams_model(name="StillFail")
            db.session.add(team)
            db.session.flush()

            old_retry = datetime.utcnow() - timedelta(minutes=10)
            record = SageTeamBoard(
                team_id=team.id,
                status="error",
                retry_at=old_retry,
            )
            db.session.add(record)
            db.session.commit()

            mock_client = MagicMock()
            mock_client.create_board.side_effect = Exception("still broken")

            daemon = RetryDaemon(app, interval=1)

            with patch("ctfd_plugin.retry.get_sage_client", return_value=mock_client):
                daemon._retry_failed()

            updated = db.session.get(SageTeamBoard, team.id)
            assert updated.status == "error"
            assert updated.retry_at > old_retry

    def test_daemon_is_daemon_thread(self, app):
        daemon = RetryDaemon(app, interval=300)
        assert daemon.daemon is True

    def test_stop_event(self, app):
        daemon = RetryDaemon(app, interval=300)
        daemon.stop()
        assert daemon._stop_event.is_set()
