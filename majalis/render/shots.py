"""بيصوّر صفحات HTML لصور PNG شفافة (1920×1080) بمتصفح خفي."""
import os


class Shooter:
    def __init__(self, chrome=None):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        kw = {}
        exe = chrome or os.environ.get('MAJALIS_CHROME')
        if exe:
            kw['executable_path'] = exe
        self.browser = self._pw.chromium.launch(**kw)
        self.page = self.browser.new_page(viewport={'width': 1920, 'height': 1080})

    def shot(self, html_doc, out_png):
        self.page.set_content(html_doc, wait_until='load')
        self.page.evaluate('document.fonts.ready.then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))')
        tmp = out_png + '.tmp.png'
        self.page.screenshot(path=tmp, omit_background=True)
        os.replace(tmp, out_png)
        return out_png

    def close(self):
        self.browser.close()
        self._pw.stop()
