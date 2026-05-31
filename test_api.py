import urllib.request, json, sys

def post(url, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={'Content-Type': 'application/json'})
    resp = urllib.request.urlopen(req)
    return json.loads(resp.read())

try:
    d = post('http://localhost:7777/api/new-game', {'seed': 42})
    sys.stderr.write('new-game OK: turn=' + str(d['turn']) + '\n')
    sid = d['session_id']
    for i in range(6):
        d = post('http://localhost:7777/api/step', {'session_id': sid, 'action': 0})
        sys.stderr.write('T%d: turn=%d done=%s r=%.1f\n' % (i, d['turn'], d['done'], d['reward']))
        if d['done']:
            sys.stderr.write('GAME OVER victory=' + str(d.get('victory')) + '\n')
            break
    sys.stderr.write('OK\n')
except Exception as e:
    sys.stderr.write('ERR: ' + str(e) + '\n')
    import traceback; traceback.print_exc()
