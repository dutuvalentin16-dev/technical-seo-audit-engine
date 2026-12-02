"""Deterministic fictional storefront. No network calls, real brands or personal data."""
from .engine import Response, audit
ROOT='https://store.example.test'

def fixture():
    pages={}
    def html(path,title,description='A fictional product listing for the demonstration storefront.',heading='Explore the collection',canonical=None,links=(),extra='',body='',lang='en',headers=None):
        href=canonical if canonical is not None else path
        head=(f'<title>{title}</title>' if title else '')+(f'<meta name="description" content="{description}">' if description else '')+(f'<link rel="canonical" href="{href}">' if href else '')
        text=' Explore fictional collections, product specifications, availability and useful shopping information. This example content is generated for a repeatable crawl test and does not describe any real business or customer. '*3
        content=f'<html lang="{lang}"><head>{head}{extra}</head><body>{f"<h1>{heading}</h1>" if heading else ""}<p>{text}</p>{body}'+''.join(f'<a href="{l}">View page</a>' for l in links)+'</body></html>'
        pages[ROOT+path]=Response(200,content,{'content-type':'text/html; charset=utf-8',**(headers or {})})
    nav=['/collections','/products/desk','/products/lamp','/products/chair','/products/shelf','/guides','/sale','/account','/old-category','/missing','/private/stock','/search?q=desk','/loop-a','/assets/catalog.pdf','/help','/international']
    html('/','Example Store | Furniture and Home Essentials',links=nav,description='Browse the fictional example store and its catalog.')
    html('/collections','Furniture Collections | Example Store',links=['/products/desk','/products/lamp','/products/chair','/products/shelf','/products/table','/products/rug','/products/plant','/products/mirror','/products/storage','/products/clock'],description='Explore all fictional collections.')
    for name in ['desk','lamp','chair','shelf','table','rug','plant','mirror','storage','clock']:
        title='Modern Furniture | Example Store' if name in ('desk','lamp') else f'{name.title()} Collection | Example Store'
        html('/products/'+name,title,description='' if name=='chair' else f'Explore the fictional {name} collection.',heading='' if name=='shelf' else name.title(),body='<img src="/assets/a.png">' if name in ('desk','plant') else '<img src="/assets/a.png" alt="">',extra='<script type="application/ld+json">{"@type":</script>' if name=='lamp' else '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Product","name":"Demo"}</script>',links=['/collections','/missing'] if name=='chair' else ['/collections'])
    html('/guides','Fictional Home Guide | Example Store',description='A sample guide for furniture buyers.',links=['/guides/care','/guides/materials','/guides/measure'])
    for name in ['care','materials','measure']: html('/guides/'+name,f'Furniture {name.title()} Guide | Example Store',description=f'Fictional guide to {name}.',links=['/guides'])
    html('/sale','',description='',canonical='',heading='Sale',links=['/collections'])
    html('/account','Account Area | Example Store',headers={'x-robots-tag':'noindex'},description='Fictional account information.')
    html('/search?q=desk','Search Results | Example Store',canonical='/collections',extra='<meta name="robots" content="noindex, follow">')
    html('/help','Help and Support | Example Store',description='Sample help information.',body='<h1>Another heading</h1>',lang='')
    html('/international','International Store | Example Store',canonical='/missing',description='Sample localized storefront.')
    html('/hidden','Hidden Collection | Example Store',description='An intentionally orphaned sitemap URL.')
    pages[ROOT+'/old-category']=Response(301,headers={'location':'/collections'})
    pages[ROOT+'/loop-a']=Response(302,headers={'location':'/loop-b'})
    pages[ROOT+'/loop-b']=Response(302,headers={'location':'/loop-a'})
    pages[ROOT+'/missing']=Response(404)
    pages[ROOT+'/assets/catalog.pdf']=Response(200,headers={'content-type':'application/pdf'})
    pages[ROOT+'/robots.txt']=Response(200,'User-agent: *\nDisallow: /private/\nSitemap: '+ROOT+'/sitemap.xml')
    sitemap=['/','/collections','/products/desk','/products/lamp','/products/chair','/products/shelf','/sale','/account','/old-category','/missing','/private/stock','/hidden','/international']
    pages[ROOT+'/sitemap.xml']=Response(200,'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(f'<url><loc>{ROOT+x}</loc></url>' for x in sitemap)+'</urlset>')
    return pages

def build_demo():
    pages=fixture(); result=audit(ROOT+'/',lambda u:pages.get(u,Response(404)),max_pages=100)
    result['meta']['mode']='synthetic demo';return result
