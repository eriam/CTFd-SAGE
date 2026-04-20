"""API endpoints for SAGE-3 integration."""

import functools

from flask import Blueprint, jsonify, request

from CTFd.models import db
from CTFd.utils import get_config

sage_api = Blueprint("sage_api", __name__)


def sage_token_required(f):
    """Verify X-SAGE-Token header against configured sage_api_key."""

    @functools.wraps(f)
    def decorated(*args, **kwargs):
        expected = get_config("sage_api_key")
        if not expected:
            return jsonify({"error": "SAGE API key not configured"}), 500
        token = request.headers.get("X-SAGE-Token")
        if token != expected:
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)

    return decorated


@sage_api.route("/scoreboard")
@sage_token_required
def scoreboard():
    """Return all teams ordered by score with rank."""
    from CTFd.models import Teams, Solves

    teams = Teams.query.all()
    team_scores = []
    for team in teams:
        solve_count = Solves.query.filter_by(team_id=team.id).count()
        # Sum challenge values for this team's solves
        from CTFd.models import Challenges

        solves = (
            db.session.query(db.func.coalesce(db.func.sum(Challenges.value), 0))
            .join(Solves, Solves.challenge_id == Challenges.id)
            .filter(Solves.team_id == team.id)
            .scalar()
        )
        team_scores.append({
            "team_id": team.id,
            "name": team.name,
            "score": solves or 0,
            "solves": solve_count,
        })

    team_scores.sort(key=lambda t: (-t["score"], t["name"]))
    for i, ts in enumerate(team_scores, 1):
        ts["rank"] = i

    return jsonify(team_scores)


@sage_api.route("/teams/<int:team_id>/solves")
@sage_token_required
def team_solves(team_id):
    """Return a team's solves with challenge details."""
    from CTFd.models import Solves, Challenges, Users

    solves = (
        db.session.query(Solves, Challenges, Users)
        .join(Challenges, Solves.challenge_id == Challenges.id)
        .join(Users, Solves.user_id == Users.id)
        .filter(Solves.team_id == team_id)
        .order_by(Solves.date.desc())
        .all()
    )

    result = []
    for solve, challenge, user in solves:
        result.append({
            "challenge": challenge.name,
            "category": challenge.category,
            "value": challenge.value,
            "user": user.name,
            "date": solve.date.isoformat() if solve.date else None,
        })

    return jsonify(result)


@sage_api.route("/status")
@sage_token_required
def status():
    """Return SAGE-3 connectivity status."""
    from .sage_client import get_sage_client

    client = get_sage_client()
    if client is None:
        return jsonify({"status": "unconfigured", "server": None})

    return jsonify({
        "status": "configured",
        "server": client.base_url,
    })
