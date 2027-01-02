"""Run the app on a real server. The in-process test client cannot show that WebSockets are served."""
import json,os,socket,sys,tempfile,threading,time
from pathlib import Path
import httpx
import uvicorn
from websockets.sync.client import connect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

os.environ['APP_DB']=str(Path(tempfile.mkdtemp(prefix='live-'))/'test.db')
os.environ['OWNER_SETUP_TOKEN']='test-only-setup-token-1234567890123'
_previous=sys.modules.pop('main',None)
import main
if _previous is not None:
    sys.modules['main']=_previous


def test_message_is_delivered_over_a_real_websocket():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1',0))
        port=probe.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(main.app,host='127.0.0.1',port=port,log_level='warning'))
    thread=threading.Thread(target=server.run,daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        owner={'username':'liveowner','password':'DemoPassword123!'}
        with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False) as client:
            client.post('/api/auth/register',json={**owner,'setup_token':os.environ['OWNER_SETUP_TOKEN']})
            assert client.post('/api/auth/login',json=owner).status_code==200
            cookie='; '.join(f'{name}={value}' for name,value in client.cookies.items())
            with connect(f'ws://127.0.0.1:{port}/ws/general',additional_headers={'Cookie':cookie},
                         origin='http://localhost:5173',proxy=None,open_timeout=5) as live:
                client.post('/api/items',json={'author':'Owner','body':'hello over the wire'})
                assert json.loads(live.recv(timeout=5))['body']=='hello over the wire'
    finally:
        server.should_exit=True
        thread.join(timeout=5)
