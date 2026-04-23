from datetime import datetime

from CTFd.models import db


class SageTeamBoard(db.Model):
    __tablename__ = "sage_team_boards"

    team_id = db.Column(
        db.Integer,
        db.ForeignKey("teams.id", ondelete="CASCADE"),
        primary_key=True,
    )
    board_id = db.Column(db.String(64), nullable=True)
    room_id = db.Column(db.String(64), nullable=True)
    status = db.Column(db.String(16), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    retry_at = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f"<SageTeamBoard team_id={self.team_id} status={self.status}>"
