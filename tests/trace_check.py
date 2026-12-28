"""End-to-end trace and redaction tests with isolated synthetic data."""
import json
import sys
import threading
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import create


def run(page,url,work):
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_default_timeout(4500)
    def click(key):
        page.locator('[data-act="'+key+'"]').first.click()
    page.goto(url)
    page.locator('[data-key=trace]').click()
    page.locator('#traceSearch').fill('alice')
    click('trace-open')
    expect(page.locator('.traceGrid')).to_be_visible()
    click('trace-reset')
    click('trace-demo')
    expect(page.locator('.eventRow')).to_have_count(9)
    click('trace-tree')
    click('trace-plus')
    click('trace-fit')
    page.locator('.excluded').click()
    expect(page.locator('#traceEvidence')).to_contain_text('不能归入')
    page.locator('.certain').first.click()
    expect(page.locator('#traceEvidence')).to_contain_text('SubjectLogonId')
    page.screenshot(path='reports/trace.png',full_page=True)
    page.locator('#memo').fill('<script>private-note</script>')
    page.locator('#judgment').select_option('证据不足')
    click('trace-export')
    for kind in ('json','html'):
        with page.expect_download() as download:
            click('trace-'+kind)
        path=work/('case.'+kind)
        download.value.save_as(path)
        data=path.read_text(encoding='utf8')
        assert all(s not in data for s in ['alice','192.0.2.12','notepad.exe','LAB-PC','private-note','0x72f'])
        assert '证据不足' in data
    page.check('#rawTrace')
    expect(page.locator('#tracePreview')).to_contain_text('alice')
    with page.expect_download() as download:
        click('trace-html')
    download.value.save_as(work/'raw.html')
    assert '&lt;script&gt;private-note' in (work/'raw.html').read_text(encoding='utf8')
    click('close')
    page.set_viewport_size(dict(width=390,height=844))
    click('theme')
    click('trace-time')
    page.locator('#traceFilter').select_option('同会话')
    expect(page.locator('.eventRow')).to_have_count(3)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.locator('[data-key=home]').click()
    click('detail')
    click('trace-alert')
    expect(page.locator('.traceSummary')).to_contain_text('离线批次')
    page.locator('[data-key=logs]').click()
    click('trace-open')
    expect(page.locator('.traceSummary')).to_be_visible()
    assert not errors,errors
    print('Trace navigation, evidence, scopes, export, mobile PASS')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        with create(0,Path(tmp)/'test.sqlite') as http:
            threading.Thread(target=http.serve_forever,daemon=True).start()
            browser=pw.chromium.launch()
            try:
                Path('reports').mkdir(exist_ok=True)
                run(browser.new_page(viewport=dict(width=1440,height=960)),f'http://127.0.0.1:{http.server_port}/',Path(tmp))
            finally:
                browser.close()
                http.shutdown()
