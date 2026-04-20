"""Tests for SageTeamBoard model."""

import pytest
from tests.conftest import db
from ctfd_plugin.models import SageTeamBoard


class TestSageTeamBoard:
    def test_create_and_read(self, app, teams_model):
        with app.app_context():
            team = teams_model(name="Alpha")
            db.session.add(team)
            db.session.flush()

            board = SageTeamBoard(team_id=team.id, status="pending")
            db.session.add(board)
            db.session.commit()

            result = db.session.get(SageTeamBoard, team.id)
            assert result.status == "pending"
            assert result.board_id is None

    def test_with_board_and_room(self, app, teams_model):
        with app.app_context():
            team = teams_model(name="Beta")
            db.session.add(team)
            db.session.flush()

            board = SageTeamBoard(
                team_id=team.id,
                board_id="sage-board-123",
                room_id="sage-room-456",
                status="ok",
            )
            db.session.add(board)
            db.session.commit()

            result = db.session.get(SageTeamBoard, team.id)
            assert result.board_id == "sage-board-123"
            assert result.room_id == "sage-room-456"
            assert result.status == "ok"

    def test_repr(self, app, teams_model):
        with app.app_context():
            team = teams_model(name="Gamma")
            db.session.add(team)
            db.session.flush()

            board = SageTeamBoard(team_id=team.id, status="error")
            db.session.add(board)
            db.session.commit()

            assert repr(board) == f"<SageTeamBoard team_id={team.id} status=error>"

    def test_cascade_delete(self, app, teams_model):
        with app.app_context():
            team = teams_model(name="Delta")
            db.session.add(team)
            db.session.flush()

            board = SageTeamBoard(team_id=team.id, status="ok")
            db.session.add(board)
            db.session.commit()

            team_id = team.id
            db.session.delete(team)
            db.session.commit()

            assert db.session.get(SageTeamBoard, team_id) is None

    def test_default_status(self, app, teams_model):
        with app.app_context():
            team = teams_model(name="Epsilon")
            db.session.add(team)
            db.session.flush()

            board = SageTeamBoard(team_id=team.id)
            db.session.add(board)
            db.session.commit()

            result = db.session.get(SageTeamBoard, team.id)
            assert result.status == "pending"
