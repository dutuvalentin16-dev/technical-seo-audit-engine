import unittest
from fastapi.testclient import TestClient
from seo_audit.api import app

class ApiTests(unittest.TestCase):
    def setUp(self): self.client=TestClient(app)
    def test_summary(self): self.assertEqual(self.client.get('/v1/summary').json()['summary']['urls'],28)
    def test_pagination(self):
        r=self.client.get('/v1/pages?limit=3&offset=2').json();self.assertEqual(len(r['items']),3);self.assertEqual(r['total'],28)
    def test_filter(self):
        r=self.client.get('/v1/issues?severity=Critical').json();self.assertEqual(r['total'],1);self.assertEqual(r['items'][0]['code'],'http_error')
    def test_invalid_limit(self): self.assertEqual(self.client.get('/v1/pages?limit=1000').status_code,422)
    def test_no_crawl_endpoint(self): self.assertEqual(self.client.post('/crawl',json={'url':'https://example.test'}).status_code,404)
