"""Exercise real production packages with a simulated Nordic transfer."""
import sys
from playwright.sync_api import sync_playwright

url = sys.argv[1].rstrip('/')
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={'width': 320, 'height': 800})
    page.add_init_script("""Object.defineProperty(navigator, 'serial', {
      value: {requestPort: async () => ({getInfo: () => ({usbVendorId:123, usbProductId:100})})}
    })""")
    page.goto(url)
    page.click('.board[value=rak_4631]')
    page.evaluate("""async () => {
        const {Dfu} = await import('/lib/dfu.js')
        Dfu.prototype.sendImage = async function(image, progress) {
            window.written = image.firmware.length
            progress(window.written)
        }
    }""")
    for family, name in [('meshcore', 'manifest'), ('cascade', 'cascade')]:
        page.check('#options input[value=' + family + ']')
        current = page.request.get(url + '/' + name + '.json').json()
        assert page.input_value('#revision') == 'current'
        page.select_option('#revision', 'previous')
        assert page.evaluate('document.body.scrollWidth') == 320
        previous = current['previous']
        assert 'previous' not in previous and previous['folder'] != current['folder']
        prefix = '/firmware/' + previous['folder'] + '/rak_4631'
        assert page.get_attribute('#download', 'href') == prefix + '.uf2'
        page.check('#match')
        page.evaluate('window.written = 0')
        with page.expect_response(url + prefix + '.zip') as response:
            page.click('#install')
        assert response.value.ok
        page.wait_for_function('window.written > 0')
        page.wait_for_selector('#pair')
        print(family, previous['folder'], 'verified')
    browser.close()
