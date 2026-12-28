"""Read-only Windows dashboard smoke test, except reversible notification toggle."""
from playwright.sync_api import sync_playwright, expect
import json
import sys
from urllib.request import Request, urlopen

url = sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8766/'

def load():
    request = Request(url+'api/load', data=b'{"id":-1}', headers={'X-LoginWatch':'1'})
    return json.load(urlopen(request,timeout=10))


if __name__ == '__main__':
    original = load()
    state = original['live']
    print(state['channel'],original['report']['summary'],state['error'])
    assert state['channel'] and not state['error']
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        errors=[]
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(url)
        expect(page.locator('.livebar strong')).to_have_text('Windows 实时监控')
        stamp = page.locator('#health').inner_text()
        expect(page.locator('#health')).not_to_have_text(stamp, timeout=12500)
        page.locator('[data-key=logs]').click()
        if original['report']['events']:
            expect(page.locator('tbody tr').first).to_be_visible()
        page.locator('[data-key=settings]').click()
        page.locator('[data-act=notifications]').click()
        expect(page.locator('[data-act=notifications]')).to_have_text('开启通知' if state['notifications'] else '关闭通知')
        page.locator('[data-act=notifications]').click()
        expect(page.locator('[data-act=notifications]')).to_have_text('关闭通知' if state['notifications'] else '开启通知')
        page.locator('[data-act=mode]').click()
        expect(page.locator('.livebar strong')).to_have_text('离线分析')
        page.locator('[data-act=mode]').click()
        expect(page.locator('.livebar strong')).to_have_text('Windows 实时监控')
        page.locator('[data-key=reports]').click()
        if state['channel']!='Security':
            expect(page.locator('#content')).to_contain_text('失败事件未覆盖')
        browser.close()
        assert not errors,errors
    current=load()
    assert current['live']['checked']>state['checked']
    print('Live UI, mode switch, notification preferences and polling PASS')
