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
        page.route(url+'**', lambda route: route.fulfill(
            path=Path('site/usb') / (route.request.url[len(url):] or 'index.html')))
    errors = []
    page.on('pageerror', lambda error: (errors.append(error), print(error)))
    page.on('console', lambda msg: print(msg.text) if msg.type == 'error' else None)
    page.add_init_script("""
    let input, nameBytes = [82,68,85]
    window.commands = []
    Object.defineProperty(navigator, 'serial', {value:{requestPort:async () => {
      if (!window.ready) throw new DOMException('Cancelled','NotFoundError')
      return {
        addEventListener:()=>{}, open:async ({baudRate}) => {if (baudRate !== 115200) throw Error()},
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
            reply.set([49,46,57],60)
          } else if (cmd === 1) {
            reply = new Uint8Array(58+nameBytes.length)
            reply[0] = 5
            new DataView(reply.buffer).setUint32(48,915000,true)
            reply.set(nameBytes,58)
          } else if (cmd === 4) {
            input.enqueue(new Uint8Array([62,5,0,2,1,0,0,0]))
            const contact = new Uint8Array(151)
            contact.set([62,148,0,3,42])
            contact[36] = 1
            contact.set(new TextEncoder().encode("Oak"),103)
            input.enqueue(contact)
            reply = [4,0,0,0,0]
          } else if (cmd === 2) {
            window.direct = [rest[6],new TextDecoder().decode(frame.slice(16))]
            reply = [6,0,0,0,0,0,0,0,0,0]
          } else if (cmd === 31) {
            if (rest[0] > 1) reply = [1,2]
            else {
              reply = new Uint8Array(50)
              reply.set([18,rest[0],...new TextEncoder().encode(rest[0] ? "#test" : "Public")])
            }
          } else if (cmd === 3) {
            input.enqueue(new Uint8Array([62,33,0,129,...new Uint8Array(32)]))
            window.sent = [rest[1],new TextDecoder().decode(frame.slice(10))]
            reply = [0]
          } else if (cmd === 10) {
            reply = [8,1,255,0,0,0,0,0,...new TextEncoder().encode("Reply received")]
          } else if (cmd === 8) {
            nameBytes = rest
            reply = [0]
          } else throw Error()
          input.enqueue(new Uint8Array([62,reply.length]))
          input.enqueue(new Uint8Array([0,...reply]))
        }})
      }
    }}})
    """)
    page.goto(url)
    serial = page.get_by_text('Connect (Serial)', exact=True)
    serial.click()
    page.evaluate('window.ready=true')
    serial.click()
    page.get_by_text('Connected to RDU', exact=False).wait_for()
    page.wait_for_function("commands.includes(4)")
    assert page.evaluate('commands') == [22, 1, 4]
    assert 'RAK · 1.9' in page.locator('#app').inner_text()
    answers = iter(['/test', '1', 'Hello', 'Durham'])
    page.on('dialog', lambda dialog: dialog.accept(next(answers)))
    page.get_by_text('Send channel message', exact=True).click()
    page.wait_for_function('window.sent !== undefined')
    assert page.evaluate('sent') == [1,'/test']
    page.get_by_text('Get next message', exact=True).click()
    page.get_by_text('Reply received', exact=False).wait_for()
    page.get_by_text('Message', exact=True).click()
    page.get_by_text('You → Oak: Hello').wait_for()
    assert page.evaluate('direct') == [42,'Hello']
    page.locator('button', has_text='Change name').click()
    page.get_by_text('Connected to Durham', exact=False).wait_for()
    page.set_viewport_size(dict(width=375,height=800))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_text('Disconnect', exact=True).click()
    serial.wait_for()
    assert page.evaluate('window.closedPort') and not errors
    print('Upstream USB connect, contacts, send, receive, rename and disconnect passed')
