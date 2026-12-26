"""Select cases from plan.json. Replay is retrospective, never a CI pass."""
import sys, json, statistics, copy, os
from pathlib import Path

def load(file):
    return json.loads(Path(file).read_text(encoding='utf-8-sig'))

def select(plan, mode='select'):
    assert_valid = lambda x: type(x) is int and 1 <= x <= 5
    if mode not in ('select','all') or type(plan['threshold']) is not int or not 1<=plan['threshold']<=25:
        raise ValueError('policy')
    score = {}
    for row in plan['risks']:
        a,b=row['p'],row['i']
        if len(a)!=3 or len(b)!=3 or not all(map(assert_valid,a+b)) or row['id'] in score:
            raise ValueError('risk')
        score[row['id']] = round(sum(a)/3)*round(sum(b)/3)
    cases = plan['cases']
    if (len(cases)!=30 or {x['id'] for x in cases}!={f'TC-{i:02}' for i in range(1,31)}
        or set(score)!={f'RISK-{i:02}' for i in range(1,13)}
        or any(x['risk'] not in score or type(x['auto']) is not bool for x in cases)):
        raise ValueError('inventory')
    order=sorted(cases,key=lambda x:(-score[x['risk']],x['id']))
    ids=[c['id'] for c in order if c['auto'] and (mode=='all' or score[c['risk']]>=plan['threshold'])]
    if not ids: raise ValueError('empty selection')
    missing=[c['id'] for c in order if c['id'] not in ids and score[c['risk']]>=10]
    return dict(mode=mode,threshold=plan['threshold'],score=score,ids=ids,pending=missing,
                revision=os.getenv('GITHUB_SHA','local'))

def gate(selection, outcomes, open_serious, evidence_complete):
    required=set(selection['ids']+selection['pending'])
    if open_serious or any(outcomes.get(tc) in ('fail','error') for tc in required):
        return 'BLOCK'
    if not evidence_complete or any(outcomes.get(tc)!='pass' for tc in required):
        return 'REVIEW'
    return 'ELIGIBLE'

def replay():
    plan=load('plan.json')
    h=load('history.json')
    variant=copy.deepcopy(plan)
    variant['risks'][5]['i']=[3,4,3]
    for p,m in [(plan,'all'),(plan,'select'),(variant,'select'),(dict(plan,threshold=16),'select')]:
        s=select(p,m)
        print(m,'R06',s['score']['RISK-06'],'threshold',s['threshold'],len(s['ids']),s['ids'])
        print('ms',sum(h['ms'][i] for i in s['ids']),'bugs',[h['bugs'][i] for i in s['ids'] if i in h['bugs']])
    s=select(plan)
    auto=dict.fromkeys(s['ids'],'pass')
    both=dict.fromkeys(s['ids']+s['pending'],'pass')
    for data,opened,complete in [(auto,[],True),(both,['BUG-02'],True),(both,[],False),(both,[],True)]:
        print('simulated gate',gate(s,data,opened,complete))
    for p in [dict(plan,threshold=26),dict(plan,cases=plan['cases'][:-1]),dict(plan,cases=[dict(c,auto=False) for c in plan['cases']])]:
        try: select(p)
        except ValueError as e: print('rejected',e)
        else: raise RuntimeError('invalid input accepted')
    if Path('lab_results.json').exists():
        runs=load('lab_results.json')['runs']
        bymode={m:[r['ms'] for r in runs if r['mode']==m] for m in ['select','all']}
        for m,val in bymode.items():print(m,val,statistics.median(val))
        paired=[a-b for a,b in zip(bymode['all'],bymode['select'])]
        print('paired all-select',paired,statistics.median(paired))
if __name__=='__main__':
    if sys.argv[1:]==['replay']:replay()
    else:
        s=select(load('plan.json'),sys.argv[1] if len(sys.argv)>1 else 'select')
        Path('selection.json').write_text(json.dumps(s,indent=2),encoding='utf8')
        print('RBT selection:',len(s['ids']),s['ids'])

