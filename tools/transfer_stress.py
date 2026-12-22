"""Opt-in HTTPS tests. Only accept the generated identity and exact manifest."""
import argparse
import ctypes as c
from contextlib import ExitStack
import hashlib
from pathlib import Path
import shutil
import tempfile
import time

from duplex import Job


def transfer(lib, root, paths):
    with ExitStack() as stack:
        def event(job):
            deadline = time.monotonic() + 30
            while not (e := job.event()):
                if time.monotonic() > deadline:
                    raise TimeoutError('Identity setup timed out')
                time.sleep(.02)
            return e
        identity = event(Job(stack, lib, action='fileIdentity'))
        receiver = Job(stack, lib, action='listen', alias='EL-receiver')
        peer = event(receiver)
        manifest = {p.name: p.stat().st_size for p in paths}
        sender = Job(stack, lib, action='send', alias='EL-test', identity=identity,
                     endpoint=f"127.0.0.1:{peer['port']}", fingerprint=peer['fingerprint'],
                     files=list(map(str, paths)))
        pending = {receiver, sender}
        deadline = time.monotonic() + 900
        approved = False
        while pending:
            if time.monotonic() > deadline:
                raise TimeoutError('Transfer timeout')
            for job in list(pending):
                msg = job.event()
                kind = msg.get('type')
                if kind == 'offer':
                    if (approved or msg['fingerprint'] != identity['fingerprint']
                            or len(msg['files']) != len(paths)
                            or {f['name']: f['size'] for f in msg['files']} != manifest):
                        raise RuntimeError('Unexpected offer')
                    approved = True
                    receiver.decide(action='accept', id=msg['id'], directory=str(root/'out'),
                                    resumeRoot=str(root/'parts'), receiverPin=peer['fingerprint'])
                elif kind == ('done' if job is receiver else 'finished'):
                    pending.remove(job)
            time.sleep(.001)
    for path in paths:
        with path.open('rb') as a, (root/'out'/path.name).open('rb') as b:
            if hashlib.file_digest(a, 'sha256').digest() != hashlib.file_digest(b, 'sha256').digest():
                raise RuntimeError('Content mismatch')
    print('PASS', len(paths), 'files,', sum(manifest.values()), 'bytes, verified SHA-256', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('library', type=Path)
    parser.add_argument('--large', action='store_true')
    args = parser.parse_args()
    lib = c.CDLL(str(args.library.resolve()))
    for name, signature, result in [
        ('el_start_v1', [c.c_char_p], c.c_void_p),
        ('el_poll', [c.c_void_p], c.c_void_p),
        ('el_free', [c.c_void_p], None),
        ('el_close', [c.c_void_p], None),
        ('el_command', [c.c_void_p, c.c_char_p], c.c_bool),
    ]:
        getattr(lib, name).argtypes = signature
        getattr(lib, name).restype = result
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        (root/'out').mkdir()
        for batch in range(2):
            items = []
            for index in range(500):
                file = root/f'文件-{batch}-{index}.txt'
                file.write_bytes(file.name.encode()*32)
                items.append(file)
            transfer(lib, root, items)
        if args.large:
            size = 10_000_000_000
            if shutil.disk_usage(root).free < size + (1 << 30):
                raise OSError('Need 10 GB plus 1 GiB free on a sparse filesystem')
            file = root/'large.bin'
            with file.open('wb') as stream:
                stream.seek(size - 1)
                stream.write(b'!')
            transfer(lib, root, [file])
