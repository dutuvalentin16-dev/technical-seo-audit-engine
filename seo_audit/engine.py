"""Fetch, parse, crawl and audit. All checks are explainable heuristics, not ranking predictions."""
from __future__ import annotations
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request, ProxyHandler
from urllib.error import HTTPError, URLError
from urllib.robotparser import RobotFileParser
import ipaddress, json, socket, time, http.client
import xml.etree.ElementTree as ET

AGENT = 'TechnicalSEOAuditEngine'
MAX_BYTES = 2_000_000


def normalize(url: str, base: str = '') -> str | None:
    try:
        p = urlsplit(urljoin(base, url.strip()))
        if p.scheme.lower() not in ('http', 'https') or not p.hostname or p.username or p.password:
            return None
        host = p.hostname.lower().encode('idna').decode('ascii')
        if ':' in host: host = '[' + host + ']'
        port = p.port
        if port and (p.scheme, port) not in [('http', 80), ('https', 443)]: host += ':' + str(port)
        return urlunsplit((p.scheme.lower(), host, p.path or '/', p.query, ''))
    except (ValueError, UnicodeError):
        return None


def origin(url):
    p = urlsplit(url)
    return p.scheme, p.netloc


@dataclass
class Response:
    status: int
    body: str = ''
    headers: dict = field(default_factory=dict)
    error: str = ''


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class HTTPFetcher:
    """Local CLI only; no hosted arbitrary-URL fetch. One request at a time, no automatic redirects."""
    def __init__(self, delay=1.0, timeout=10.0):
        if delay < .5: raise ValueError('Minimum delay is 0.5 seconds')
        self.delay, self.timeout, self.last = delay, timeout, 0.0
        self.stopped = False
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def __call__(self, url):
        if self.stopped: return Response(0,error="Crawl stopped after server rate limit")
        try:
            parsed = urlsplit(url)
            if parsed.port not in (None, 80, 443): raise ValueError('Nonstandard port')
            for info in socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == 'https' else 80)):
                addr=ipaddress.ip_address(info[4][0])
                if not addr.is_global or addr.is_multicast: raise ValueError('Nonpublic address')
            time.sleep(max(0, self.delay - (time.monotonic() - self.last)))
            self.last = time.monotonic()
            try:
                response = self.opener.open(Request(url, headers={'User-Agent': AGENT, 'Accept-Encoding': 'identity'}), timeout=self.timeout)
            except HTTPError as exc:
                response = exc
            with response as r:
                headers = {k.lower(): v for k, v in r.headers.items()}
                directives = r.headers.get_all('X-Robots-Tag') or []
                if directives: headers['x-robots-tag'] = ', '.join(directives)
                if r.code == 429 or (r.code == 503 and 'retry-after' in headers): self.stopped = True
                content = r.read(MAX_BYTES + 1)
                if len(content) > MAX_BYTES: return Response(r.code, headers=headers, error='Response exceeds size limit')
                return Response(r.code, content.decode(r.headers.get_content_charset() or 'utf-8', errors='replace'), headers)
        except (OSError, ValueError, URLError, LookupError, http.client.HTTPException) as exc:
            return Response(0, error=type(exc).__name__)


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.titles=[]; self.descriptions=[]; self.robots=[]; self.canonicals=[]; self.h1=[]; self.links=[]; self.images=0; self.missing_alt=0; self.empty_alt=0; self.jsonld=[]; self.base=''; self.lang=''; self.text=[]; self.capture=None; self.buffer=[]; self.ignored=[]; self.hreflang=[]
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'html': self.lang = a.get('lang') or ''
        if tag == 'base' and not self.base: self.base = a.get('href') or ''
        if tag == 'meta':
            name = (a.get('name') or '').lower(); value = a.get('content') or ''
            if name == 'description': self.descriptions.append(value.strip())
            if name in ('robots', 'googlebot'): self.robots.append(value)
        if tag == 'link':
            rel = (a.get('rel') or '').lower().split()
            if 'canonical' in rel: self.canonicals.append(a.get('href') or '')
            if 'alternate' in rel and a.get('hreflang'): self.hreflang.append((a['hreflang'], a.get('href') or ''))
        if tag == 'a' and a.get('href'): self.links.append((a['href'], 'nofollow' in (a.get('rel') or '').lower().split()))
        if tag == 'img':
            self.images += 1
            if 'alt' not in a: self.missing_alt += 1
            elif not (a['alt'] or '').strip(): self.empty_alt += 1
        if tag in ('title','h1') or (tag=='script' and (a.get('type') or '').lower()=='application/ld+json'):
            self.capture = tag; self.buffer=[]
        if tag in ('script','style','template','noscript'): self.ignored.append(tag)
    def handle_endtag(self, tag):
        if self.capture == tag:
            value = ''.join(self.buffer).strip()
            {'title':self.titles,'h1':self.h1,'script':self.jsonld}[tag].append(value)
            self.capture=None; self.buffer=[]
        if tag in self.ignored: self.ignored.remove(tag)
    def handle_data(self, data):
        if self.capture: self.buffer.append(data)
        if not self.ignored and self.capture != 'title': self.text.append(data)


RULES = {
 'http_error':('Critical','Crawlability','Investigate the response and restore or redirect the URL.'),
 'fetch_error':('High','Crawlability','Check availability, response limits and connectivity.'),
 'redirect':('Info','Crawlability','Update internal links to the final destination where appropriate.'),
 'redirect_problem':('High','Crawlability','Resolve loops, missing locations or excessive redirect chains.'),
 'robots_blocked':('Info','Indexability','Review whether blocking is intentional; blocked URLs were not fetched.'),
 'noindex':('Info','Indexability','Confirm this exclusion is intentional; do not treat it as a ranking error.'),
 'canonical_missing':('Low','Indexability','Consider an explicit self-referencing canonical on indexable pages.'),
 'canonical_invalid':('High','Indexability','Use one valid canonical URL and verify the target.'),
 'canonical_other':('Info','Indexability','Check whether canonical consolidation is intentional.'),
 'canonical_target_error':('High','Indexability','Point the canonical to a reachable, appropriate target.'),
 'title_missing':('High','On-page','Add a descriptive unique title.'),
 'title_length':('Low','On-page','Review title length for clarity; this is a heuristic, not a Google limit.'),
 'title_duplicate':('Medium','On-page','Review whether distinct pages deserve distinct titles.'),
 'description_missing':('Medium','On-page','Add a useful page-specific meta description where appropriate.'),
 'description_duplicate':('Low','On-page','Review repeated meta descriptions.'),
 'h1_missing':('Medium','On-page','Provide a meaningful main heading.'),
 'h1_multiple':('Low','On-page','Review heading hierarchy; multiple H1s are not inherently invalid.'),
 'alt_missing':('Medium','Accessibility','Add appropriate alt attributes; decorative images may use empty alt.'),
 'jsonld_invalid':('Medium','Structured data','Correct JSON syntax; validate eligible schema separately.'),
 'lang_missing':('Low','Accessibility','Declare the document language.'),
 'broken_internal_link':('High','Internal links','Repair internal links to known HTTP errors.'),
 'sitemap_orphan':('Medium','Internal links','Review sitemap URLs not discovered through followed links in this bounded crawl.'),
 'sitemap_nonindexable':('Medium','Indexability','Review sitemap membership for blocked, redirected, error or noindex URLs.'),
 'thin_text':('Low','On-page','Review content usefulness; short text can be appropriate.'),
}


def audit(start, fetch, max_pages=100, max_depth=5):
    start = normalize(start)
    if not start or not 1 <= max_pages <= 500 or not 0 <= max_depth <= 10: raise ValueError('Invalid crawl scope')
    scope = origin(start); root = scope[0]+'://'+scope[1]
    rob = fetch(root+'/robots.txt'); rp=RobotFileParser(); robot_state='available'
    if rob.status == 200 and not rob.error: rp.parse(rob.body.splitlines())
    elif rob.status in (404,410): rp.parse([]); robot_state='absent'
    else: rp.parse(['User-agent: *','Disallow: /']); robot_state='unavailable: conservative block'
    if hasattr(fetch, 'delay'):
        requested_delay = rp.crawl_delay(AGENT)
        rate = rp.request_rate(AGENT)
        fetch.delay = max(fetch.delay, requested_delay or 0, rate.seconds / rate.requests if rate and rate.requests else 0)
        if fetch.delay > 60: raise ValueError('Robots rate exceeds supported crawl delay; stop rather than overload')
    # Sitemap discovery, limited to 5 documents, XML only, same origin. No external URL fetching.
    candidates = [normalize(x,root) for x in (rp.site_maps() or [root+'/sitemap.xml'])]; pending=deque(x for x in candidates if x and origin(x)==scope); sm_seen=set(); sitemap=set(); sitemap_complete=True
    while pending and len(sm_seen)<5:
        u=pending.popleft()
        if u in sm_seen: continue
        sm_seen.add(u)
        if not rp.can_fetch(AGENT,u): sitemap_complete=False; continue
        res=fetch(u)
        if res.status!=200 or res.error: sitemap_complete=False; continue
        try:
            if '<!DOCTYPE' in res.body.upper(): raise ValueError('DTD not supported')
            doc=ET.fromstring(res.body); kind=doc.tag.split('}')[-1]
            for entry in list(doc)[:2000]:
                loc=next((x.text for x in entry if x.tag.split('}')[-1]=='loc'),None); target=normalize(loc or '',u) if loc else None
                if target and origin(target)==scope:
                    if kind=='sitemapindex': pending.append(target)
                    elif kind=='urlset': sitemap.add(target)
            if len(doc)>2000: sitemap_complete=False
        except (ET.ParseError,ValueError): sitemap_complete=False
    if pending: sitemap_complete=False
    queue=deque([(start,0,'link')]); queued={start}; pages={}; issues=[]; edges=set(); discovered_links={start}; redirect_edges={}
    def issue(url,code,evidence=''):
        severity,category,action=RULES[code]; issues.append(dict(url=url,code=code,severity=severity,category=category,evidence=str(evidence),action=action))
    def enqueue(u,depth,source):
        if u not in queued and len(queued)<max_pages*10:
            queued.add(u); queue.append((u,depth,source))
    sitemap_added=False
    while len(pages)<max_pages:
        if not queue:
            if sitemap_added: break
            sitemap_added=True
            for u in sorted(sitemap): enqueue(u,0,'sitemap')
            if not queue: break
        u,depth,source=queue.popleft()
        if u in pages: continue
        p=dict(url=u,depth=depth,source=source,status=0,state='unknown',title='',description='',h1=0,canonical='',words=0,images=0,missing_alt=0,empty_alt=0,structured_data=0,internal_links=0,lang='',redirect_to='',content_type='')
        pages[u]=p
        if not rp.can_fetch(AGENT,u): p['state']='blocked'; issue(u,'robots_blocked',robot_state); continue
        r=fetch(u); p['status']=r.status; p['content_type']=r.headers.get('content-type','')
        if r.error: p['state']='error'; issue(u,'fetch_error',r.error); continue
        if r.status==429 or (r.status==503 and 'retry-after' in r.headers):
            p['state']='error'; issue(u,'http_error',r.status); break
        if r.status in (301,302,303,307,308):
            p['state']='redirect'; target=normalize(r.headers.get('location',''),u) if r.headers.get('location') else None; p['redirect_to']=target or ''; issue(u,'redirect',target or 'Missing Location')
            if target and origin(target)==scope: redirect_edges[u]=target; enqueue(target,depth,source)
            elif not target: issue(u,'redirect_problem','Invalid Location')
            continue
        if not 200<=r.status<300: p['state']='error'; issue(u,'http_error',r.status); continue
        if 'html' not in p['content_type'].lower(): p['state']='non_html'; continue
        parser=PageParser(); parser.feed(r.body); parser.close(); base=normalize(parser.base,u) if parser.base else u; base=base or u
        p.update(title=' '.join((parser.titles or [''])[0].split()),description=' '.join((parser.descriptions or [''])[0].split()),h1=len(parser.h1),words=len(' '.join(parser.text).split()),images=parser.images,missing_alt=parser.missing_alt,empty_alt=parser.empty_alt,structured_data=len(parser.jsonld),lang=parser.lang)
        directives=' '.join(parser.robots+[r.headers.get('x-robots-tag','')]).lower().replace(',',' ').split(); noindex='noindex' in directives or 'none' in directives; nofollow='nofollow' in directives or 'none' in directives
        p['state']='noindex' if noindex else 'indexable_candidate'; canonical=normalize(parser.canonicals[0],base) if parser.canonicals and parser.canonicals[0] else None; p['canonical']=canonical or ''
        if noindex: issue(u,'noindex','Meta robots or X-Robots-Tag')
        if len(parser.canonicals)>1 or (parser.canonicals and not canonical):
            issue(u,'canonical_invalid',len(parser.canonicals)); p['state']='canonical_invalid' if not noindex else p['state']
        elif not canonical and not noindex: issue(u,'canonical_missing')
        elif canonical and canonical!=u: issue(u,'canonical_other',canonical); p['state']='canonicalized' if not noindex else p['state']
        if not p['title']: issue(u,'title_missing')
        elif not 15<=len(p['title'])<=65: issue(u,'title_length',len(p['title']))
        if not p['description']: issue(u,'description_missing')
        if not p['h1']: issue(u,'h1_missing')
        elif p['h1']>1: issue(u,'h1_multiple',p['h1'])
        if p['missing_alt']: issue(u,'alt_missing',p['missing_alt'])
        if not p['lang']: issue(u,'lang_missing')
        if p['words']<50: issue(u,'thin_text',p['words'])
        for blob in parser.jsonld:
            try: json.loads(blob)
            except (ValueError,TypeError): issue(u,'jsonld_invalid','Invalid JSON-LD'); break
        for href,nf in parser.links:
            target=normalize(href,base)
            if not target or origin(target)!=scope: continue
            edges.add((u,target))
            if not (nf or nofollow) and depth<max_depth:
                if source=='link': discovered_links.add(target)
                enqueue(target,depth+1,source)
        p['internal_links']=sum(1 for a,b in edges if a==u)
    for u in sorted(redirect_edges):
        chain={u}; t=redirect_edges[u]; n=1
        while t in redirect_edges and t not in chain and n<11: chain.add(t); t=redirect_edges[t]; n+=1
        if t in chain or n>5: issue(u,'redirect_problem','Loop or more than five observed hops')
    for a,b in sorted(edges):
        if b in pages and pages[b]['status']>=400: issue(a,'broken_internal_link',b)
    for u,p in pages.items():
        c=p['canonical']; target=pages.get(c)
        if c and c!=u and target and target['state'] in ('error','blocked','redirect','noindex'): issue(u,'canonical_target_error',c)
        if u in sitemap and p['state']!='indexable_candidate': issue(u,'sitemap_nonindexable',p['state'])
        if u in sitemap and u not in discovered_links and p['source']=='sitemap': issue(u,'sitemap_orphan','Not found via followed links within crawl limits')
    for key,code in [('title','title_duplicate'),('description','description_duplicate')]:
        grouped=defaultdict(list)
        for u,p in pages.items():
            if p['state']=='indexable_candidate' and p[key]: grouped[p[key].casefold()].append(u)
        for us in grouped.values():
            if len(us)>1:
                for u in us: issue(u,code,f'{len(us)} candidate pages share this value')
    counts=Counter(i['url'] for i in issues)
    for p in pages.values(): p['issue_count']=counts[p['url']]; p['in_sitemap']=p['url'] in sitemap
    severity=Counter(i['severity'] for i in issues); states=Counter(p['state'] for p in pages.values())
    return {'meta':{'schema_version':1,'origin':root,'start':start,'max_pages':max_pages,'max_depth':max_depth,'robots':robot_state,'sitemap_complete':sitemap_complete,'crawl_limited':bool(queue or (not sitemap_added and sitemap- set(pages)) or getattr(fetch,'stopped',False)),'sitemap_urls':len(sitemap),'unvisited_sitemap_urls':len(sitemap-set(pages)),'mode':'local audit'},'summary':{'urls':len(pages),'issues':len(issues),'severity':dict(severity),'states':dict(states),'edges':len(edges)},'pages':sorted(pages.values(),key=lambda x:x['url']),'issues':sorted(issues,key=lambda x:(['Critical','High','Medium','Low','Info'].index(x['severity']),x['code'],x['url'],x['evidence'])),'edges':[{'source':a,'target':b} for a,b in sorted(edges)]}
