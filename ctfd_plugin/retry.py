"""Background retry daemon for failed SAGE board creations."""

import logging
import threading
import time
from datetime import datetime, timedelta

from CTFd.models import db

from .models import SageTeamBoard
from .sage_client import get_sage_client

logger = logging.getLogger(__name__)

MAX_BACKOFF_MINUTES = 30


def _next_retry(current_retry_at):
    """Calculate next retry with exponential backoff: 5m → 10m → 20m → 30m cap."""
    if current_retry_at is None:
        return datetime.utcnow() + timedelta(minutes=5)
    elapsed = (datetime.utcnow() - current_retry_at).total_seconds() / 60
    backoff = min(max(5, abs(elapsed) * 2), MAX_BACKOFF_MINUTES)
    return datetime.utcnow() + timedelta(minutes=backoff)


class RetryDaemon(threading.Thread):
    """Daemon thread that retries failed SAGE board creations."""

    def __init__(self, app, interval=300):
        super().__init__(daemon=True)
        self.app = app
        self.interval = interval
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        while not self._stop_event.is_set():
            self._stop_event.wait(self.interval)
            if self._stop_event.is_set():
                break
            self._retry_failed()

    def _retry_failed(self):
        with self.app.app_context():
            client = get_sage_client()
            if client is None:
                return

            from CTFd.utils import get_config

            room_id = get_config("sage_global_room_id")
            if not room_id:
                return

            now = datetime.utcnow()
            failed = SageTeamBoard.query.filter(
                SageTeamBoard.status == "error",
                SageTeamBoard.retry_at <= now,
            ).all()

            from CTFd.models import Teams

            for record in failed:
                team = db.session.get(Teams, record.team_id)
                if team is None:
                    continue

                try:
                    board = client.create_board(f"Team: {team.name}", room_id)
                    board_id = board.get("_id") or board.get("id")

                    client.create_app(board_id, "Scoreboard", {
                        "teamId": team.id,
                        "teamName": team.name,
                    })

                    record.board_id = board_id
                    record.room_id = room_id
                    record.status = "ok"
                    record.retry_at = None
                    db.session.commit()
                    logger.info("Retry succeeded for team %d", team.id)

                except Exception:
                    record.retry_at = _next_retry(record.retry_at)
                    db.session.commit()
                    logger.warning(
                        "Retry failed for team %d, next at %s",
                        team.id, record.retry_at, exc_info=True,
                    )
