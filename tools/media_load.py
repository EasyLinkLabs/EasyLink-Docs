"""Run synthetic LAN WebRTC peers while two real file cores exchange test data.

Use only with the trusted EasyLink sources listed in preview-02.md. Never
opens a camera or microphone. No STUN/TURN, no uploaded files or reports.
"""
import argparse
import asyncio
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

import aiortc
import av


def filter_source(root):
    """Use the actual pure Dart routing code from the checked-out client."""
    pair = (root / 'pairing_code.dart').read_text(encoding='utf-8')
    rtc = (root / 'media_rtc.dart').read_text(encoding='utf-8')
    return ("import 'dart:io';\nimport 'dart:convert';\n"
            + pair[pair.index('bool isLanAddress('):pair.index('typedef VerifiedReceiver')]
            + rtc[rtc.index('typedef MediaChoice'):rtc.index('class PreviewStats')]
            + """
void main(List<String> args) {
  final input = jsonDecode(stdin.readLineSync()!);
  final filtered = previewSdp(input, (camera: true, microphone: true),
      offer: args.single == 'offer');
  print(jsonEncode(filtered));
}
""")


def filtered(description, script):
    result = subprocess.run(['dart', str(script), description.type],
                            input=json.dumps(description.sdp) + '\n', text=True,
                            stdout=subprocess.PIPE, timeout=15, check=True)
    sdp = json.loads(result.stdout)
    assert ' typ host' in sdp
    return aiortc.RTCSessionDescription(sdp, description.type)


class Camera(aiortc.VideoStreamTrack):
    async def recv(self):
        pts, tb = await self.next_timestamp()
        frame = av.VideoFrame(width=1280, height=720, format='yuv420p')
        for i, plane in enumerate(frame.planes):
            y = 50 if i == 0 and (pts // 3000) % 10 < 5 else 128
            plane.update(bytes([y]) * plane.buffer_size)
        frame.pts, frame.time_base = pts, tb
        return frame


class Tone(aiortc.AudioStreamTrack):
    async def recv(self):
        frame = await super().recv()
        for plane in frame.planes:
            samples = (int(2500 * math.sin(2 * math.pi * 440 * (frame.pts + i) / frame.sample_rate))
                       for i in range(plane.buffer_size // 2))
            plane.update(b''.join(struct.pack('<h', value) for value in samples))
        return frame


async def measure(track, stop):
    start = previous = time.monotonic()
    frames = samples = peak = 0
    max_gap = 0
    colors = set()
    while not stop.is_set():
        frame = await asyncio.wait_for(track.recv(), timeout=5)
        now = time.monotonic()
        max_gap = max(max_gap, now - previous)
        previous = now
        frames += 1
        if track.kind == 'video':
            assert (frame.width, frame.height) == (1280, 720)
            colors.add(memoryview(frame.planes[0])[0])
        else:
            assert frame.sample_rate == 48000
            samples += frame.samples
            pcm = memoryview(frame.planes[0]).cast('h')
            peak = max(peak, max(map(abs, pcm[:frame.samples])))
    seconds = previous - start
    rate = frames / seconds
    print(f'{track.kind} {seconds:.2f}s frames={frames} fps={rate:.2f} '
          f'largest receive interval={max_gap * 1000:.1f}ms', flush=True)
    if track.kind == 'video':
        assert max(colors) - min(colors) > 45 and rate >= 24
    else:
        print(f'Decoded 48 kHz samples per channel={samples}, peak={peak}')
        assert peak > 1000 and samples / seconds >= 43200
    assert max_gap < 2


async def load_test(args, script):
    tx = aiortc.RTCPeerConnection(aiortc.RTCConfiguration(iceServers=[]))
    rx = aiortc.RTCPeerConnection(aiortc.RTCConfiguration(iceServers=[]))
    received = {}
    stop = asyncio.Event()
    tasks = []
    process = None

    @rx.on('track')
    def observed(track):
        received[track.kind] = track

    try:
        for track in (Tone(), Camera()):
            tx.addTransceiver(track, direction='sendonly')
        await tx.setLocalDescription(await tx.createOffer())
        await rx.setRemoteDescription(filtered(tx.localDescription, script))
        await rx.setLocalDescription(await rx.createAnswer())
        await tx.setRemoteDescription(filtered(rx.localDescription, script))
        assert set(received) == {'audio', 'video'}
        for track in received.values():
            await asyncio.wait_for(track.recv(), timeout=10)
        tasks = [asyncio.create_task(measure(track, stop)) for track in received.values()]
        process = await asyncio.create_subprocess_exec(
            sys.executable, str(Path(__file__).with_name('duplex.py')), str(args.library),
            '--mib', '1024', '--reverse-mib', '1024')
        started = time.monotonic()
        assert await asyncio.wait_for(process.wait(), timeout=330) == 0
        duration = time.monotonic() - started
        print(f'File test including setup, multicast scan and verification {duration:.2f}s', flush=True)
        await asyncio.sleep(max(2, args.seconds - duration))
        assert tx.connectionState == rx.connectionState == 'connected'
        stop.set()
        await asyncio.gather(*tasks)
    finally:
        stop.set()
        if process is not None and process.returncode is None:
            process.terminate()
            await process.wait()
        await tx.close()
        await rx.close()
        await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('dart_sources', type=Path)
    parser.add_argument('--seconds', type=int, default=90)
    args = parser.parse_args()
    if not __debug__ or args.seconds < 10:
        parser.error('Enable assertions and request at least 10 seconds')
    with tempfile.TemporaryDirectory() as folder:
        script = Path(folder) / 'filter.dart'
        script.write_text(filter_source(args.dart_sources), encoding='utf-8')
        print('aiortc', aiortc.__version__, 'av', av.__version__, flush=True)
        asyncio.run(load_test(args, script))
