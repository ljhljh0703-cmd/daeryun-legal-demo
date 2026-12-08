import json,sys,verify,agent
st=verify.load_store()
A=json.load(open('data/answer_sets.json',encoding='utf-8'))
a=agent.Agent.__new__(agent.Agent)
import changes
over=set()
for c in changes.overruled_map(st): over.update(changes.find(st.keys(),c))
def load(f): return [json.loads(l) for l in open(f,encoding='utf-8')]
for tag in sys.argv[1:]:
  for k in ['','blind_','blind2_']:
    try: R=load('data/agent_runs'+('_'+k[:-1] if k else '')+tag+'.jsonl')
    except FileNotFoundError: continue
    t=[r for r in R if r.get('대상 인용') is not None]
    grp=lambda r:{x for x in A[r['id']]['묶음'] if x not in over or x==A[r['id']]['대상']}
    cited=lambda r:{verify._norm(c['사건번호']) for o in r.get('선택지',[]) for c in o['근거']}
    g=[r['id'] for r in t if cited(r)&grp(r)]
    print(tag,k or 'base',len(R),'대상',sum(r['대상 인용'] for r in t),'/',len(t),'묶음',len(g),'후보',sum(bool(r['대상 후보 포함']) for r in t),'잘못유보',[r['id'] for r in t if r['결과']=='판단유보'],'유보정답',sum(1 for r in R if r['정답 판단유보']),'/',len(R),'토큰',sum(r['토큰']['입력'] for r in R)//len(R),sum(r['토큰']['출력'] for r in R)//len(R),'대상실패',[r['id'] for r in t if not r['대상 인용']],'묶음실패',[r['id'] for r in t if r['id'] not in g])
