"""Exercise the real polling loop with an isolated, deterministic source."""
import sys
import threading
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import create
from monitor import Monitor, SECURITY
from test_monitor import event


if __name__ == '__main__':
    pending = [event(i) for i in range(1,5)]
    notices = []
    def reader(previous):
        snapshot = pending.copy()
        if previous == len(snapshot):
            return None
        return SECURITY, len(snapshot), snapshot, 0

    watch = Monitor(reader, notices.append)
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        with create(0, Path(temp)/'demo.sqlite', watch) as http:
            threading.Thread(target=http.serve_forever,daemon=True).start()
            browser = pw.chromium.launch()
            try:
                page = browser.new_page()
                page.goto(f'http://127.0.0.1:{http.server_port}/')
                expect(page.locator('.metric strong')).to_have_text('4')
                pending.append(event(5))
                expect(page.locator('.metric strong')).to_have_text('5',timeout=12500)
                expect(page.locator('.pill')).to_have_text('中危')
                pending.append(event(6,4624))
                expect(page.locator('.pill')).to_have_text('高危',timeout=12500)
                assert notices==[1,1]
                page.locator('td button').first.click()
                expect(page.locator('article')).to_have_count(6)
                page.locator('[data-act=review]').click()
                expect(page.locator('dialog')).not_to_be_visible()
                assert watch.report['alerts'][0]['reviewed']
                print('New events, automatic refresh, alert upgrade and review PASS')
            finally:
                browser.close()
                watch.stop.set()
                http.shutdown()
