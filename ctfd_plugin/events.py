"""SQLAlchemy event listeners for SAGE-3 integration.

Uses after_commit to avoid calling external APIs inside open transactions.
Calls to external APIs are dispatched in daemon threads to avoid blocking
the request/response cycle.
"""

import logging
import threading
from datetime import datetime, timedelta

from CTFd.models import db

from .models import SageTeamBoard
from .sage_client import get_sage_client

logger = logging.getLogger(__name__)


def on_team_created(app, team_id, team_name):
    """Handle a new team: create SAGE board + Scoreboard app."""
    with app.app_context():
        client = get_sage_client()
        if client is None:
            logger.warning("SAGE client not configured, skipping board creation for team %d", team_id)
            return

        from CTFd.utils import get_config

        room_id = get_config("sage_global_room_id")
        if not room_id:
            logger.warning("sage_global_room_id not set, skipping board creation")
            return

        try:
            board = client.create_board(f"Team: {team_name}", room_id)
            board_id = board.get("_id") or board.get("id")

            client.create_app(board_id, "Scoreboard", {
                "teamId": team_id,
                "teamName": team_name,
            })

            record = SageTeamBoard(
                team_id=team_id,
                board_id=board_id,
                room_id=room_id,
                status="ok",
            )
            db.session.add(record)
            db.session.commit()
            logger.info("Created SAGE board %s for team %d", board_id, team_id)

        except Exception:
            logger.exception("Failed to create SAGE board for team %d", team_id)
            record = SageTeamBoard(
                team_id=team_id,
                status="error",
                retry_at=datetime.utcnow() + timedelta(minutes=5),
            )
            db.session.add(record)
            db.session.commit()


def on_solve_created(app, team_id, challenge_name, category, value, solver_name):
    """Handle a new solve: push a Stickie note to team's SAGE board."""
    with app.app_context():
        client = get_sage_client()
        if client is None:
            return

        board_record = db.session.get(SageTeamBoard, team_id)
        if board_record is None or board_record.board_id is None:
            return

        try:
            time_str = datetime.utcnow().strftime('%H:%M')
            text = f"✓ {challenge_name} résolu par {solver_name} à {time_str}"
            client.create_app(board_record.board_id, "Stickie", {"text": text})
            logger.info("Pushed solve notification to board %s", board_record.board_id)
        except Exception:
            logger.warning("Failed to push solve to SAGE board for team %d", team_id, exc_info=True)


def _after_flush(session, flush_context):
    """Collect new Teams and Solves during flush for post-commit processing."""
    from CTFd.models import Teams, Solves

    if not hasattr(session, '_sage_pending_teams'):
        session._sage_pending_teams = []
    if not hasattr(session, '_sage_pending_solves'):
        session._sage_pending_solves = []

    for obj in session.new:
        if isinstance(obj, Teams):
            session._sage_pending_teams.append((obj.id, obj.name))
        elif isinstance(obj, Solves):
            session._sage_pending_solves.append({
                "team_id": obj.team_id,
                "challenge_id": obj.challenge_id,
                "user_id": obj.user_id,
            })


def register_events(app):
    """Register SQLAlchemy event listeners."""
    from sqlalchemy import event

    def _after_commit(session):
        """Process pending actions after successful commit."""
        teams = getattr(session, '_sage_pending_teams', [])
        solves = getattr(session, '_sage_pending_solves', [])
        session._sage_pending_teams = []
        session._sage_pending_solves = []

        from CTFd.models import Challenges, Users

        for team_id, team_name in teams:
            t = threading.Thread(
                target=on_team_created,
                args=(app, team_id, team_name),
                daemon=True,
            )
            t.start()

        for solve_info in solves:
            challenge = db.session.get(Challenges, solve_info["challenge_id"])
            user = db.session.get(Users, solve_info["user_id"])
            if challenge and user:
                t = threading.Thread(
                    target=on_solve_created,
                    args=(
                        app,
                        solve_info["team_id"],
                        challenge.name,
                        challenge.category,
                        challenge.value,
                        user.name,
                    ),
                    daemon=True,
                )
                t.start()

    # Clear pending lists on rollback so stale items don't fire on the next
    # successful commit (e.g. flush succeeded but the outer transaction rolled back).
    def _after_rollback(session):
        session._sage_pending_teams = []
        session._sage_pending_solves = []

    event.listen(db.session, "after_flush", _after_flush)
    event.listen(db.session, "after_commit", _after_commit)
    event.listen(db.session, "after_rollback", _after_rollback)
