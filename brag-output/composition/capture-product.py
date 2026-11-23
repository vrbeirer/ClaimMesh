"""Capture the ClaimMesh UI with a staged response and a temporary Vite instance."""
from pathlib import Path
import subprocess
from time import sleep
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


ASSETS = Path(__file__).resolve().parent / 'assets' / 'ui'
SITE = Path(__file__).resolve().parents[2] / 'web'
URL = 'http://127.0.0.1:5181/'
APOLLO = 'The first crewed Moon landing happened in 1969.'
VENUS = 'Venus is the third planet from the Sun.'
RESPONSE = {'claims': [
    {'claim': APOLLO, 'verdict': 'verified', 'confidence': 0.98, 'retries_used': 0,
     'sources': [{'title': 'Apollo 11 · NASA', 'url': 'https://www.nasa.gov/mission/apollo-11/'}]},
    {'claim': VENUS, 'verdict': 'false', 'confidence': 0.99, 'retries_used': 0,
     'sources': [{'title': 'Venus Facts · NASA Science', 'url': 'https://science.nasa.gov/venus/venus-facts/'}]},
]}


def capture():
    ASSETS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', args=['--disable-gpu'], timeout=15000)
        page = browser.new_page(viewport={'width': 1120, 'height': 1050}, device_scale_factor=2)
        page.goto(URL, wait_until='networkidle', timeout=15000)
        page.evaluate('document.fonts.ready')
        page.add_style_tag(content='''
            .workspace { font-size: 17px; }
            .section-heading h2 { font-size: 29px; }
            .claim h3, .empty h3 { font-size: 22px; }
            .sources, .empty p { font-size: 17px; }
            .input-modes button, .actions button { font-size: 17px; }
            .input-meta, .platform-select select { font-size: 15px; }
            textarea[data-slot=textarea] { font-size: 19px; resize: none; }
            .mono { font-size: 13px; }
            .verdict { font-size: 13px; }
        ''')
        workspace = page.locator('.workspace')
        input_box = page.locator('#post-text')
        button = page.get_by_role('button', name='Check claims')
        workspace.screenshot(path=ASSETS / 'empty.png')
        input_box.fill(f'{APOLLO}\n{VENUS}')
        input_box.blur()
        workspace.screenshot(path=ASSETS / 'filled.png')
        bounds = workspace.bounding_box()
        target = button.bounding_box()
        pointer = [round((target['x'] + target['width'] * 0.7 - bounds['x']) / bounds['width'], 5),
                   round((target['y'] + target['height'] * 0.6 - bounds['y']) / bounds['height'], 5)]
        print(f'Pointer target ratios: {pointer}')

        def answer(route):
            route.fulfill(json=RESPONSE)

        pending = []
        page.route('**/api/check', lambda route: pending.append(route))
        button.click()
        page.get_by_text('Checking the post').wait_for()
        page.mouse.move(10, 10)
        page.evaluate('''() => document.getAnimations().forEach(animation => {
            animation.pause();
            animation.currentTime = 750;
        })''')
        workspace.screenshot(path=ASSETS / 'checking.png')
        answer(pending.pop())
        page.get_by_text('2 FOUND').wait_for()
        verdict = page.locator('.result-pane')
        verdict.screenshot(path=ASSETS / 'verdict.png')
        print('Verdict bounds:', verdict.bounding_box())
        print('Source bounds:', [link.bounding_box() for link in verdict.get_by_role('link').all()])
        browser.close()


if __name__ == '__main__':
    server = subprocess.Popen(
        ['node', 'node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '5181', '--strictPort'],
        cwd=SITE,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        for attempt in range(40):
            try:
                with urlopen(URL, timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                sleep(0.25)
        else:
            raise RuntimeError('The temporary ClaimMesh preview did not start.')
        capture()
    finally:
        server.terminate()
        server.wait(timeout=10)
