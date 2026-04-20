# CTFd SAGE-3 Plugin — Implementation Plan (Plan A)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a CTFd plugin (Python/Flask) that auto-creates a SAGE-3 board per team, pushes solve notifications as Stickies, and exposes a JSON API consumed by the SAGE scoreboard app.

**Architecture:** SQLAlchemy `after_insert` events on `Teams` and `Solves` trigger background threads that call the SAGE-3 REST API (Bearer JWT). Failed operations are retried by a daemon thread every 5 minutes. A Flask blueprint exposes read-only JSON endpoints protected by `X-SAGE-Token`.

**Tech Stack:** Python 3.10+, Flask (via CTFd), SQLAlchemy, `requests`, pytest, `pytest-mock`

**Spec:** `docs/superpowers/specs/2026-04-05-ctfd-sage3-plugin-design.md`

---

## File Map

| File | Responsibility |
|---|---|
| `ctfd_plugin/__init__.py` | `load(app)` — wires models, events, blueprints, retry worker |
| `ctfd_plugin/config.json` | Plugin metadata for CTFd admin menu |
| `ctfd_plugin/requirements.txt` | `requests` dependency |
| `ctfd_plugin/models.py` | `SageTeamBoard` SQLAlchemy model |
| `ctfd_plugin/sage_client.py` | HTTP client wrapping SAGE-3 REST API |
| `ctfd_plugin/events.py` | SQLAlchemy `after_insert` listeners |
| `ctfd_plugin/retry.py` | Background daemon thread for failed board creations |
| `ctfd_plugin/api.py` | Flask blueprint: `/api/sage/*` (read-only, X-SAGE-Token) |
| `ctfd_plugin/admin.py` | Flask blueprint: `/admin/sage` config page |
| `ctfd_plugin/templates/admin/sage/config.html` | Admin config Jinja2 template |
| `conftest.py` (root) | sys.path setup for pytest |
| `tests/ctfd_plugin/conftest.py` | CTFd test app fixture |
| `tests/ctfd_plugin/test_models.py` | SageTeamBoard model tests |
| `tests/ctfd_plugin/test_sage_client.py` | SageClient unit tests (mocked HTTP) |
| `tests/ctfd_plugin/test_events.py` | Event handler tests (mocked SageClient) |
| `tests/ctfd_plugin/test_retry.py` | RetryWorker tests (mocked SageClient) |
| `tests/ctfd_plugin/test_api.py` | API endpoint tests (Flask test client) |

---

## Task 1: Project Scaffolding

**Files:**
- Create: `ctfd_plugin/__init__.py`
- Create: `ctfd_plugin/config.json`
- Create: `ctfd_plugin/requirements.txt`
- Create: `conftest.py`
- Create: `pyproject.toml`

- [ ] **Step 1: Create directory structure**

```bash
mkdir -p ctfd_plugin/templates/admin/sage
mkdir -p tests/ctfd_plugin
```

- [ ] **Step 2: Create `ctfd_plugin/config.json`**

```json
{
  "name": "SAGE-3 Wall Integration",
  "route": "/admin/sage"
}
```

- [ ] **Step 3: Create `ctfd_plugin/requirements.txt`**

```
requests>=2.28.0
```

- [ ] **Step 4: Create `ctfd_plugin/__init__.py` (skeleton)**

```python
def load(app):
    pass
```

- [ ] **Step 5: Create root `conftest.py` so pytest finds `ctfd_plugin`**

```python
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
```

- [ ] **Step 6: Create `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.backends.legacy:build"

[project]
name = "ctfd-sage-plugin"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = ["requests>=2.28.0"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

- [ ] **Step 7: Verify CTFd is importable**

```bash
python -c "from CTFd import create_app; print('CTFd OK')"
```

Expected: `CTFd OK`

- [ ] **Step 8: Commit**

```bash
git init
git add ctfd_plugin/ tests/ conftest.py pyproject.toml
git commit -m "chore: scaffold CTFd plugin structure"
```

---

## Task 2: SageTeamBoard Model

**Files:**
- Create: `ctfd_plugin/models.py`
- Create: `tests/ctfd_plugin/conftest.py`
- Create: `tests/ctfd_plugin/test_models.py`

- [ ] **Step 1: Write failing test**

`tests/ctfd_plugin/test_models.py`:
```python
import pytest
from datetime import datetime

def test_sageteamboard_create(db):
    from ctfd_plugin.models import SageTeamBoard
    entry = SageTeamBoard(team_id=1, status='pending')
    db.session.add(entry)
    db.session.commit()
    found = SageTeamBoard.query.filter_by(team_id=1).first()
    assert found is not None
    assert found.status == 'pending'
    assert found.board_id is None
    assert found.created_at is not None

def test_sageteamboard_ok_status(db):
    from ctfd_plugin.models import SageTeamBoard
    entry = SageTeamBoard(
        team_id=2,
        board_id='abc-123',
        room_id='room-456',
        status='ok',
    )
    db.session.add(entry)
    db.session.commit()
    found = SageTeamBoard.query.filter_by(team_id=2).first()
    assert found.board_id == 'abc-123'
    assert found.status == 'ok'

def test_sageteamboard_error_with_retry(db):
    from ctfd_plugin.models import SageTeamBoard
    retry_time = datetime(2026, 4, 5, 12, 0, 0)
    entry = SageTeamBoard(team_id=3, status='error', retry_at=retry_time)
    db.session.add(entry)
    db.session.commit()
    found = SageTeamBoard.query.filter_by(team_id=3).first()
    assert found.status == 'error'
    assert found.retry_at == retry_time
```

- [ ] **Step 2: Create `tests/ctfd_plugin/conftest.py`**

```python
import pytest
from CTFd import create_app
from CTFd.models import db as _db

@pytest.fixture(scope='module')
def app():
    app = create_app({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite://',
        'WTF_CSRF_ENABLED': False,
        'SECRET_KEY': 'test-secret',
        'SERVER_NAME': 'localhost',
    })
    with app.app_context():
        _db.create_all()
        from ctfd_plugin.models import SageTeamBoard
        _db.create_all()
        yield app

@pytest.fixture
def db(app):
    with app.app_context():
        yield _db
        _db.session.rollback()
        from ctfd_plugin.models import SageTeamBoard
        SageTeamBoard.query.delete()
        _db.session.commit()

@pytest.fixture
def client(app):
    return app.test_client()
```

- [ ] **Step 3: Run failing test**

```bash
pytest tests/ctfd_plugin/test_models.py -v
```

Expected: `ImportError: cannot import name 'SageTeamBoard'`

- [ ] **Step 4: Create `ctfd_plugin/models.py`**

```python
from datetime import datetime
from CTFd.models import db


class SageTeamBoard(db.Model):
    __tablename__ = 'sage_team_boards'

    team_id = db.Column(
        db.Integer,
        db.ForeignKey('teams.id', ondelete='CASCADE'),
        primary_key=True,
    )
    board_id = db.Column(db.String(64), nullable=True)
    room_id = db.Column(db.String(64), nullable=True)
    status = db.Column(db.String(16), default='pending')  # pending | ok | error
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    retry_at = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f'<SageTeamBoard team_id={self.team_id} status={self.status}>'
```

- [ ] **Step 5: Run tests — expect PASS**

```bash
pytest tests/ctfd_plugin/test_models.py -v
```

Expected: 3 passed

- [ ] **Step 6: Commit**

```bash
git add ctfd_plugin/models.py tests/ctfd_plugin/
git commit -m "feat: add SageTeamBoard model"
```

---

## Task 3: SAGE-3 HTTP Client

**Files:**
- Create: `ctfd_plugin/sage_client.py`
- Create: `tests/ctfd_plugin/test_sage_client.py`

- [ ] **Step 1: Write failing tests**

`tests/ctfd_plugin/test_sage_client.py`:
```python
import pytest
from unittest.mock import patch, MagicMock

MOCK_CONFIG = {
    'sage_server_url': 'https://sage3.test',
    'sage_service_token': 'test-jwt-token',
}

def mock_get_config(key, default=''):
    return MOCK_CONFIG.get(key, default)


class TestSageClientCreateBoard:
    def test_returns_board_data(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'message': 'ok',
            'data': [{'_id': 'board-uuid-123', 'data': {'name': 'Team A'}}],
        }
        mock_response.raise_for_status = MagicMock()

        with patch('ctfd_plugin.sage_client.requests.post', return_value=mock_response) as mock_post, \
             patch('ctfd_plugin.sage_client.get_config', side_effect=mock_get_config):
            from ctfd_plugin.sage_client import SageClient
            client = SageClient()
            result = client.create_board('Team A', 'room-001', 'owner-001')

        assert result['_id'] == 'board-uuid-123'
        called_url = mock_post.call_args[0][0]
        assert called_url == 'https://sage3.test/api/boards'
        headers = mock_post.call_args[1]['headers']
        assert headers['Authorization'] == 'Bearer test-jwt-token'

    def test_raises_on_api_error(self):
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {'success': False, 'message': 'Room not found'}

        with patch('ctfd_plugin.sage_client.requests.post', return_value=mock_response), \
             patch('ctfd_plugin.sage_client.get_config', side_effect=mock_get_config):
            from ctfd_plugin.sage_client import SageClient
            client = SageClient()
            with pytest.raises(RuntimeError, match='Room not found'):
                client.create_board('Team A', 'bad-room', 'owner-001')


class TestSageClientCreateStickie:
    def test_sends_correct_payload(self):
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {
            'success': True,
            'data': [{'_id': 'app-uuid-456'}],
        }

        with patch('ctfd_plugin.sage_client.requests.post', return_value=mock_response) as mock_post, \
             patch('ctfd_plugin.sage_client.get_config', side_effect=mock_get_config):
            from ctfd_plugin.sage_client import SageClient
            client = SageClient()
            client.create_stickie('board-001', 'room-001', '✓ Challenge résolu', color='green')

        payload = mock_post.call_args[1]['json']
        assert payload['type'] == 'Stickie'
        assert payload['boardId'] == 'board-001'
        assert payload['state']['text'] == '✓ Challenge résolu'
        assert payload['state']['color'] == 'green'


class TestSageClientCreatePluginApp:
    def test_sends_correct_payload(self):
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {
            'success': True,
            'data': [{'_id': 'app-uuid-789'}],
        }

        with patch('ctfd_plugin.sage_client.requests.post', return_value=mock_response) as mock_post, \
             patch('ctfd_plugin.sage_client.get_config', side_effect=mock_get_config):
            from ctfd_plugin.sage_client import SageClient
            client = SageClient()
            client.create_plugin_app(
                board_id='board-001',
                room_id='room-001',
                plugin_name='CTFd-Scoreboard',
                ctfd_url='https://ctf.test',
                api_token='api-key-xyz',
            )

        payload = mock_post.call_args[1]['json']
        assert payload['type'] == 'PluginApp'
        assert payload['state']['pluginName'] == 'CTFd-Scoreboard'
        assert payload['state']['ctfd_url'] == 'https://ctf.test'
        assert payload['state']['api_token'] == 'api-key-xyz'
```

- [ ] **Step 2: Run — expect ImportError**

```bash
pytest tests/ctfd_plugin/test_sage_client.py -v
```

Expected: `ImportError: cannot import name 'SageClient'`

- [ ] **Step 3: Create `ctfd_plugin/sage_client.py`**

```python
import requests
from CTFd.utils import get_config


class SageClient:
    def __init__(self):
        self.base_url = get_config('sage_server_url', '').rstrip('/')
        self.token = get_config('sage_service_token', '')

    def _headers(self) -> dict:
        return {
            'Authorization': f'Bearer {self.token}',
            'Content-Type': 'application/json',
        }

    def _post(self, path: str, payload: dict) -> dict:
        resp = requests.post(
            f'{self.base_url}{path}',
            headers=self._headers(),
            json=payload,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get('success'):
            raise RuntimeError(data.get('message', 'SAGE-3 API error'))
        return data['data'][0]

    def create_board(self, name: str, room_id: str, owner_id: str) -> dict:
        return self._post('/api/boards', {
            'name': name,
            'description': f'CTFd board for team {name}',
            'color': 'blue',
            'roomId': room_id,
            'ownerId': owner_id,
            'isPrivate': False,
        })

    def create_stickie(
        self, board_id: str, room_id: str, text: str, color: str = 'green'
    ) -> dict:
        return self._post('/api/apps', {
            'title': 'CTFd Notification',
            'roomId': room_id,
            'boardId': board_id,
            'position': {'x': 0, 'y': 0, 'z': 0},
            'size': {'width': 400, 'height': 200, 'depth': 0},
            'rotation': 0,
            'type': 'Stickie',
            'state': {
                'text': text,
                'fontSize': 24,
                'color': color,
                'lock': False,
                'sources': [],
                'executeInfo': {'executeFunc': '', 'params': {}},
            },
            'raised': False,
            'dragging': False,
            'pinned': True,
        })

    def create_plugin_app(
        self,
        board_id: str,
        room_id: str,
        plugin_name: str,
        ctfd_url: str,
        api_token: str,
    ) -> dict:
        return self._post('/api/apps', {
            'title': 'CTFd Scoreboard',
            'roomId': room_id,
            'boardId': board_id,
            'position': {'x': 0, 'y': 0, 'z': 0},
            'size': {'width': 800, 'height': 600, 'depth': 0},
            'rotation': 0,
            'type': 'PluginApp',
            'state': {
                'pluginName': plugin_name,
                'ctfd_url': ctfd_url,
                'api_token': api_token,
                'refresh_interval': 30,
                'mode': 'global',
            },
            'raised': False,
            'dragging': False,
            'pinned': True,
        })
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/ctfd_plugin/test_sage_client.py -v
```

Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add ctfd_plugin/sage_client.py tests/ctfd_plugin/test_sage_client.py
git commit -m "feat: add SAGE-3 HTTP client"
```

---

## Task 4: Event Listeners

**Files:**
- Create: `ctfd_plugin/events.py`
- Create: `tests/ctfd_plugin/test_events.py`

- [ ] **Step 1: Write failing tests**

`tests/ctfd_plugin/test_events.py`:
```python
import pytest
from unittest.mock import patch, MagicMock, call
from datetime import datetime


class TestOnTeamCreated:
    def test_creates_board_and_stores_entry(self, app):
        from ctfd_plugin.events import _create_board_for_team
        from ctfd_plugin.models import SageTeamBoard
        from CTFd.models import db

        mock_client = MagicMock()
        mock_client.create_board.return_value = {'_id': 'board-uuid-001'}
        mock_client.create_plugin_app.return_value = {'_id': 'app-uuid-001'}

        config_map = {
            'sage_global_room_id': 'room-001',
            'sage_service_owner_id': 'owner-001',
            'ctfd_url': 'https://ctf.test',
            'sage_api_key': 'api-key-xyz',
            'sage_plugin_name': 'CTFd-Scoreboard',
        }

        with app.app_context():
            with patch('ctfd_plugin.events.SageClient', return_value=mock_client), \
                 patch('ctfd_plugin.events.get_config', side_effect=lambda k, d='': config_map.get(k, d)):
                _create_board_for_team(app, team_id=42, team_name='Team Alpha')

            entry = SageTeamBoard.query.filter_by(team_id=42).first()
            assert entry is not None
            assert entry.board_id == 'board-uuid-001'
            assert entry.status == 'ok'
            mock_client.create_board.assert_called_once_with('Team Alpha', 'room-001', 'owner-001')

    def test_sets_error_status_on_failure(self, app):
        from ctfd_plugin.events import _create_board_for_team
        from ctfd_plugin.models import SageTeamBoard
        from CTFd.models import db

        mock_client = MagicMock()
        mock_client.create_board.side_effect = RuntimeError('SAGE unreachable')

        config_map = {
            'sage_global_room_id': 'room-001',
            'sage_service_owner_id': 'owner-001',
        }

        with app.app_context():
            with patch('ctfd_plugin.events.SageClient', return_value=mock_client), \
                 patch('ctfd_plugin.events.get_config', side_effect=lambda k, d='': config_map.get(k, d)):
                _create_board_for_team(app, team_id=43, team_name='Team Beta')

            entry = SageTeamBoard.query.filter_by(team_id=43).first()
            assert entry is not None
            assert entry.status == 'error'
            assert entry.retry_at is not None


class TestOnSolveCreated:
    def test_creates_stickie_on_team_board(self, app):
        from ctfd_plugin.events import _create_solve_stickie
        from ctfd_plugin.models import SageTeamBoard
        from CTFd.models import db

        # Pre-create a board entry
        with app.app_context():
            entry = SageTeamBoard(
                team_id=10, board_id='board-001', room_id='room-001', status='ok'
            )
            db.session.add(entry)
            db.session.commit()

        mock_client = MagicMock()
        mock_client.create_stickie.return_value = {'_id': 'stickie-001'}

        with app.app_context():
            with patch('ctfd_plugin.events.SageClient', return_value=mock_client):
                _create_solve_stickie(
                    app,
                    team_id=10,
                    challenge_name='Web 100',
                    user_name='alice',
                    solve_date=datetime(2026, 4, 5, 14, 30, 0),
                )

        mock_client.create_stickie.assert_called_once()
        text_arg = mock_client.create_stickie.call_args[1]['text']
        assert 'Web 100' in text_arg
        assert 'alice' in text_arg
        assert '14:30' in text_arg

    def test_no_stickie_if_no_board(self, app):
        from ctfd_plugin.events import _create_solve_stickie
        mock_client = MagicMock()

        with app.app_context():
            with patch('ctfd_plugin.events.SageClient', return_value=mock_client):
                _create_solve_stickie(
                    app,
                    team_id=999,
                    challenge_name='Rev 200',
                    user_name='bob',
                    solve_date=None,
                )

        mock_client.create_stickie.assert_not_called()
```

- [ ] **Step 2: Run — expect ImportError**

```bash
pytest tests/ctfd_plugin/test_events.py -v
```

Expected: `ImportError: cannot import name '_create_board_for_team'`

- [ ] **Step 3: Create `ctfd_plugin/events.py`**

```python
import logging
import threading
from datetime import datetime, timedelta

from sqlalchemy import event as sqla_event
from CTFd.utils import get_config

logger = logging.getLogger('ctfd_sage')


# ---------------------------------------------------------------------------
# Internal async workers (called in background threads)
# ---------------------------------------------------------------------------

def _create_board_for_team(app, team_id: int, team_name: str) -> None:
    """Create a SAGE-3 board for a team. Runs in a background thread."""
    from CTFd.models import db
    from ctfd_plugin.models import SageTeamBoard
    from ctfd_plugin.sage_client import SageClient

    with app.app_context():
        entry = SageTeamBoard(team_id=team_id, status='pending')
        db.session.add(entry)
        db.session.commit()

        try:
            client = SageClient()
            room_id = get_config('sage_global_room_id', '')
            owner_id = get_config('sage_service_owner_id', '')

            board = client.create_board(team_name, room_id, owner_id)
            entry.board_id = board['_id']
            entry.room_id = room_id
            entry.status = 'ok'
            db.session.commit()

            ctfd_url = get_config('ctfd_url', '')
            api_token = get_config('sage_api_key', '')
            plugin_name = get_config('sage_plugin_name', 'CTFd-Scoreboard')
            client.create_plugin_app(
                board_id=board['_id'],
                room_id=room_id,
                plugin_name=plugin_name,
                ctfd_url=ctfd_url,
                api_token=api_token,
            )
        except Exception as exc:
            logger.error('SAGE: board creation failed for team %d: %s', team_id, exc)
            entry.status = 'error'
            entry.retry_at = datetime.utcnow() + timedelta(minutes=5)
            db.session.commit()


def _create_solve_stickie(
    app,
    team_id: int,
    challenge_name: str,
    user_name: str,
    solve_date,
) -> None:
    """Push a Stickie to the team's board. Runs in a background thread."""
    from ctfd_plugin.models import SageTeamBoard
    from ctfd_plugin.sage_client import SageClient

    with app.app_context():
        board_entry = SageTeamBoard.query.filter_by(
            team_id=team_id, status='ok'
        ).first()
        if not board_entry:
            return

        time_str = solve_date.strftime('%H:%M') if solve_date else ''
        text = f'✓ {challenge_name} résolu par {user_name}'
        if time_str:
            text += f' à {time_str}'

        try:
            client = SageClient()
            client.create_stickie(
                board_id=board_entry.board_id,
                room_id=board_entry.room_id,
                text=text,
                color='green',
            )
        except Exception as exc:
            logger.error('SAGE: stickie creation failed for team %d: %s', team_id, exc)


# ---------------------------------------------------------------------------
# SQLAlchemy event hooks
# ---------------------------------------------------------------------------

def register_events(app) -> None:
    from CTFd.models import Teams, Solves, Challenges, Users

    @sqla_event.listens_for(Teams, 'after_insert')
    def on_team_created(mapper, connection, target):
        t = threading.Thread(
            target=_create_board_for_team,
            args=(app, target.id, target.name),
            daemon=True,
        )
        t.start()

    @sqla_event.listens_for(Solves, 'after_insert')
    def on_solve_created(mapper, connection, target):
        from CTFd.models import db, Challenges, Users
        with app.app_context():
            challenge = Challenges.query.get(target.challenge_id)
            user = Users.query.get(target.user_id)
            if not challenge or not user:
                return
        t = threading.Thread(
            target=_create_solve_stickie,
            args=(app, target.team_id, challenge.name, user.name, target.date),
            daemon=True,
        )
        t.start()
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/ctfd_plugin/test_events.py -v
```

Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add ctfd_plugin/events.py tests/ctfd_plugin/test_events.py
git commit -m "feat: add SQLAlchemy event listeners for team/solve"
```

---

## Task 5: Retry Worker

**Files:**
- Create: `ctfd_plugin/retry.py`
- Create: `tests/ctfd_plugin/test_retry.py`

- [ ] **Step 1: Write failing test**

`tests/ctfd_plugin/test_retry.py`:
```python
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta


def test_retry_processes_error_entries(app):
    from ctfd_plugin.retry import RetryWorker
    from ctfd_plugin.models import SageTeamBoard
    from CTFd.models import db, Teams

    with app.app_context():
        # Create a fake team
        team = Teams(name='Retry Team', email='retry@test.com', password='x')
        db.session.add(team)
        db.session.commit()

        # Simulate a failed board entry
        entry = SageTeamBoard(
            team_id=team.id,
            status='error',
            retry_at=datetime(2020, 1, 1),  # far in the past → due now
        )
        db.session.add(entry)
        db.session.commit()

    mock_client = MagicMock()
    mock_client.create_board.return_value = {'_id': 'board-retry-001'}
    mock_client.create_plugin_app.return_value = {'_id': 'app-retry-001'}

    config_map = {
        'sage_global_room_id': 'room-001',
        'sage_service_owner_id': 'owner-001',
        'ctfd_url': 'https://ctf.test',
        'sage_api_key': 'api-key-xyz',
        'sage_plugin_name': 'CTFd-Scoreboard',
    }

    with app.app_context():
        with patch('ctfd_plugin.retry.SageClient', return_value=mock_client), \
             patch('ctfd_plugin.retry.get_config', side_effect=lambda k, d='': config_map.get(k, d)):
            worker = RetryWorker(app)
            worker._process_pending()

        from CTFd.models import db
        db.session.expire_all()
        from ctfd_plugin.models import SageTeamBoard
        updated = SageTeamBoard.query.filter_by(team_id=team.id).first()
        assert updated.status == 'ok'
        assert updated.board_id == 'board-retry-001'


def test_retry_reschedules_on_failure(app):
    from ctfd_plugin.retry import RetryWorker
    from ctfd_plugin.models import SageTeamBoard
    from CTFd.models import db, Teams

    with app.app_context():
        team = Teams(name='Retry Fail Team', email='rf@test.com', password='x')
        db.session.add(team)
        db.session.commit()

        entry = SageTeamBoard(
            team_id=team.id,
            status='error',
            retry_at=datetime(2020, 1, 1),
        )
        db.session.add(entry)
        db.session.commit()

    mock_client = MagicMock()
    mock_client.create_board.side_effect = RuntimeError('still down')

    with app.app_context():
        with patch('ctfd_plugin.retry.SageClient', return_value=mock_client), \
             patch('ctfd_plugin.retry.get_config', return_value=''):
            worker = RetryWorker(app)
            worker._process_pending()

        db.session.expire_all()
        updated = SageTeamBoard.query.filter_by(team_id=team.id).first()
        assert updated.status == 'error'
        assert updated.retry_at > datetime.utcnow()
```

- [ ] **Step 2: Run — expect ImportError**

```bash
pytest tests/ctfd_plugin/test_retry.py -v
```

Expected: `ImportError: cannot import name 'RetryWorker'`

- [ ] **Step 3: Create `ctfd_plugin/retry.py`**

```python
import logging
import threading
from datetime import datetime, timedelta

from CTFd.utils import get_config

logger = logging.getLogger('ctfd_sage')


class RetryWorker:
    INTERVAL = 300  # 5 minutes

    def __init__(self, app):
        self.app = app
        self._timer = None

    def start(self) -> None:
        self._schedule()

    def stop(self) -> None:
        if self._timer:
            self._timer.cancel()

    def _schedule(self) -> None:
        self._timer = threading.Timer(self.INTERVAL, self._run)
        self._timer.daemon = True
        self._timer.start()

    def _run(self) -> None:
        with self.app.app_context():
            self._process_pending()
        self._schedule()

    def _process_pending(self) -> None:
        from CTFd.models import db, Teams
        from ctfd_plugin.models import SageTeamBoard
        from ctfd_plugin.sage_client import SageClient

        now = datetime.utcnow()
        pending = SageTeamBoard.query.filter(
            SageTeamBoard.status.in_(['pending', 'error']),
            db.or_(
                SageTeamBoard.retry_at.is_(None),
                SageTeamBoard.retry_at <= now,
            ),
        ).all()

        for entry in pending:
            team = Teams.query.get(entry.team_id)
            if not team:
                continue
            try:
                client = SageClient()
                room_id = get_config('sage_global_room_id', '')
                owner_id = get_config('sage_service_owner_id', '')

                board = client.create_board(team.name, room_id, owner_id)
                entry.board_id = board['_id']
                entry.room_id = room_id
                entry.status = 'ok'
                entry.retry_at = None
                db.session.commit()

                ctfd_url = get_config('ctfd_url', '')
                api_token = get_config('sage_api_key', '')
                plugin_name = get_config('sage_plugin_name', 'CTFd-Scoreboard')
                client.create_plugin_app(
                    board_id=board['_id'],
                    room_id=room_id,
                    plugin_name=plugin_name,
                    ctfd_url=ctfd_url,
                    api_token=api_token,
                )
                logger.info('SAGE retry: board created for team %d', entry.team_id)
            except Exception as exc:
                logger.error('SAGE retry: failed for team %d: %s', entry.team_id, exc)
                entry.status = 'error'
                entry.retry_at = now + timedelta(minutes=5)
                db.session.commit()
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/ctfd_plugin/test_retry.py -v
```

Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add ctfd_plugin/retry.py tests/ctfd_plugin/test_retry.py
git commit -m "feat: add retry worker for failed board creations"
```

---

## Task 6: Public API Endpoints

**Files:**
- Create: `ctfd_plugin/api.py`
- Create: `tests/ctfd_plugin/test_api.py`

- [ ] **Step 1: Write failing tests**

`tests/ctfd_plugin/test_api.py`:
```python
import pytest
import json
from unittest.mock import patch
from CTFd.models import db, Teams, Users


def make_team(name, score=0):
    t = Teams(name=name, email=f'{name}@test.com', password='x', score=score)
    db.session.add(t)
    db.session.commit()
    return t


def test_scoreboard_requires_api_key(app, client):
    with app.app_context():
        resp = client.get('/api/sage/scoreboard')
        assert resp.status_code == 401


def test_scoreboard_returns_teams(app, client):
    with app.app_context():
        from CTFd.utils import set_config
        set_config('sage_api_key', 'test-key-abc')
        make_team('Alpha', score=300)
        make_team('Beta', score=100)

    resp = client.get(
        '/api/sage/scoreboard',
        headers={'X-SAGE-Token': 'test-key-abc'},
    )
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data['success'] is True
    names = [t['name'] for t in data['data']]
    assert 'Alpha' in names
    assert data['data'][0]['score'] >= data['data'][1]['score']


def test_scoreboard_rate_limit(app, client):
    with app.app_context():
        from CTFd.utils import set_config
        set_config('sage_api_key', 'test-key-rate')

    # First request should pass
    r1 = client.get('/api/sage/scoreboard', headers={'X-SAGE-Token': 'test-key-rate'})
    assert r1.status_code == 200

    # Immediate second request from same IP should be rate-limited
    r2 = client.get('/api/sage/scoreboard', headers={'X-SAGE-Token': 'test-key-rate'})
    assert r2.status_code == 429


def test_team_solves_requires_api_key(app, client):
    resp = client.get('/api/sage/teams/1/solves')
    assert resp.status_code == 401


def test_status_endpoint(app, client):
    with app.app_context():
        from CTFd.utils import set_config
        set_config('sage_api_key', 'test-key-status')
        set_config('sage_server_url', 'https://sage3.test')

    with patch('ctfd_plugin.api.requests.get') as mock_get:
        mock_get.return_value.status_code = 200
        resp = client.get('/api/sage/status', headers={'X-SAGE-Token': 'test-key-status'})

    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert 'sage_connected' in data['data']
```

- [ ] **Step 2: Run — expect ImportError**

```bash
pytest tests/ctfd_plugin/test_api.py -v
```

Expected: test collection fails

- [ ] **Step 3: Create `ctfd_plugin/api.py`**

```python
import time
from functools import wraps

import requests
from flask import Blueprint, abort, jsonify, request

from CTFd.models import Solves, Teams, Users, Challenges, db
from CTFd.utils import get_config

from .models import SageTeamBoard

sage_api = Blueprint('sage_api', __name__)

# In-memory rate limit cache: {ip: last_request_timestamp}
_rate_cache: dict = {}


def require_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        expected = get_config('sage_api_key', '')
        if not expected or request.headers.get('X-SAGE-Token', '') != expected:
            abort(401)
        return f(*args, **kwargs)
    return decorated


def rate_limit(min_interval: float = 5.0):
    """Allow at most one request per min_interval seconds per IP."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            ip = request.remote_addr or '127.0.0.1'
            now = time.time()
            if now - _rate_cache.get(ip, 0) < min_interval:
                abort(429)
            _rate_cache[ip] = now
            return f(*args, **kwargs)
        return decorated
    return decorator


@sage_api.route('/api/sage/scoreboard', methods=['GET'])
@require_api_key
@rate_limit()
def scoreboard():
    teams = (
        Teams.query
        .filter(Teams.hidden == False)
        .order_by(Teams.score.desc())
        .all()
    )
    data = []
    for rank, team in enumerate(teams, 1):
        solves_count = Solves.query.filter_by(team_id=team.id).count()
        data.append({
            'rank': rank,
            'team_id': team.id,
            'name': team.name,
            'score': team.score,
            'solves': solves_count,
        })
    return jsonify({'success': True, 'data': data})


@sage_api.route('/api/sage/teams/<int:team_id>/solves', methods=['GET'])
@require_api_key
def team_solves(team_id: int):
    rows = (
        db.session.query(Solves, Challenges, Users)
        .join(Challenges, Solves.challenge_id == Challenges.id)
        .join(Users, Solves.user_id == Users.id)
        .filter(Solves.team_id == team_id)
        .order_by(Solves.date.desc())
        .all()
    )
    data = [
        {
            'challenge': row.Challenges.name,
            'category': row.Challenges.category,
            'value': row.Challenges.value,
            'user': row.Users.name,
            'date': row.Solves.date.isoformat() if row.Solves.date else None,
        }
        for row in rows
    ]
    return jsonify({'success': True, 'data': data})


@sage_api.route('/api/sage/status', methods=['GET'])
@require_api_key
def status():
    sage_url = get_config('sage_server_url', '').rstrip('/')
    try:
        resp = requests.get(f'{sage_url}/api/info', timeout=5)
        sage_ok = resp.status_code == 200
    except Exception:
        sage_ok = False

    errors = SageTeamBoard.query.filter_by(status='error').count()
    return jsonify({
        'success': True,
        'data': {
            'sage_connected': sage_ok,
            'boards_error': errors,
        },
    })
```

- [ ] **Step 4: Register blueprint in `__init__.py` for tests to pick it up**

Update `ctfd_plugin/__init__.py`:
```python
from .api import sage_api


def load(app):
    from CTFd.models import db
    from .models import SageTeamBoard
    db.create_all()

    # CORS: only allow requests from the configured SAGE-3 origin
    from CTFd.utils import get_config
    try:
        from flask_cors import CORS
        sage_origin = get_config('sage_server_url', '*')
        CORS(app, resources={r'/api/sage/*': {'origins': sage_origin}})
    except ImportError:
        pass  # flask-cors optional; rely on network-level restriction

    app.register_blueprint(sage_api)
```

Also add `flask-cors>=4.0.0` to `ctfd_plugin/requirements.txt`:
```
requests>=2.28.0
flask-cors>=4.0.0
```

- [ ] **Step 5: Run tests — expect PASS**

```bash
pytest tests/ctfd_plugin/test_api.py -v
```

Expected: 5 passed

- [ ] **Step 6: Commit**

```bash
git add ctfd_plugin/api.py ctfd_plugin/__init__.py tests/ctfd_plugin/test_api.py
git commit -m "feat: add /api/sage/* read-only endpoints"
```

---

## Task 7: Admin Panel

**Files:**
- Create: `ctfd_plugin/admin.py`
- Create: `ctfd_plugin/templates/admin/sage/config.html`

No unit tests — UI-only. Manual verification via browser.

- [ ] **Step 1: Create `ctfd_plugin/admin.py`**

```python
from flask import Blueprint, redirect, render_template, request, url_for

from CTFd.utils import get_config, set_config
from CTFd.utils.decorators import admins_only

from .models import SageTeamBoard

sage_admin = Blueprint('sage_admin', __name__, template_folder='templates')

_KEYS = [
    'sage_server_url',
    'sage_service_token',
    'sage_service_owner_id',
    'sage_api_key',
    'sage_global_room_id',
    'sage_global_board_id',
    'sage_plugin_name',
    'ctfd_url',
]


@sage_admin.route('/admin/sage', methods=['GET', 'POST'])
@admins_only
def config():
    if request.method == 'POST':
        for key in _KEYS:
            value = request.form.get(key, '').strip()
            if key == 'sage_service_token' and not value:
                continue  # keep existing token if field left blank
            if key in ('sage_server_url', 'ctfd_url'):
                value = value.rstrip('/')
            set_config(key, value)
        return redirect(url_for('sage_admin.config'))

    boards = SageTeamBoard.query.all()
    return render_template(
        'admin/sage/config.html',
        **{k: get_config(k, '') for k in _KEYS if k != 'sage_service_token'},
        boards=boards,
    )
```

- [ ] **Step 2: Create `ctfd_plugin/templates/admin/sage/config.html`**

```html
{% extends "admin/base.html" %}

{% block title %}SAGE-3 Integration{% endblock %}

{% block content %}
<div class="container">
  <div class="row">
    <div class="col-md-9 offset-md-1">

      <h2 class="mt-4 mb-4">SAGE-3 Integration</h2>

      <form method="POST">
        <input type="hidden" name="nonce" value="{{ nonce }}">

        <div class="card mb-4">
          <div class="card-header fw-bold">SAGE-3 Server</div>
          <div class="card-body">

            <div class="mb-3">
              <label class="form-label">SAGE-3 URL</label>
              <input type="url" class="form-control" name="sage_server_url"
                     value="{{ sage_server_url }}" placeholder="https://sage3.example.com">
            </div>

            <div class="mb-3">
              <label class="form-label">Service JWT Token</label>
              <input type="password" class="form-control" name="sage_service_token"
                     placeholder="Leave empty to keep current value">
            </div>

            <div class="mb-3">
              <label class="form-label">Service Owner ID <small class="text-muted">(SAGE-3 user UUID)</small></label>
              <input type="text" class="form-control" name="sage_service_owner_id"
                     value="{{ sage_service_owner_id }}">
            </div>

            <div class="mb-3">
              <label class="form-label">Global Room ID</label>
              <input type="text" class="form-control" name="sage_global_room_id"
                     value="{{ sage_global_room_id }}">
            </div>

            <div class="mb-3">
              <label class="form-label">Global Scoreboard Board ID</label>
              <input type="text" class="form-control" name="sage_global_board_id"
                     value="{{ sage_global_board_id }}">
            </div>

          </div>
        </div>

        <div class="card mb-4">
          <div class="card-header fw-bold">CTFd ↔ SAGE Plugin</div>
          <div class="card-body">

            <div class="mb-3">
              <label class="form-label">CTFd Public URL</label>
              <input type="url" class="form-control" name="ctfd_url"
                     value="{{ ctfd_url }}" placeholder="https://ctf.example.com">
            </div>

            <div class="mb-3">
              <label class="form-label">API Key <small class="text-muted">(X-SAGE-Token, used by the SAGE app)</small></label>
              <input type="text" class="form-control" name="sage_api_key"
                     value="{{ sage_api_key }}">
            </div>

            <div class="mb-3">
              <label class="form-label">SAGE Plugin Name</label>
              <input type="text" class="form-control" name="sage_plugin_name"
                     value="{{ sage_plugin_name or 'CTFd-Scoreboard' }}">
            </div>

          </div>
        </div>

        <button type="submit" class="btn btn-primary">Save Configuration</button>
      </form>

      <div class="card mt-5">
        <div class="card-header fw-bold">Team Boards
          <span class="badge bg-secondary ms-2">{{ boards | length }}</span>
        </div>
        <div class="card-body p-0">
          <table class="table table-sm mb-0">
            <thead class="table-dark">
              <tr>
                <th>Team ID</th>
                <th>Board ID</th>
                <th>Status</th>
                <th>Created</th>
                <th>Next Retry</th>
              </tr>
            </thead>
            <tbody>
            {% for b in boards %}
              <tr>
                <td>{{ b.team_id }}</td>
                <td><code>{{ b.board_id or '—' }}</code></td>
                <td>
                  {% if b.status == 'ok' %}
                    <span class="badge bg-success">ok</span>
                  {% elif b.status == 'error' %}
                    <span class="badge bg-danger">error</span>
                  {% else %}
                    <span class="badge bg-warning text-dark">pending</span>
                  {% endif %}
                </td>
                <td>{{ b.created_at.strftime('%Y-%m-%d %H:%M') if b.created_at else '—' }}</td>
                <td>{{ b.retry_at.strftime('%H:%M:%S') if b.retry_at else '—' }}</td>
              </tr>
            {% else %}
              <tr><td colspan="5" class="text-center text-muted py-3">No boards yet.</td></tr>
            {% endfor %}
            </tbody>
          </table>
        </div>
      </div>

    </div>
  </div>
</div>
{% endblock %}
```

- [ ] **Step 3: Commit**

```bash
git add ctfd_plugin/admin.py ctfd_plugin/templates/
git commit -m "feat: add admin config panel"
```

---

## Task 8: Wire Everything in `load()`

**Files:**
- Modify: `ctfd_plugin/__init__.py`

- [ ] **Step 1: Write smoke test**

Add to `tests/ctfd_plugin/test_api.py`:
```python
def test_load_registers_blueprints(app):
    rules = [str(r) for r in app.url_map.iter_rules()]
    assert any('/api/sage/scoreboard' in r for r in rules)
    assert any('/admin/sage' in r for r in rules)
```

- [ ] **Step 2: Run — should already pass since load() is called in conftest**

```bash
pytest tests/ctfd_plugin/test_api.py::test_load_registers_blueprints -v
```

- [ ] **Step 3: Complete `ctfd_plugin/__init__.py`**

```python
import secrets

from CTFd.models import db
from CTFd.utils import get_config, set_config


def load(app) -> None:
    from .models import SageTeamBoard
    from .api import sage_api
    from .admin import sage_admin
    from .events import register_events
    from .retry import RetryWorker

    db.create_all()

    # Generate API key on first install
    if not get_config('sage_api_key'):
        set_config('sage_api_key', secrets.token_urlsafe(32))

    app.register_blueprint(sage_api)
    app.register_blueprint(sage_admin)

    register_events(app)

    worker = RetryWorker(app)
    worker.start()
```

- [ ] **Step 4: Run full test suite**

```bash
pytest tests/ctfd_plugin/ -v
```

Expected: all tests pass

- [ ] **Step 5: Final commit**

```bash
git add ctfd_plugin/__init__.py
git commit -m "feat: wire all components in load() — CTFd plugin complete"
```

---

## Done

Install the plugin by symlinking or copying `ctfd_plugin/` to `CTFd/plugins/sage_wall/` in the CTFd installation.
