"""API endpoints for SAGE-3 integration."""

import functools
import time

import requests as req_lib
from flask import Blueprint, jsonify, request

from CTFd.models import db
from CTFd.utils import get_config

sage_api = Blueprint("sage_api", __name__)

_rate_cache: dict = {}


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


def rate_limit(min_interval: float = 5.0):
    """Decorator that limits calls per IP to once every min_interval seconds."""
    def decorator(f):
        @functools.wraps(f)
        def decorated(*args, **kwargs):
            ip = request.remote_addr or "127.0.0.1"
            now = time.time()
            if now - _rate_cache.get(ip, 0) < min_interval:
                return jsonify({"error": "Rate limit exceeded"}), 429
            _rate_cache[ip] = now
            # Evict entries older than 2× the interval to prevent unbounded growth
            cutoff = now - min_interval * 2
            stale = [k for k, v in _rate_cache.items() if v < cutoff]
            for k in stale:
                del _rate_cache[k]
            return f(*args, **kwargs)
        return decorated
    return decorator


@sage_api.before_request
def handle_preflight():
    """Return 204 for CORS preflight OPTIONS requests."""
    if request.method == "OPTIONS":
        return "", 204


@sage_api.after_request
def add_cors(response):
    """Add CORS headers using configured SAGE server URL as origin."""
    origin = get_config("sage_server_url", "")
    if origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Headers"] = "X-SAGE-Token, Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return response


@sage_api.route("/scoreboard")
@sage_token_required
@rate_limit(min_interval=5.0)
def scoreboard():
    """Return all teams ordered by score with rank."""
    from CTFd.models import Teams, Solves

    teams = Teams.query.all()
    team_scores = []
    for team in teams:
        solve_count = Solves.query.filter_by(team_id=team.id).count()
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
        return jsonify({"success": True, "data": {"sage_connected": False, "boards_error": 0}})

    try:
        resp = req_lib.get(f"{client.base_url}/api/info", timeout=(5, 10))
        sage_ok = resp.status_code == 200
    except Exception:
        sage_ok = False

    from .models import SageTeamBoard
    errors = SageTeamBoard.query.filter_by(status="error").count()
    return jsonify({"success": True, "data": {"sage_connected": sage_ok, "boards_error": errors}})
