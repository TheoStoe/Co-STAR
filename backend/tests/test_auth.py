import base64

import pytest
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import config
from app.auth import AuthenticationMiddleware, accepts, router
from app.main import app as production_app
from auth_helpers import AUTH_HEADERS, TEST_PASSWORD


@pytest.fixture
def client():
    app = FastAPI()
    app.add_middleware(AuthenticationMiddleware)
    app.include_router(router)

    @app.get('/v1/protected')
    def protected():
        return {'ok': True}

    @app.websocket('/v1/live')
    async def live(ws: WebSocket):
        await ws.accept()
        await ws.send_json({'ok': True})
        await ws.close()

    return TestClient(app)


def test_utf8_and_malformed_password_headers():
    assert accepts(AUTH_HEADERS['Authorization'], TEST_PASSWORD)
    for header in ['', 'Bearer anything', 'Basic !!!', 'Basic ' + base64.b64encode(b'tester:wrong').decode()]:
        assert not accepts(header, TEST_PASSWORD)
    assert not accepts(AUTH_HEADERS['Authorization'], '')


def test_missing_and_wrong_password_rejected(client):
    assert client.get('/v1/protected').status_code == 401
    assert client.get('/v1/auth', headers={'Authorization': 'Basic !!!'}).status_code == 401
    valid = client.get('/v1/auth', headers=AUTH_HEADERS)
    assert valid.status_code == 200 and valid.json() == {'ok': True}
    assert client.get('/v1/protected', headers=AUTH_HEADERS).status_code == 200


def test_missing_server_password_fails_closed(client, monkeypatch, tmp_path):
    monkeypatch.delenv('COSTAR_TEST_PASSWORD')
    monkeypatch.setattr(config, 'ENV_FILE', tmp_path / 'missing.env')
    assert client.get('/v1/protected', headers=AUTH_HEADERS).status_code == 503


def test_rate_limits_failed_attempts(client):
    for _ in range(10):
        assert client.get('/v1/auth').status_code == 401
    response = client.get('/v1/auth')
    assert response.status_code == 429
    assert response.headers['Retry-After'] == '60'


def test_websocket_requires_password_before_accept(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect('/v1/live'):
            pytest.fail('Unauthenticated socket was accepted')
    with client.websocket_connect('/v1/live', headers=AUTH_HEADERS) as socket:
        assert socket.receive_json() == {'ok': True}


def test_production_api_is_protected_and_landing_health_remains_public():
    with TestClient(production_app) as client:
        assert client.get('/health').status_code == 200
        for path in ['/v1/cases', '/v1/overview', '/v1/sessions', '/openapi.json', '/docs']:
            assert client.get(path).status_code == 401
        assert client.post('/v1/sessions', json={'role': 'patient'}).status_code == 401
        assert client.get('/v1/cases', headers=AUTH_HEADERS).status_code == 200
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('/v1/sessions/nonexistent/ws'):
                pytest.fail('Unauthenticated production socket was accepted')
