import unittest
from collections import Counter
from seo_audit.engine import audit, normalize, Response, PageParser
from seo_audit.demo import ROOT,fixture,build_demo
from seo_audit.report import compare,cell

class EngineTests(unittest.TestCase):
    def setUp(self): self.data=build_demo();self.pages={p['url']:p for p in self.data['pages']};self.issues=self.data['issues']
    def test_deterministic(self): self.assertEqual(self.data,build_demo())
    def test_normalization(self): self.assertEqual(normalize('HTTPS://Example.TEST:443/a#x'),'https://example.test/a')
    def test_reject_credentials_and_non_http(self):
        for u in ['javascript:alert(1)','mailto:demo@example.test','https://user:password@example.test/','http://example.test:bad/']: self.assertIsNone(normalize(u))
    def test_query_preserved(self): self.assertEqual(normalize('/x?a=2&b=1#fragment',ROOT),'https://store.example.test/x?a=2&b=1')
    def test_totals(self):
        self.assertEqual(self.data['summary']['urls'],len(self.pages));self.assertEqual(self.data['summary']['issues'],len(self.issues));self.assertEqual(sum(p['issue_count'] for p in self.pages.values()),len(self.issues));self.assertEqual(self.data['summary']['severity'],dict(Counter(i['severity'] for i in self.issues)))
    def test_robots_not_fetched(self):
        f=fixture();requests=[]
        def fetch(u):requests.append(u);return f.get(u,Response(404))
        data=audit(ROOT,fetch);self.assertNotIn(ROOT+'/private/stock',requests);self.assertEqual(next(p for p in data['pages'] if p['url'].endswith('/private/stock'))['state'],'blocked')
    def test_noindex_header(self): self.assertEqual(self.pages[ROOT+'/account']['state'],'noindex')
    def test_canonical_error(self): self.assertTrue(any(i['code']=='canonical_target_error' and i['url'].endswith('/international') for i in self.issues))
    def test_duplicate_title(self): self.assertEqual(sum(i['code']=='title_duplicate' for i in self.issues),2)
    def test_missing_alt_and_empty_alt(self): self.assertEqual(self.pages[ROOT+'/products/desk']['missing_alt'],1);self.assertEqual(self.pages[ROOT+'/products/chair']['missing_alt'],0);self.assertEqual(self.pages[ROOT+'/products/chair']['empty_alt'],1)
    def test_invalid_jsonld(self): self.assertTrue(any(i['code']=='jsonld_invalid' for i in self.issues))
    def test_orphan(self): self.assertTrue(any(i['code']=='sitemap_orphan' and i['url'].endswith('/hidden') for i in self.issues))
    def test_broken(self): self.assertTrue(any(i['code']=='broken_internal_link' and i['evidence'].endswith('/missing') for i in self.issues))
    def test_loop(self): self.assertEqual(sum(i['code']=='redirect_problem' for i in self.issues),2)
    def test_non_html(self):self.assertEqual(self.pages[ROOT+'/assets/catalog.pdf']['state'],'non_html')
    def test_limit(self):
        f=fixture();d=audit(ROOT,lambda u:f.get(u,Response(404)),max_pages=3);self.assertEqual(d['summary']['urls'],3);self.assertTrue(d['meta']['crawl_limited'])
    def test_robots_unavailable(self):
        requests=[]
        def fetch(u):requests.append(u);return Response(503)
        d=audit(ROOT,fetch);self.assertEqual(requests,[ROOT+'/robots.txt']);self.assertEqual(d['pages'][0]['state'],'blocked')
    def test_cross_origin_not_fetched(self):
        requests=[]
        def fetch(u):
            requests.append(u)
            if u.endswith('/robots.txt'):return Response(404)
            if u.endswith('/sitemap.xml'):return Response(404)
            return Response(200,'<a href="https://outside.example.test/">External</a>',{'content-type':'text/html'})
        d=audit(ROOT,fetch);self.assertEqual(d['summary']['urls'],1);self.assertTrue(all(u.startswith(ROOT) for u in requests))
    def test_nofollow(self):
        def fetch(u):
            if u.endswith('/robots.txt') or u.endswith('/sitemap.xml'):return Response(404)
            return Response(200,'<a rel="nofollow" href="/other">No follow</a>',{'content-type':'text/html'})
        d=audit(ROOT,fetch);self.assertEqual(d['summary']['urls'],1);self.assertEqual(d['summary']['edges'],1)
    def test_compare(self): self.assertEqual(compare(self.data,self.data)['unchanged'],len(self.issues));self.assertEqual(compare(self.data,self.data)['new_findings'],[])
    def test_csv_formula(self):self.assertEqual(cell(' =SUM(A1)'),"' =SUM(A1)");self.assertEqual(cell('ordinary'),'ordinary')
    def test_parser(self):
        p=PageParser();p.feed('<title>Title</title><h1>A <em>B</em></h1><img alt=""><img>');self.assertEqual(p.h1,['A B']);self.assertEqual(p.missing_alt,1)

if __name__=='__main__':unittest.main()
