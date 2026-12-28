"""Optional developer check. Uses disposable SQLite databases."""
from playwright.sync_api import sync_playwright
import subprocess,sys,os,json
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get("TEST_BROWSER"))
    for width in (320,360,390,1280):
        server=subprocess.Popen([sys.executable,'-B','-c',"from app import start;start(':memory:',0)"],stdout=subprocess.PIPE,text=True)
        try:
            url=server.stdout.readline().strip()
            page=browser.new_page(viewport={'width':width,'height':760},reduced_motion='reduce')
            errors=[]
            external=[]
            page.on('request',lambda req:external.append(req.url) if not req.url.startswith(url+'/') else None)
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.set_default_timeout(3500)
            page.goto(url)
            def check(cherry=False,balanced=False):
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
                assert page.locator('[data-cherry]').count()==int(cherry)
                assert page.locator('.sundae[role="img"]').count()==1
                assert page.locator('.profit').count()==int(cherry or balanced)
                page.locator('.sundae img').evaluate_all('imgs=>Promise.all(imgs.map(i=>i.decode()))')
                layers=page.locator('.sundae img').evaluate_all('imgs=>imgs.map(i=>i.src.split("/").pop().slice(0,2))')
                assert layers==sorted(set(layers)) and '01' in layers and '05' in layers
                assert ('06' in layers)==cherry
                assert page.locator('.sundae img').evaluate_all('imgs=>imgs.every(i=>i.naturalWidth===1200 && i.naturalHeight===952 && i.width===imgs[0].width && i.height===imgs[0].height)')
                assert ('Case closed.' in page.locator('body').inner_text())==cherry
                assert not errors,errors
                assert not external,external
            check()
            page.click('#sample')
            page.wait_for_selector('#decision')
            assert page.locator('h2').evaluate('el=>document.activeElement===el')
            def inspect_receipt():
                region=page.get_by_role('article',name='Recorded test · October invoice')
                assert region.is_visible()
                assert '1 call · 651 ms' in region.inner_text()
                assert '0 model calls' in region.inner_text()
                region.locator('summary').focus()
                page.keyboard.press('Enter')
                assert region.locator('pre').is_visible()
                saved=json.loads(region.locator('pre').inner_text())
                assert saved['status']=='owner_review_required' and saved['stub_calls']==0
                check()
                page.keyboard.press('Enter')
                assert not region.locator('pre').is_visible()
            inspect_receipt()
            page.click('#deposits summary')
            for text in ['$3,100.00','$1,700.00','2026-11-02','Mallow Pier-2026-10-bank1']:
                assert text in page.locator('#deposits').inner_text()
            page.click('#costs summary')
            assert '-$50.25' in page.locator('#costs').inner_text()
            page.click('.raw summary >> nth=0')
            assert 'sha256' in page.locator('.raw[open]').inner_text()
            page.focus('#review')
            page.keyboard.press('Enter')
            assert page.locator('#rule').evaluate('el=>document.activeElement===el')
            check()
            page.click('#other')
            page.get_by_text('Suspected short pay',exact=True).last.wait_for()
            check()
            page.click('#other')
            payload=page.request.get(url+'/data').json()
            assert payload['cases'][0]['metrics']['label_reviews']==1
            for endpoint,origin,token in [('/approve','https://invalid.example',payload['token']),('/approve',url,'0'*64),('/unlisted',url,payload['token'])]:
                assert page.request.post(url+endpoint,headers={'Origin':origin},data=token).status in (403,409)
            assert page.request.get(url+'/data').json()['history']==[]
            assert page.request.get(url+'/sample').status==404
            assert page.request.get(url+'/case.sqlite').status==404
            assert page.request.get(url+'/owner_agent.py').status==404
            assert page.request.post(url+'/infer',headers={'Origin':url},data=payload['token']).status==403
            page.click('#decision')
            page.get_by_text('Reopen & revoke rule').wait_for()
            check(True)
            page.click('#nov')
            page.get_by_text('$7,010.00',exact=True).wait_for()
            check(True)
            with page.expect_download() as download:
                page.click('a')
            report=json.loads(download.value.path().read_text())
            assert report['cold']['digest']==report['cases'][2]['digest']
            assert report['cases'][2]['metrics']['matches']==1
            assert report['recorded_test']==payload['recorded_test']
            assert report['token'] is None
            page.click('#near')
            assert 'CLOUD CURD 9L' in page.locator('#guide').inner_text()
            assert 'HOLD' in page.locator('h2').inner_text()
            assert not page.locator('#decision').count()
            check()
            page.click('#schema')
            page.get_by_text('Changed invoice schema',exact=False).wait_for()
            check()
            page.click('#store')
            assert 'HOLD · Other store' in page.locator('h2').inner_text()
            assert 'Frostbell Hill' in page.locator('#guide').inner_text()
            check()
            page.select_option('select',index=0)
            page.click('#decision')
            page.get_by_text('Approve exact rule').wait_for()
            check()
            page.close()
            print(width,'owner passed')
            proxy='--service' in sys.argv
            launch=['app.py','--serve-guest','--bind','127.0.0.1','--trusted-host','127.0.0.1:8080',
                    '--trusted-host','sample-123.sprites.app'] if proxy else ['-c',"from app import start;start(port=0,guest=True)"]
            guest=subprocess.Popen([sys.executable,'-B',*launch],stdout=subprocess.PIPE,text=True)
            try:
                url=guest.stdout.readline().strip()
                if proxy:
                    assert url=='Read-only guest ready on port 8080'
                    url='http://127.0.0.1:8080'
                page=browser.new_page(viewport={'width':width,'height':760},reduced_motion='reduce')
                page.on('request',lambda req:external.append(req.url) if not req.url.startswith(url+'/') else None)
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.set_default_timeout(3500)
                page.goto(url)
                page.click('#sample')
                page.get_by_text('Read-only guest sample').wait_for()
                check()
                assert not page.locator('#decision').count()
                inspect_receipt()
                page.click('#preview')
                assert '1 → 0' in page.locator('#guide').inner_text()
                check()
                page.click('#near')
                assert 'HOLD' in page.locator('h2').inner_text()
                check()
                page.click('#schema')
                assert 'HOLD · Changed schema' in page.locator('h2').inner_text()
                check()
                page.click('#store')
                assert 'HOLD · Other store' in page.locator('h2').inner_text()
                check()
                page.click('#oct')
                assert not page.locator('#decision').count()
                for route in ('/approve','/reopen','/infer','/gemini','/owner-live-free-once'):
                    assert page.request.post(url+route,headers={'Origin':url},data=payload['token']).status==(405 if proxy else 403)
                g=page.request.get(url+'/review.json').json()
                assert g['history']==[] and g['token'] is None
                page.select_option('select',index=3)
                page.get_by_text('$7,050.00',exact=True).wait_for()
                check(balanced=True)
                page.select_option('select',index=1)
                check()
                page.close()
                print(width,'service passed' if proxy else 'guest passed')
            finally:
                guest.terminate()
                guest.wait()
        finally:
            server.terminate()
            server.wait()
    browser.close()
