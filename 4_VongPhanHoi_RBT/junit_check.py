"""Check the selected auto IDs in local pytest JUnit. No release authorization.
Only for the one-function-per-ID naming convention of rbt_plugin.py."""
from pathlib import Path
from xml.etree import ElementTree as ET
import re,sys,json
from rbt import load
def match(ids,xml):
    def reply(state,why,outcomes):
        return dict(auto_status=state,why=why,outcomes=outcomes)
    if not ids or len(set(ids))!=len(ids):
        return reply("REVIEW","invalid selection",{})
    try:
        root=ET.fromstring(xml)
    except ET.ParseError:
        return reply("REVIEW","invalid XML",{})
    if root.tag not in ['testsuite','testsuites']:return reply("REVIEW","unexpected XML",{})
    out={}
    for test in root.iter('testcase'):
        m=re.match(r"^test_tc_?(\d\d)(?:_|$)",test.get('name',''),re.I)
        key="TC-"+m[1] if m else None
        if key not in ids or key in out:return reply("REVIEW","extra or duplicate",out)
        if any(x.tag not in ('failure','error','skipped','system-out','system-err','properties') for x in test):
            return reply("REVIEW","unsupported element",out)
        out[key]=next((status for tag,status in [('error','error'),('failure','fail'),('skipped','skip')] if test.find(tag) is not None),'pass')
    if any(v in ['error','fail'] for v in out.values()):return reply("BLOCK","failure or error",out)
    if set(ids)!=set(out) or 'skip' in out.values():return reply("REVIEW","missing or skipped",out)
    return reply("AUTO_OK","automatic subset only",out)
def demo():
    ids=load('selection.json')['ids']
    assert len(ids)==11
    raw=[f'<testcase name="test_tc{k[3:]}_probe"></testcase>' for k in ids]
    rows=[]
    for name,sample,expect in [
        ('all',raw,'AUTO_OK'),('omitted',raw[1:],'REVIEW'),('duplicate',raw+raw[:1],'REVIEW'),
        ('extra',raw+['<testcase name="test_tc99_probe"/>'],'REVIEW'),
        *[(tag,[raw[0].replace('</testcase>',f'<{tag}/></testcase>')]+raw[1:],s) for tag,s in [('skipped','REVIEW'),('failure','BLOCK'),('error','BLOCK')]],
        ('broken', ['<testcase>'],'REVIEW')]:
        xml='<testsuites><testsuite>'+''.join(sample)+'</testsuite></testsuites>'
        actual=match(ids,xml)
        assert actual['auto_status']==expect
        rows.append(dict(synthetic=True,name=name,expected=expect,actual=actual,xml=xml))
    Path('junit_demo.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    print([r['actual']['auto_status'] for r in rows])
if __name__=='__main__':
    if sys.argv[1:]==['--demo']:demo()
    else:
        try:verdict=match(load('selection.json')['ids'],Path('run.xml').read_bytes())
        except (OSError,ValueError,KeyError):verdict={'auto_status':'REVIEW','why':'input unavailable'}
        Path('auto_check.json').write_text(json.dumps(verdict,indent=2),encoding='utf8')
        print(verdict['auto_status'])
        sys.exit({'AUTO_OK':0,'REVIEW':1,'BLOCK':2}[verdict['auto_status']])

