import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv('USER_DB_PATH', str(tmp_path / 'users.sqlite3'))
    with TestClient(app) as value:
        yield value


def sign_in(client, email='alice@example.com'):
    credentials = {'email': email, 'password': 'DemoPassword123!'}
    assert client.post('/auth/register', json=credentials).status_code == 201
    return credentials


def place(**changes):
    return dict(restaurant_id='osm:1', restaurant_name='Kantin Kampus',
                favorite=True, visited=True, rating=4, review='Enak.', **changes)


def test_private_places_require_login(client):
    assert client.get('/auth/places').status_code == 401
    assert client.put('/auth/places', json=place()).status_code == 401


def test_places_survive_login_and_are_isolated_per_account(client):
    credentials = sign_in(client)
    payload = place()
    assert client.put('/auth/places', json=payload).status_code == 200
    client.post('/auth/logout')
    sign_in(client, 'bob@example.com')
    assert client.get('/auth/places').json() == []
    client.post('/auth/logout')
    assert client.post('/auth/session', json=credentials).status_code == 200
    assert client.get('/auth/places').json() == [payload]
    payload['review'] = '  Akan kembali lagi.  '
    assert client.put('/auth/places', json=payload).status_code == 200
    assert client.get('/auth/places').json()[0]['review'] == 'Akan kembali lagi.'
    payload.update(favorite=False, visited=False, rating=None, review='')
    assert client.put('/auth/places', json=payload).status_code == 200
    assert client.get('/auth/places').json() == []


@pytest.mark.parametrize('changes', [{'rating': 6}, {'rating': 1.5},
                                    {'review': 'x' * 1001},
                                    {'restaurant_name': '   '}])
def test_invalid_personal_place_is_rejected(client, changes):
    sign_in(client)
    payload = place()
    payload.update(changes)
    assert client.put('/auth/places', json=payload).status_code == 422
    assert client.get('/auth/places').json() == []
