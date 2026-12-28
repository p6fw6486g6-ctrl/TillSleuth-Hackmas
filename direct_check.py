"""Fresh guest sessions through the deployed-mode entry point, loopback only."""
from playwright.sync_api import sync_playwright
import os,subprocess,sys,artwork
url='http://127.0.0.1:8080'
launch=[sys.executable,'-I','-B',sys.argv[2],'--trusted-host','127.0.0.1:8080'] if sys.argv[1:2]==['--snapshot'] else [sys.executable,'-B','app.py','--serve-guest','--bind','127.0.0.1','--trusted-host','127.0.0.1:8080']
server=subprocess.Popen(launch,stdout=subprocess.PIPE,text=True)
try:
    assert 'ready' in server.stdout.readline()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('TEST_BROWSER'))
        for width,height in [(320,568),(390,844),(1280,800)]:
            for path in ['/sample','/']:
                page=browser.new_page(viewport=dict(width=width,height=height),is_mobile=width<500,has_touch=width<500,reduced_motion='reduce')
                page.set_default_timeout(4000)
                errors=[]
                requests=[]
                page.on('pageerror',lambda error:errors.append(str(error)))
                page.on('request',lambda req:requests.append((req.method,req.url)))
                page.on('requestfailed',lambda req:errors.append(req.url))
                before=page.request.get(url+'/data').body()
                assert page.goto(url+path).status==200
                if path=='/':
                    assert page.locator('#hero').is_visible()
                    page.click('#sample')
                page.get_by_text('Read-only guest sample').wait_for()
                assert page.locator('h2').inner_text()=='Mallow Pier'
                assert not page.locator('#sample,#decision').count()
                for selector in ['.intro','select','#preview']:
                    rect=page.locator(selector).bounding_box()
                    assert rect['y']>=0 and rect['y']+rect['height']<=height,(width,selector,rect)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                def check_art():
                    page.locator('.sundae img').evaluate_all('imgs=>Promise.all(imgs.map(i=>i.decode()))')
                    assert not page.locator('[data-cherry],#decision').count()
                    assert 'Case closed.' not in page.locator('body').inner_text()
                check_art()
                page.click('#preview')
                check_art()
                assert '1 → 0' in page.locator('#guide').inner_text()
                page.click('#near')
                assert 'HOLD' in page.locator('h2').inner_text()
                assert not page.locator('#decision,[data-cherry]').count()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                page.select_option('select',index=3)
                check_art()
                assert 'Reconciled sample' in page.locator('body').inner_text()
                page.click('.intro')
                page.wait_for_selector('#hero')
                assert page.url==url+'/'
                page.goto(url+'/sample')
                page.get_by_text('Read-only guest sample').wait_for()
                assert page.locator('h2').inner_text()=='Mallow Pier'
                assert before==page.request.get(url+'/data').body()
                assert not errors,errors
                assert all(m=='GET' and u in [url+p for p in ['/','/sample','/ui.js','/data',*artwork.GUEST]] for m,u in requests),requests
                print(width,path,'passed')
                page.close()
        browser.close()
finally:
    server.terminate()
    server.wait()
