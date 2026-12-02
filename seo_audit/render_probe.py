"""Offline JavaScript SEO demonstration: compare original HTML with rendered DOM.

The fixture is controlled by this project. No arbitrary website or uploaded HTML is executed.
"""
from .engine import PageParser
import json, os

FIXTURE='''<html lang="en"><head><title>Loading storefront</title></head><body><main id="app"></main><script>
document.title='Example Store | Rendered collection';
const heading=document.createElement('h1');heading.textContent='Rendered collection';document.querySelector('#app').append(heading);
const link=document.createElement('a');link.href='/collection';link.textContent='Collection';document.querySelector('#app').append(link);
const canonical=document.createElement('link');canonical.rel='canonical';canonical.href='https://store.example.test/rendered';document.head.append(canonical);
</script></body></html>'''

def signals(html):
    p=PageParser();p.feed(html);p.close()
    return {'titles':p.titles,'h1':p.h1,'canonicals':p.canonicals,'links':[x[0] for x in p.links]}

def probe():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        context=browser.new_context(service_workers='block');context.route('**/*',lambda r:r.abort())
        page=context.new_page();page.set_content(FIXTURE,wait_until='domcontentloaded');rendered=page.content();browser.close()
    return {'mode':'synthetic offline fixture','raw':signals(FIXTURE),'rendered':signals(rendered),'note':'Not a Googlebot rendering test or Core Web Vitals measurement.'}

if __name__=='__main__':
    result=probe()
    assert result['raw']['h1']==[] and result['rendered']['h1']==['Rendered collection']
    assert result['rendered']['canonicals']==['https://store.example.test/rendered']
    assert result['raw']['titles']!=result['rendered']['titles'] and result['rendered']['links']==['/collection']
    print(json.dumps(result,indent=2))
