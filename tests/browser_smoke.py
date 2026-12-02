"""Real desktop and mobile Chromium acceptance, no network calls."""
from pathlib import Path
from threading import Thread
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect
import os,re

def main():
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory='docs'))
    Thread(target=server.serve_forever,daemon=True).start();out=Path('artifacts');out.mkdir(exist_ok=True)
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox'])
            for width,height,label in [(1440,1000,'desktop'),(390,844,'mobile')]:
                page=browser.new_page(viewport={'width':width,'height':height},color_scheme='light',accept_downloads=True)
                errors=[];page.set_default_timeout(5000);page.on('pageerror',lambda e:errors.append(str(e)));page.route('https://**',lambda route:route.abort())
                if os.getenv('INLINE_BROWSER_TEST')=='1': page.set_content(re.sub(r'@import[^;]+;', '', Path('docs/index.html').read_text(encoding='utf-8')),wait_until='domcontentloaded')
                else: page.goto(f'http://127.0.0.1:{server.server_port}/',wait_until='domcontentloaded')
                expect(page.locator('#quality')).to_have_text('✓ Verified snapshot');expect(page.locator('#kpis .card')).to_have_count(4)
                for theme in ['light','dark']:
                    if theme=='dark':page.locator('#theme').click()
                    expect(page.locator('html')).to_have_attribute('data-theme',theme)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                    page.screenshot(path=str(out/f'{label}-{theme}.png'),full_page=True)
                page.locator('nav a[href="#pages"]').click();page.locator('#search').fill('/products/desk');expect(page.locator('#results tbody tr')).to_have_count(1);page.locator('[data-url]').click();expect(page.locator('#detail')).to_contain_text('Modern Furniture')
                with page.expect_download() as download:page.locator('#export').click()
                assert download.value.suggested_filename=='seo-pages.csv';assert '/products/desk' in Path(download.value.path()).read_text()
                page.locator('nav a[href="#issues"]').click();page.locator('#filter').select_option('Critical');expect(page.locator('#results tbody tr')).to_have_count(1);expect(page.locator('#results tbody')).to_contain_text('http error');page.screenshot(path=str(out/f'{label}-issues.png'),full_page=True)
                for route,title in [('index','Indexability & sitemap'),('links','Internal link graph'),('quality','Audit integrity'),('guide','Methodology')]:
                    print(label,route,flush=True);page.locator(f'nav a[href="#{route}"]').click();expect(page.locator('#title')).to_have_text(title);assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                    if route=='quality':expect(page.locator('.check-row .ok')).to_have_count(9)
                assert not errors,errors;page.close()
            browser.close()
    finally:server.shutdown()
if __name__=='__main__':main()
