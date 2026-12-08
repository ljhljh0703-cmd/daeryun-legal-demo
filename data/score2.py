import json,sys,verify,changes,statistics
st=verify.load_store()
A=json.load(open('data/answer_sets.json',encoding='utf-8'))
over=set()
for c in changes.overruled_map(st): over.update(changes.find(st.keys(),c))
Q={q['id']:q for f in ['questions.json','questions_blind.json','questions_blind2.json','questions_human.json'] for q in json.load(open(f,encoding='utf-8'))}
def load(f):
    try: return [json.loads(l) for l in open(f,encoding='utf-8') if l.strip()]
    except FileNotFoundError: return []
for tag in sys.argv[1:]:
  for k in ['','blind','blind2','human']:
    R=load('data/agent_runs'+('_'+k if k else '')+tag+'.jsonl')
    if not R: continue
    cited=lambda r:{verify._norm(c['사건번호']) for o in r.get('선택지',[]) for c in o['근거']}
    t=[r for r in R if Q[r['id']]['대상']]
    if k=='human':
        ok=[r['id'] for r in t if cited(r)&({verify._norm(x) for x in Q[r['id']]['정답']}-over)]
        grp=ok
    else:
        ok=[r['id'] for r in t if r['대상 인용']]
        grp=[r['id'] for r in t if cited(r)&{x for x in A[r['id']]['묶음'] if x not in over or x==A[r['id']]['대상']}]
    steps=[len(r.get('에이전트 단계',[])) for r in R if r.get('에이전트 단계')]
    print(f"{tag:14} {k or 'base':6} n{len(R):3} 대상 {len(ok)}/{len(t)} 묶음 {len(grp)}/{len(t)} 잘못유보 {[r['id'] for r in t if r['결과']=='판단유보']} 유보정답 {sum(1 for r in R if r['정답 판단유보'])}/{len(R)} 토큰 {sum(r['토큰']['입력'] for r in R)//len(R)}/{sum(r['토큰']['출력'] for r in R)//len(R)} 걸음 {round(statistics.mean(steps),1) if steps else '-'} 묶음실패 {[r['id'] for r in t if r['id'] not in grp]}")
