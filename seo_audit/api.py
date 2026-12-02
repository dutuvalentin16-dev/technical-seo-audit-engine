"""Read-only API serving the synthetic audit. No endpoint accepts a crawl target."""
from fastapi import FastAPI, Query
from .demo import build_demo

app = FastAPI(title='Technical SEO Audit Engine', version='1.0.0', description='Read-only synthetic SEO audit API. No external crawling or personal data.')
REPORT = build_demo()

@app.get('/health')
def health():
    return {'status': 'ok', 'mode': REPORT['meta']['mode']}

@app.get('/v1/summary')
def summary():
    return {'meta': REPORT['meta'], 'summary': REPORT['summary']}

@app.get('/v1/pages')
def pages(state: str = '', q: str = Query('', max_length=200), offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=100)):
    rows = [r for r in REPORT['pages'] if (not state or r['state']==state) and (not q or q.casefold() in (r['url']+' '+r['title']).casefold())]
    return {'total':len(rows),'offset':offset,'limit':limit,'items':rows[offset:offset+limit]}

@app.get('/v1/issues')
def issues(severity: str = '', code: str = '', offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=100)):
    rows = [r for r in REPORT['issues'] if (not severity or r['severity']==severity) and (not code or r['code']==code)]
    return {'total':len(rows),'offset':offset,'limit':limit,'items':rows[offset:offset+limit]}
