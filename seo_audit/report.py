"""Deterministic reports, CSV formula protection and audit diffs."""
import csv, json
from pathlib import Path
from .demo import build_demo

def cell(v):
    s=str(v if v is not None else '')
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r')) else s

def write_report(report, directory):
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    (directory/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for name,fields in [('pages',['url','status','state','title','description','h1','canonical','depth','source','words','images','missing_alt','structured_data','internal_links','issue_count','in_sitemap']),('issues',['url','severity','category','code','evidence','action']),('edges',['source','target'])]:
        with (directory/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
            for row in report[name]:writer.writerow({k:cell(row.get(k)) for k in fields})

def public_demo(directory):
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    report=build_demo() # no caller-provided report or website URL accepted
    template=(Path(__file__).resolve().parents[1]/'web'/'index.html').read_text(encoding='utf-8')
    # Escape script terminators even though this fixture is controlled.
    data=json.dumps(report,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
    (directory/'index.html').write_text(template.replace('/*__REPORT__*/',data),encoding='utf-8')
    write_report(report,directory)
    return report

def compare(before,after):
    if before['meta']['origin']!=after['meta']['origin']:raise ValueError('Compare audits of the same origin')
    a={(i['url'],i['code'],i['evidence']) for i in before['issues']}; b={(i['url'],i['code'],i['evidence']) for i in after['issues']}
    return {'new_findings':sorted(b-a),'no_longer_observed':sorted(a-b),'unchanged':len(a&b),'note':'Not observed does not mean resolved; compare crawl coverage and scope.'}
