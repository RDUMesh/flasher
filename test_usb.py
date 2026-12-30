"""Exercise the USB Client without opening a physical port."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

url = sys.argv[1].rstrip('/') + '/usb/'
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.set_default_timeout(9000)
    if '--preview' in sys.argv:
        for name in ('', 'client.js'):
            page.route(url + name, lambda route, req, file=name: route.fulfill(
                path=Path('site/usb') / (file or 'index.html')))
    page.add_init_script("""
    let input, nameBytes = [82,68,85]
    window.commands = []
    Object.defineProperty(navigator, 'serial', {value:{requestPort:async () => {
      if (!window.ready) throw new DOMException('Cancelled','NotFoundError')
      return {
        open:async ({baudRate}) => {if (baudRate !== 115200) throw Error()},
        close:async () => {window.closedPort = true},
        readable:new ReadableStream({start(c){input = c}}),
        writable:new WritableStream({write(frame){
          const [start,len,hi,cmd,...rest] = frame
          if (start !== 60 || len !== rest.length+1 || hi) throw Error()
          commands.push(cmd)
          if (window.silent) return
          let reply
          if (cmd === 22) {
            reply = new Uint8Array(82)
            reply.set([13,10])
            reply.set([82,65,75],20)
          } else if (cmd === 1) {
            reply = new Uint8Array(58+nameBytes.length)
            reply[0] = 5
            new DataView(reply.buffer).setUint32(48,915000,true)
            reply.set(nameBytes,58)
          } else if (cmd === 8) {
            nameBytes = rest
            reply = [0]
          } else throw Error()
          input.enqueue(new Uint8Array([62,1,0,129,62,reply.length]))
          input.enqueue(new Uint8Array([0,...reply]))
        }})
      }
    }}})
    """)
    page.goto(url)
    page.click('#connect')
    page.get_by_text('Connection canceled.').wait_for()
    page.evaluate('window.ready=true')
    page.click('#connect')
    page.wait_for_selector('#info')
    assert '915 MHz' in page.inner_text('#radio')
    assert page.evaluate('commands') == [22, 1]
    page.fill('input', 'Durham')
    page.click('#rename button')
    page.get_by_text('Name saved.').wait_for()
    assert page.evaluate('commands') == [22, 1, 8, 1]
    page.click('#connect')
    page.get_by_text('Disconnected.').wait_for()
    assert page.evaluate('window.closedPort') and not page.is_visible('#info')
    page.evaluate('window.silent=true')
    page.click('#connect')
    page.get_by_text('No response.', exact=False).wait_for()
    assert page.is_enabled('#connect') and not page.is_visible('#info')
    print('USB cancel, fragmented replies, rename, disconnect and timeout passed')
