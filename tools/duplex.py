"""Test two independent local EasyLink-Core libraries on a trusted LAN.

Both peers use the production C ABI, HTTPS and temporary test directories.
By default, require multicast discovery. Exit 77 means both scans finished
without finding their counterpart. --loopback tests the receiver's
127.0.0.1 address directly instead; native listeners may still announce.
Accept only the expected one-file challenge. No user files.
"""
import argparse
import ctypes as c
import hashlib
import json
import multiprocessing as mp
import secrets
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

NO_DISCOVERY = 77


class Job:
    def __init__(self, stack, lib, **request):
        self.lib = lib
        self.handle = lib.el_start_v1(json.dumps(request).encode())
        if not self.handle:
            raise RuntimeError("Cannot start native job")
        stack.callback(lib.el_close, self.handle)

    def event(self):
        raw = self.lib.el_poll(self.handle)
        if raw is None:
            return {}
        try:
            event = json.loads(c.string_at(raw))
        finally:
            self.lib.el_free(raw)
        if event['type'] in ('failed', 'error'):
            raise RuntimeError(event['message'])
        return event

    def decide(self, **message):
        if not self.lib.el_command(self.handle, json.dumps(message).encode()):
            raise RuntimeError("Could not respond to a file request")


def peer(library, pipe, amount, loopback, stable):
    lib = c.CDLL(library)
    for name, args, result in [
        ('el_start_v1', [c.c_char_p], c.c_void_p),
        ('el_poll', [c.c_void_p], c.c_void_p),
        ('el_free', [c.c_void_p], None),
        ('el_close', [c.c_void_p], None),
        ('el_command', [c.c_void_p, c.c_char_p], c.c_bool),
    ]:
        getattr(lib, name).argtypes = args
        getattr(lib, name).restype = result

    with tempfile.TemporaryDirectory() as scratch, ExitStack() as stack:
        file = Path(scratch) / ('合成📷-' + secrets.token_hex(16) + '.dat')
        digest = hashlib.sha256()
        chunk = secrets.token_bytes(1024 * 1024)
        with file.open('wb') as output:
            for _ in range(amount):
                output.write(chunk)
                digest.update(chunk)
        alias = 'test-' + secrets.token_hex(8)
        deadline = time.monotonic() + 300

        def pause():
            if time.monotonic() > deadline:
                raise TimeoutError("No progress")
            time.sleep(.01)

        # Exercise the same file credential on overlapping send/listen jobs.
        # The credential is local to this child, never logged or sent via Pipe.
        options = {}
        if stable:
            issuer = Job(stack, lib, action='fileIdentity')
            while not (credential := issuer.event()):
                pause()
            assert credential['type'] == 'fileIdentity'
            options = dict(identity=credential, icon='tablet')
        rx = Job(stack, lib, action='listen', alias=alias, **options)
        while not (identity := rx.event()):
            pause()
        assert identity['type'] == 'listening'
        if stable:
            assert identity['fingerprint'] == credential['fingerprint']
            assert identity['icon'] == 'tablet'
        pipe.send((identity['fingerprint'], file.name, file.stat().st_size, digest.digest(), alias,
                   identity['port']))
        if not pipe.poll(60):
            raise TimeoutError("Other process not ready")
        pin, name, size, expected, other, port = pipe.recv()
        if loopback:
            match = f'127.0.0.1:{port}'
            print('Direct HTTPS loopback. Discovery not tested in this run.', flush=True)
        else:
            scan = Job(stack, lib, action='scan')
            match = None
            while True:
                msg = scan.event()
                if msg.get('type') == 'finished':
                    break
                if msg.get('type') == 'peer':
                    assert msg['fingerprint'] != identity['fingerprint']
                    if msg['fingerprint'] == pin and msg['alias'] == other:
                        match = msg['endpoint']
                pause()
            # Only classify a clean, symmetric absence of discovery separately.
            # A peer crash, native error or one-way discovery must still fail.
            pipe.send(bool(match))
            if not pipe.poll(30):
                raise TimeoutError("Other scan did not complete")
            other_found = pipe.recv()
            if not match and not other_found:
                raise SystemExit(NO_DISCOVERY)
            if not match or not other_found:
                raise RuntimeError("Only one peer discovered the other")
            print(f'{amount} MiB: discovered peer, no self entry', flush=True)
        tx = Job(stack, lib, action='send', alias=alias, endpoint=match,
                 fingerprint=pin, files=[str(file)], **options)
        states = {}
        done = sent = False
        saved = Path(scratch) / name
        while not (done and sent):
            for job in (rx, tx):
                if job is tx and sent:
                    continue
                msg = job.event()
                kind = msg.get('type')
                if kind == 'offer':
                    allowed = (msg['alias'] == other and len(msg['files']) == 1 and
                               msg['files'][0]['name'] == name and msg['files'][0]['size'] == size)
                    if stable:
                        allowed = allowed and msg.get('fingerprint') == pin and msg.get('icon') == 'tablet'
                    rx.decide(action='accept' if allowed else 'reject', id=msg['id'], directory=scratch)
                elif kind == 'progress':
                    phase = msg['phase']
                    assert states.get(phase, 0) <= msg['bytes'] <= msg['total']
                    states[phase] = msg['bytes']
                elif kind == 'done':
                    done = True
                elif kind == 'finished' and job is tx:
                    sent = True
            pause()
        assert states == {'hash': file.stat().st_size, 'send': file.stat().st_size, 'receive': size}
        with saved.open('rb') as f:
            assert hashlib.file_digest(f, 'sha256').digest() == expected
        assert len(list(Path(scratch).iterdir())) == 2
        print(f'Passed: sent {amount} MiB, received {size//(1024*1024)} MiB, SHA-256 and progress OK', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('library', type=Path)
    parser.add_argument('--mib', type=int, default=16)
    parser.add_argument('--reverse-mib', type=int, default=4)
    parser.add_argument('--loopback', action='store_true',
                        help='test pinned HTTPS via 127.0.0.1 without requiring multicast')
    parser.add_argument('--stable', action='store_true',
                        help='reuse the same test identity for sending and receiving on each side')
    args = parser.parse_args()
    if not (1 <= args.mib <= 1024 and 1 <= args.reverse_mib <= 1024 and __debug__):
        parser.error("Use 1–1024 MiB and enable Python assertions")
    ctx = mp.get_context('spawn')
    children = [ctx.Process(target=peer, args=(str(args.library.resolve()), pipe, size, args.loopback, args.stable))
                for pipe, size in zip(ctx.Pipe(), (args.mib, args.reverse_mib))]
    for child in children:
        child.start()
    try:
        while any(p.is_alive() for p in children):
            if any(p.exitcode not in (None, 0, NO_DISCOVERY) for p in children):
                raise SystemExit('Peer failed')
            time.sleep(.25)
        if not args.loopback and all(p.exitcode == NO_DISCOVERY for p in children):
            print('Both multicast scans finished without discovering the other peer.')
            raise SystemExit(NO_DISCOVERY)
        if any(p.exitcode for p in children):
            raise SystemExit('Peer failed')
    finally:
        for child in children:
            if child.is_alive():
                child.terminate()
            child.join()
