"""SQLAlchemy event listeners for SAGE-3 integration.

Uses after_commit to avoid calling external APIs inside open transactions.
"""

import logging
from datetime import datetime, timedelta

from CTFd.models import db

from .models import SageTeamBoard
from .sage_client import get_sage_client

logger = logging.getLogger(__name__)

# Pending actions collected during flush, executed after commit
_pending_team_creates = []
_pending_solves = []


def on_team_created(team_id, team_name):
    """Handle a new team: create SAGE board + Scoreboard app."""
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

        # Create scoreboard app on the board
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


def on_solve_created(team_id, challenge_name, category, value, solver_name):
    """Handle a new solve: push a Stickie note to team's SAGE board."""
    client = get_sage_client()
    if client is None:
        return

    board_record = db.session.get(SageTeamBoard, team_id)
    if board_record is None or board_record.board_id is None:
        return

    try:
        text = f"Solved: {challenge_name} ({category}) — {value}pts by {solver_name}"
        client.create_app(board_record.board_id, "Stickie", {"text": text})
        logger.info("Pushed solve notification to board %s", board_record.board_id)
    except Exception:
        logger.warning("Failed to push solve to SAGE board for team %d", team_id, exc_info=True)


def _after_flush(session, flush_context):
    """Collect new Teams and Solves during flush for post-commit processing."""
    from CTFd.models import Teams, Solves

    for obj in session.new:
        if isinstance(obj, Teams):
            _pending_team_creates.append((obj.id, obj.name))
        elif isinstance(obj, Solves):
            _pending_solves.append({
                "team_id": obj.team_id,
                "challenge_id": obj.challenge_id,
                "user_id": obj.user_id,
            })


def _after_commit(session):
    """Process pending actions after successful commit."""
    global _pending_team_creates, _pending_solves

    teams = list(_pending_team_creates)
    solves = list(_pending_solves)
    _pending_team_creates.clear()
    _pending_solves.clear()

    from CTFd.models import Challenges, Users

    for team_id, team_name in teams:
        on_team_created(team_id, team_name)

    for solve_info in solves:
        challenge = db.session.get(Challenges, solve_info["challenge_id"])
        user = db.session.get(Users, solve_info["user_id"])
        if challenge and user:
            on_solve_created(
                solve_info["team_id"],
                challenge.name,
                challenge.category,
                challenge.value,
                user.name,
            )


def register_events(app):
    """Register SQLAlchemy event listeners."""
    from sqlalchemy import event

    event.listen(db.session, "after_flush", _after_flush)
    event.listen(db.session, "after_commit", _after_commit)
