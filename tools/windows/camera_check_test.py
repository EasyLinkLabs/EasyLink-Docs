"""Chromium synthetic camera test. No physical camera, microphone or installed driver."""
from http.client import HTTPConnection
import os
import argparse
from threading import Thread

from playwright.sync_api import sync_playwright, expect

from camera_check import local_server


# Only the source video and device catalog are synthetic. The page runs real
# RTCPeerConnection, video codecs, stats, display, and its own image analysis.
SYNTHETIC_CAMERA = """
(() => {
  const cam = {kind:'videoinput', label:'EasyLink Camera (Windows Virtual Camera)', deviceId:'lab'};
  const audit = window.audit = {choices: [], scans: 0, calls: [], peers: [], mode: 'move'};
  const Base = window.RTCPeerConnection;
  window.RTCPeerConnection = class Peer extends Base {
    constructor(config) {super(config); audit.peers.push(this);}
  };
  audit.devices = [
    {kind:'videoinput', label:'Integrated camera', deviceId:'physical'},
    {kind:'videoinput', label:'EasyLink Camera Pro', deviceId:'lookalike'},
    {kind:'videoinput', label:'EasyLink Camera', deviceId:'default'},
    {kind:'audioinput', label:'EasyLink Camera', deviceId:'audio'},
    cam
  ];
  navigator.mediaDevices.enumerateDevices = async () => {
    audit.scans++;
    return audit.choices.map(d => ({...d}));
  };
  navigator.mediaDevices.getUserMedia = async constraints => {
    audit.calls.push(constraints);
    if (audit.deny) throw new DOMException('denied','NotAllowedError');
    if (audit.pending) await new Promise(resolve => audit.ready = resolve);
    const source = document.createElement('canvas');
    source.width = 640;
    source.height = 360;
    const ctx = source.getContext('2d');
    let tick = 0;
    const draw = () => {
      const move = audit.mode === 'move' && (Math.floor(tick++/6) % 2);
      ctx.fillStyle = audit.mode === 'black' ? 'black' : move ? '#21835c' : '#ffdc52';
      ctx.fillRect(0,0,640,360);
    };
    draw();
    const timer = setInterval(draw,40);
    const stream = source.captureStream(25);
    const track = audit.track = stream.getVideoTracks()[0];
    Object.defineProperty(track, 'label', {value:cam.label});
    const settings = track.getSettings.bind(track);
    track.getSettings = () => ({...settings(),deviceId:audit.wrong ? 'physical' : cam.deviceId});
    const stop = track.stop.bind(track);
    track.stop = () => {clearInterval(timer); stop();};
    return stream;
  };
})();
"""


def controls(page):
    page.locator("#scan").click()
    expect(page.locator("#device")).to_be_enabled()
    expect(page.locator("#device option")).to_have_count(2)
    expect(page.locator("#start")).to_be_disabled()
    page.locator("#device").select_option("1")
    page.locator("#start").click()


def released(page):
    expect(page.locator("#stop")).to_be_disabled()
    expect(page.locator("#scan")).to_be_enabled()
    assert page.evaluate("""() => !document.querySelector('video').srcObject &&
        audit.track?.readyState === 'ended' &&
        audit.peers.every(p => p.connectionState === 'closed')""")


def test_page(page, expect_no_ice):
    assert page.evaluate("audit.scans === 0 && !audit.calls.length")
    for catalog in ["[{kind:'videoinput', label:'', deviceId:''}]", "audit.devices.slice(0,-1)"]:
        page.evaluate("audit.choices = " + catalog)
        page.locator("#scan").click()
        expect(page.locator("#device")).to_be_disabled()
        expect(page.locator("#start")).to_be_disabled()
        assert page.evaluate("!audit.calls.length")

    page.evaluate("audit.choices = [...audit.devices, {...audit.devices.at(-1),deviceId:'duplicate'}]")
    page.locator("#scan").click()
    expect(page.locator("#device")).to_be_disabled()
    assert page.evaluate("!audit.calls.length")
    page.evaluate("audit.choices = audit.devices")
    controls(page)
    if expect_no_ice:
        expect(page.locator("#message")).to_contain_text("没有提供本机 WebRTC 地址", timeout=10000)
        released(page)
        print("PASS: explicitly restricted environment stopped on missing ICE. No video was decoded.")
    else:
        check_decode(page)
    page.evaluate("audit.deny = true")
    controls(page)
    expect(page.locator("#message")).to_contain_text("未获得")
    assert len(page.evaluate("audit.calls")) == 2  # One attempt per gesture.
    page.evaluate("audit.deny = false; audit.wrong = true")
    controls(page)
    expect(page.locator("#message")).to_contain_text("与选择不符")
    released(page)
    page.evaluate("audit.wrong = false; audit.pending = true")
    controls(page)
    page.wait_for_function("() => !!audit.ready")
    page.locator("#stop").click()
    page.evaluate("audit.track = null; audit.ready()")
    page.wait_for_function("() => audit.track?.readyState === 'ended'")
    released(page)

    if not expect_no_ice:
        check_disconnect(page)
    calls = page.evaluate("audit.calls")
    assert len(calls) == (4 if expect_no_ice else 6)
    for call in calls:
        assert call["video"]["deviceId"] == {"exact": "lab"} and call["audio"] is False
    print("PASS: no default or audio, duplicates, denied permission, wrong device and late grant")


def check_decode(page):
    expect(page.locator("#decode")).to_have_text("正在解码", timeout=15000)
    expect(page.locator("#motion")).to_have_text("检测到变化")
    page.wait_for_function("""() => parseFloat(document.getElementById('fps').textContent) > 0 &&
        document.getElementById('elapsed').textContent !== '00:00'""")
    expect(page.locator("#resolution")).to_have_text("640 × 360")
    first = int(page.locator("#frames").inner_text())
    assert first > 0
    assert page.evaluate("""audit.peers.length === 2 &&
        audit.peers.every(p => !p.getConfiguration().iceServers.length) &&
        audit.peers.every(p => p.getTransceivers().every(t => t.receiver.track.kind === 'video'))""")
    page.evaluate("audit.mode = 'still'")
    expect(page.locator("#motion")).to_have_text("变化很少")
    page.evaluate("audit.mode = 'black'")
    expect(page.locator("#motion")).to_have_text("接近全黑")
    assert int(page.locator("#frames").inner_text()) > first
    page.locator("#stop").click()
    released(page)
    print("PASS: real in-page WebRTC from synthetic video, decode, motion, static, black and stop")


def check_disconnect(page):
    page.evaluate("audit.pending = false; audit.mode = 'move'")
    controls(page)
    expect(page.locator("#decode")).to_have_text("正在解码", timeout=15000)
    page.evaluate("audit.choices = []; navigator.mediaDevices.dispatchEvent(new Event('devicechange'))")
    expect(page.locator("#message")).to_contain_text("已断开")
    released(page)

    page.evaluate("audit.choices = audit.devices")
    controls(page)
    expect(page.locator("#input")).to_have_text("已打开")
    page.evaluate("window.dispatchEvent(new Event('pagehide'))")
    released(page)
    print("PASS: disconnect and page hide release both peers")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expect-no-ice", action="store_true",
                        help="Verify the fail-closed path only on a host that disallows ICE")
    args = parser.parse_args()
    with local_server() as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            for path, headers in [("/camera_check.py", {}), ("/", {"Host": "other.invalid"})]:
                client = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                client.request("GET", path, headers=headers)
                assert client.getresponse().status == 404
                client.close()
            with sync_playwright() as p:
                executable = os.getenv("CHROMIUM")
                browser = p.chromium.launch(
                    executable_path=executable,
                    args=["--use-fake-device-for-media-stream", "--disable-background-networking"],
                )
                context = browser.new_context(service_workers="block", viewport={"width": 1270, "height": 840})
                context.add_init_script(SYNTHETIC_CAMERA)
                page = context.new_page()
                errors, requests = [], []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("request", lambda request: requests.append(request.url))
                page.route("**/*", lambda r: r.continue_() if r.request.url == url else r.abort())
                page.goto(url)
                test_page(page, args.expect_no_ice)
                for width in [1280, 768, 390, 320]:
                    page.set_viewport_size({"width": width, "height": 820})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                assert requests == [url], requests
                assert not errors, errors
                print("PASS: loopback-only server, no other requests, responsive at 320 to 1280 px")
                browser.close()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
