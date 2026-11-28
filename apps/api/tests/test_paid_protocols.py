"""Protocol-level mocks test paid transport without making paid requests."""
import json
import pytest


def test_fal_complete_then_resume_reuses_provider_request(workspace,batch_spec,monkeypatch):
    from ugc import config,db,providers
    from ugc.service import make_batch
    make_batch(batch_spec)
    job=db.one('SELECT * FROM jobs')
    monkeypatch.setattr(config,'MODE','production')
    monkeypatch.setenv('FAL_KEY','test-no-network')
    calls=[]
    class Reply:
        is_error=False
        status_code=200
        def __init__(self,data): self.data=data
        def raise_for_status(self): pass
        def json(self): return self.data
    class Client:
        def __init__(self,*a,**kw):pass
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def post(self,url,**kw):
            calls.append(('POST',url))
            return Reply(dict(request_id='existing',status_url='https://queue.fal.run/test/model/requests/existing/status',response_url='https://queue.fal.run/test/model/requests/existing'))
        def get(self,url,**kw):
            calls.append(('GET',url))
            return Reply(dict(status='COMPLETED') if url.endswith('/status') else dict(video={'url':'https://fal.media/result.mp4'}))
    monkeypatch.setattr(providers.httpx,'Client',Client)
    for _ in range(2):
        result=providers.fal(job,'video','test/model',{},.5,'key')
        assert result['video']['url']=='https://fal.media/result.mp4'
    assert len([c for c in calls if c[0]=='POST'])==1
    assert db.one('SELECT COUNT(*) n FROM spend')['n']==1


def test_lost_fal_submit_response_stays_unknown(workspace,batch_spec,monkeypatch):
    from ugc import config,db,providers
    from ugc.service import make_batch
    make_batch(batch_spec)
    job=db.one('SELECT * FROM jobs')
    monkeypatch.setattr(config,'MODE','production')
    monkeypatch.setenv('FAL_KEY','test-no-network')
    calls=[]
    class Client:
        def __init__(self,*a,**kw):pass
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def post(self,*a,**kw):
            calls.append('POST')
            raise OSError('connection lost after send')
    monkeypatch.setattr(providers.httpx,'Client',Client)
    for _ in range(2):
        with pytest.raises(providers.NeedsAttention):
            providers.fal(job,'video','test/model',{},.5,'key')
    assert calls==['POST']
    assert db.one('SELECT * FROM requests')['state']=='submitting'
    assert db.one('SELECT SUM(amount) n FROM spend')['n']==pytest.approx(.5)


@pytest.mark.parametrize('model,url_env,rate_env', [
    ('infinitetalk', 'UGC_AVATAR_URL', 'UGC_GPU_HOURLY'),
    ('echomimic-flash', 'UGC_ECHO_URL', 'UGC_LOCAL_HOURLY'),
])
def test_failed_avatar_records_known_runtime(workspace, batch_spec, monkeypatch, model, url_env, rate_env):
    import httpx
    from ugc import config, db, providers
    from ugc.schemas import Batch
    from ugc.service import make_batch

    monkeypatch.setenv(url_env, 'https://avatar.test')
    monkeypatch.setenv(rate_env, '0.60')
    monkeypatch.setenv('UGC_AVATAR_TRANSPORT', 'runpod' if model == 'echomimic-flash' else 'http')
    monkeypatch.setenv('UGC_PORTRAIT_URL', 'http://portrait.test')
    monkeypatch.setattr(config, 'MODE', 'production')
    spec = Batch.model_validate(batch_spec.model_dump() | {'models': [model]})
    make_batch(spec)
    job = db.one('SELECT * FROM jobs')
    image = workspace / 'portrait.png'
    audio = workspace / 'voice.wav'
    image.write_bytes(b'portrait')
    audio.write_bytes(b'speech')

    def respond(request):
        assert request.url.host == 'avatar.test'
        if request.method == 'POST':
            return httpx.Response(202)
        return httpx.Response(200, json={'status': 'failed', 'runtime_seconds': 180, 'error': 'GPU error'})

    client = httpx.Client
    monkeypatch.setattr(providers.httpx, 'Client',
                        lambda **kwargs: client(transport=httpx.MockTransport(respond), **kwargs))
    with pytest.raises(providers.NeedsAttention, match='GPU error'):
        providers.talking(job, image, audio, 15, job['spec']['model_config'])
    charge = db.one('SELECT state,amount FROM spend WHERE stage=?', ('avatar',))
    assert charge['state'] == 'committed'
    assert charge['amount'] == pytest.approx(.03)



def test_self_hosted_portrait_reuses_same_identity(workspace, batch_spec, monkeypatch):
    import httpx
    from ugc import config, db, providers
    from ugc.service import make_batch

    monkeypatch.setattr(config, 'MODE', 'production')
    monkeypatch.delenv('FAL_KEY', raising=False)
    monkeypatch.setenv('UGC_AVATAR_URL', 'https://avatar.test')
    monkeypatch.setenv('UGC_PORTRAIT_URL', 'http://portrait.test')
    batch_spec.models = ['infinitetalk']
    batch_spec.count = 2
    make_batch(batch_spec)
    jobs = db.rows('SELECT * FROM jobs ORDER BY created')
    submissions = []

    def respond(request):
        assert request.url.host == 'portrait.test'
        if request.url.path == '/prompt':
            submissions.append(json.loads(request.content)['prompt'])
            return httpx.Response(200, json={'prompt_id': 'portrait-1'})
        if request.url.path == '/history/portrait-1':
            return httpx.Response(200, json={'portrait-1': {'outputs': {
                '7': {'images': [{'filename': 'portrait.png', 'type': 'output'}]}
            }}})
        assert request.url.path == '/view'
        return httpx.Response(200, content=b'portrait fixture')

    client = httpx.Client
    monkeypatch.setattr(providers.httpx, 'Client',
                        lambda **kwargs: client(transport=httpx.MockTransport(respond), **kwargs))
    path, _, reused = providers.portrait(jobs[0], jobs[0]['spec']['creator'])
    assert path.read_bytes() == b'portrait fixture'
    assert not reused
    assert providers.portrait(jobs[1], jobs[1]['spec']['creator']) == (path, {}, True)
    assert len(submissions) == 1
    assert submissions[0]['1']['inputs']['ckpt_name'] == 'sd_xl_base_1.0.safetensors'
