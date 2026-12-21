"""Synthetic VB-CABLE test. Uses no real microphone, camera or virtual driver."""
import argparse
from http.client import HTTPConnection
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from microphone_check import local_server


# Fake only the input and device catalog. Browser peers, Opus, counters and
# receive-level detection are real. The oscillator never goes to speakers.
SYNTHETIC_MIC = """
(() => {
  const mic = {kind:'audioinput', label:'CABLE Output (VB-Audio Virtual Cable)', deviceId:'lab'};
  const audit = window.audit = {choices: [], scans: 0, calls: [], peers: []};
  const Base = window.RTCPeerConnection;
  window.RTCPeerConnection = class Peer extends Base {
    constructor(config) {super(config); audit.peers.push(this);}
  };
  const SourceContext = window.AudioContext;
  const forbidden = () => { throw new Error('Unexpected recording or playback'); };
  const Decoder = window.AudioDecoder;
  audit.decoders = [];
  window.AudioDecoder = class TracedDecoder extends Decoder {
    constructor(opts) {super(opts); audit.decoders.push(this);}
  };
  for (const key of ['AudioContext','Audio','MediaRecorder']) window[key] = forbidden;
  HTMLMediaElement.prototype.play = forbidden;
  audit.devices = [
    {...mic, label:'Microphone (Realtek)', deviceId:'physical'},
    {...mic, label:'Default - '+mic.label, deviceId:'alias'},
    {...mic, label:'CABLE Input (VB-Audio Virtual Cable)', deviceId:'render'},
    {...mic, label:'CABLE Output', deviceId:'short'},
    {...mic, label:mic.label+' copy', deviceId:'fake'},
    {...mic, label:'EasyLink Microphone Pro', deviceId:'alsoFake'},
    {...mic, deviceId:'default'},
    {...mic, deviceId:'communications'},
    {...mic, label:'', deviceId:''},
    {...mic, kind:'audiooutput', deviceId:'speaker'},
    {...mic, kind:'videoinput', deviceId:'camera'},
    mic
  ];
  navigator.mediaDevices.enumerateDevices = async () => {
    audit.scans++;
    return audit.choices.map(d => ({...d}));
  };
  navigator.mediaDevices.getUserMedia = async constraints => {
    audit.calls.push(constraints);
    if (audit.deny) throw new DOMException('denied','NotAllowedError');
    if (audit.pending) await new Promise(resolve => audit.ready = resolve);
    const ctx = new SourceContext();
    const oscillator = ctx.createOscillator();
    const gain = audit.gain = ctx.createGain();
    gain.gain.value = 0.25;
    const output = ctx.createMediaStreamDestination();
    oscillator.connect(gain).connect(output);
    oscillator.start();
    ctx.resume();
    const track = audit.track = output.stream.getAudioTracks()[0];
    Object.defineProperty(track, 'label', {value:audit.badName ? 'Physical' : mic.label});
    const settings = track.getSettings.bind(track);
    track.getSettings = () => ({...settings(),deviceId:audit.wrong ? 'physical' : mic.deviceId});
    const stop = track.stop.bind(track);
    track.stop = () => {oscillator.stop(); stop(); ctx.close();};
    return output.stream;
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
    expect(page.locator("#level")).to_have_text("—")
    expect(page.locator("#signal")).to_have_text("已停止")
    assert page.evaluate("""() => !document.querySelector('audio, video') &&
        audit.track?.readyState === 'ended' &&
        audit.decoders.every(c => c.state === 'closed') &&
        audit.peers.every(p => p.connectionState === 'closed')""")


def test_page(page, expect_no_ice):
    assert page.evaluate("audit.scans === 0 && !audit.calls.length")
    for catalog in ["[{kind:'audioinput', label:'', deviceId:''}]", "audit.devices.slice(0,-1)",
                    "[...audit.devices, {...audit.devices.at(-1),deviceId:'duplicate'}]",
                    "[...audit.devices, {...audit.devices.at(-1),label:'Lookalike'}]"]:
        page.evaluate("audit.choices = " + catalog)
        page.locator("#scan").click()
        expect(page.locator("#device")).to_be_disabled()
        expect(page.locator("#start")).to_be_disabled()
        assert page.evaluate("!audit.calls.length")
    page.evaluate("""audit.choices = [...audit.devices,
        {kind:'audioinput', label:'EasyLink Microphone',deviceId:'native'}]""")
    page.locator("#scan").click()
    expect(page.locator("#device option")).to_have_count(3)
    page.locator("#device").select_option("2")
    page.evaluate("audit.choices = audit.devices")
    page.locator("#start").click()
    expect(page.locator("#message")).to_contain_text("设备列表已变化")
    assert page.evaluate("!audit.calls.length")

    controls(page)
    if expect_no_ice:
        expect(page.locator("#message")).to_contain_text("没有提供本机 WebRTC 地址", timeout=10000)
        released(page)
        print("PASS: missing ICE stopped and released. No audio was measured.")
    else:
        check_audio(page)
    page.evaluate("audit.deny = true")
    controls(page)
    expect(page.locator("#message")).to_contain_text("未获得")
    assert len(page.evaluate("audit.calls")) == 2
    page.evaluate("audit.deny = false")
    for flag in ["wrong", "badName"]:
        page.evaluate(f"audit.{flag} = true")
        controls(page)
        expect(page.locator("#message")).to_contain_text("与选择不符")
        released(page)
        page.evaluate(f"audit.{flag} = false")
    page.evaluate("audit.pending = true")
    controls(page)
    page.wait_for_function("() => !!audit.ready")
    page.locator("#stop").click()
    page.evaluate("audit.track = null; audit.ready()")
    page.wait_for_function("() => audit.track?.readyState === 'ended'")
    released(page)
    if not expect_no_ice:
        check_disconnect(page)
    calls = page.evaluate("audit.calls")
    assert len(calls) == (5 if expect_no_ice else 7)
    for call in calls:
        assert call["audio"]["deviceId"] == {"exact": "lab"} and call["video"] is False
    print("PASS: no default, alias, camera or playback. Duplicate, denied, mismatched and late grants")


def check_audio(page):
    try:
        expect(page.locator("#signal")).to_have_text("检测到声音", timeout=16000)
    except AssertionError:
        print(page.locator("main").inner_text())
        raise
    first = int(page.locator("#packets").inner_text())
    assert first > 0
    assert page.evaluate("""audit.peers.length === 2 &&
        audit.peers.every(p => !p.getConfiguration().iceServers.length) &&
        audit.peers.every(p => p.getTransceivers().every(t => t.receiver.track.kind === 'audio'))""")
    page.wait_for_function("""() => parseFloat(document.getElementById('level').textContent) > -50 &&
        document.getElementById('elapsed').textContent !== '00:00'""")
    expect(page.locator("#codec")).to_have_text("OPUS")
    page.evaluate("audit.gain.gain.value = 0")
    expect(page.locator("#signal")).to_have_text("静音或声音很小")
    page.evaluate("audit.gain.gain.value = 0.15")
    expect(page.locator("#signal")).to_have_text("检测到声音")
    assert int(page.locator("#packets").inner_text()) > first
    page.locator("#stop").click()
    released(page)
    print("PASS: two real WebRTC peers, synthetic audio, Opus, levels, silence, resume, stop")


def check_disconnect(page):
    page.evaluate("audit.pending = false")
    controls(page)
    expect(page.locator("#receive")).to_have_text("正在接收", timeout=15000)
    page.evaluate("audit.choices = []; navigator.mediaDevices.dispatchEvent(new Event('devicechange'))")
    expect(page.locator("#message")).to_contain_text("已断开")
    released(page)

    page.evaluate("audit.choices = audit.devices")
    controls(page)
    expect(page.locator("#receive")).to_have_text("正在接收", timeout=15000)
    page.evaluate("window.dispatchEvent(new Event('pagehide'))")
    released(page)
    print("PASS: disconnect and page hide release both peers")


def check_download(context):
    # The normal user opens the downloaded HTML directly, without Python.
    # Load a fresh document with no HTTP access, even to the test server.
    url = Path(__file__).resolve().with_name("microphone-check.html").as_uri()
    page = context.new_page()
    errors, external = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda request: external.append(request.url) if request.url != url else None)
    page.route("**/*", lambda r: r.continue_() if r.request.url == url else r.abort())
    page.goto(url)
    assert page.evaluate("isSecureContext && !audit.scans && !audit.calls.length")
    page.evaluate("audit.choices = audit.devices")
    controls(page)
    check_audio(page)
    assert not external, external
    assert not errors, errors
    page.close()
    print("PASS: standalone file URL with synthetic microphone and no local server requests")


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
            for path, headers in [("/microphone_check.py", {}), ("/", {"Host": "other.invalid"})]:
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
                context.add_init_script(SYNTHETIC_MIC)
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
                if not args.expect_no_ice:
                    check_download(context)
                browser.close()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
