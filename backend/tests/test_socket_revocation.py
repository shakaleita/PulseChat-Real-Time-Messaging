import os,sys,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['APP_DB']=str(Path(tempfile.mkdtemp(prefix='regression-'))/'test.db')
os.environ['OWNER_SETUP_TOKEN']='test-only-setup-token-1234567890123'
# Import a private copy of the app, then put back whatever other test modules loaded.
_previous=sys.modules.pop('main',None)
import main
if _previous is not None:
    sys.modules['main']=_previous
OWNER={'username':'qaowner','password':'DemoPassword123!'}
client=TestClient(main.app)
assert client.post('/api/auth/register',json={**OWNER,'setup_token':os.environ['OWNER_SETUP_TOKEN']}).status_code==201
assert client.post('/api/auth/login',json=OWNER).status_code==200

import pytest
from starlette.websockets import WebSocketDisconnect

def test_signed_out_socket_stops_receiving_messages():
    with TestClient(main.app) as stale, TestClient(main.app) as fresh:
        assert stale.post('/api/auth/login',json=OWNER).status_code==200
        with stale.websocket_connect('/ws/general') as socket:
            assert stale.post('/api/auth/logout').status_code==200
            assert fresh.post('/api/auth/login',json=OWNER).status_code==200
            assert fresh.post('/api/items',json={'author':'Owner','body':'private after sign-out'}).status_code==201
            with pytest.raises(WebSocketDisconnect):
                socket.receive_json()

def test_signed_in_socket_still_receives_messages():
    with TestClient(main.app) as browser:
        assert browser.post('/api/auth/login',json=OWNER).status_code==200
        with browser.websocket_connect('/ws/general') as socket:
            browser.post('/api/items',json={'author':'Owner','body':'hello'})
            assert socket.receive_json()['body']=='hello'
