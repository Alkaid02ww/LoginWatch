"""Run from the project root with python tests/browser_check.py."""
import json
import sys
import threading
import tempfile
import urllib.request
import urllib.error
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import create


def check(page, url, work):
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.set_default_timeout(4500)
    button = lambda text: page.get_by_role('button', name=text, exact=True)
    click = lambda text: button(text).first.click()
    act = lambda name: page.locator('[data-act="'+name+'"]').first.click()
    page.goto(url)
    expect(page.locator('.metric strong')).to_be_visible()
    assert page.locator('tbody tr').count() == 4
    page.screenshot(path='reports/light.png',full_page=True)
    click('切换主题')
    page.reload()
    expect(page.locator('html')).to_have_class('dark')
    expect(page.locator('.metric')).to_be_visible()
    page.screenshot(path='reports/dark.png',full_page=True)
    page.locator('#plot svg').press('ArrowRight')
    page.locator('.legend button').first.click()
    assert page.locator('tbody tr').count() == 3
    click('多次失败后登录成功')
    page.keyboard.press('Escape')
    expect(page.locator('dialog')).not_to_be_visible()
    click('登录日志')
    click('下一页')
    page.locator('#search').fill('192.0.2.12')
    page.locator('#filter').select_option('success')
    assert page.locator('tbody tr').count() == 3
    click('安全概览')
    page.locator('#range').select_option('1')
    expect(page.locator('.metric strong')).to_have_text('1,695')
    page.set_viewport_size({'width':390,'height':844})
    assert page.locator('nav button').evaluate_all('buttons => buttons.every(b => b.scrollWidth <= b.clientWidth + 1)')
    page.screenshot(path='reports/mobile.png',full_page=True)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    click('导入日志')
    page.locator('#file').set_input_files(dict(name='bad.csv',mimeType='text/csv',buffer=b'x,y'))
    click('开始分析')
    expect(page.locator('#problem')).to_contain_text('缺少列')
    page.locator('#file').set_input_files('samples/demo.csv')
    click('开始分析')
    expect(page.locator('.metric strong')).to_have_text('8')
    act('errors')
    expect(page.locator('dialog')).to_contain_text('第 10 行')
    click('关闭')
    click('多次失败后登录成功')
    assert page.locator('article').count()==6
    click('标记已复核')
    expect(page.locator('dialog')).not_to_be_visible()
    page.reload()
    click('分析报告')
    expect(page.locator('#content')).to_contain_text('已复核 1 条')
    with page.expect_download() as download:
        click('下载 JSON 报告')
    out=work/'out.json'
    download.value.save_as(out)
    result=json.loads(out.read_text(encoding='utf8'))
    assert result['summary']['valid']==8 and result['alerts'][0]['reviewed']
    click('检测规则')
    page.locator('[name=count]').fill('6')
    click('保存并重新分析')
    expect(page.locator('.empty')).to_be_visible()
    click('系统设置')
    click('管理批次')
    act('remove')
    click('确认删除')
    expect(page.locator('dialog')).not_to_be_visible()
    click('切换批次')
    act('switch')
    expect(page.locator('footer')).to_contain_text('demo.csv')
    click('安全概览')
    expect(page.locator('.metric strong')).to_have_text('8')
    assert not errors, errors


if __name__=='__main__':
    Path('reports').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as engine:
        work=Path(tmp)
        with create(0,work/'tmp.sqlite') as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            url=f'http://127.0.0.1:{server.server_port}/'
            try:
                urllib.request.urlopen(urllib.request.Request(url+'api/load',data=b'{}'))
                raise AssertionError('missing request marker accepted')
            except urllib.error.HTTPError as err:
                assert err.code==403
            browser=engine.chromium.launch()
            page=browser.new_page(viewport={'width':1440,'height':900})
            try:
                check(page,url,work)
                print('Browser flow PASS')
            except Exception:
                page.screenshot(path='reports/error.png',full_page=True)
                print(page.locator('body').inner_text()[-500:])
                raise
            finally:
                browser.close()
                server.shutdown()
