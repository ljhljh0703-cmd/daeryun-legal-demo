import glob,json,sys
for f in glob.glob('data/agent_runs*'+sys.argv[1]+'.jsonl'):
    good=[]
    for l in open(f,'rb').read().split(b'\n'):
        try: d=json.loads(l.decode())
        except Exception: continue
        if d.get('결과')!='오류': good.append(l)
    open(f,'wb').write(b'\n'.join(good)+(b'\n' if good else b''))
    print(f.split('/')[-1],len(good))
