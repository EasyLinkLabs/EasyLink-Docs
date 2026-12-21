"""Run through run.sh only, with isolated CLI settings and no LAN access."""
import ctypes as c
import hashlib
import os
import pty
import re
import select
import signal
import socket
import ssl
import subprocess
import sys
import termios
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from duplex import Job

OFFICIAL = 'LocalSend-Lab'
EASY = 'EasyLink-Lab'
CLI = str(Path('../localsend-cli').resolve())
DOWNLOADS = Path('downloads').resolve()
INBOX = Path('inbox').resolve()
ENDPOINT = '10.67.1.1:53317'
ANSI = re.compile(rb'\x1b\[[0-9;?]*[a-zA-Z]')


def load(path):
    lib = c.CDLL(path)
    for name, args, result in [
        ('el_start_v1', [c.c_char_p], c.c_void_p),
        ('el_poll', [c.c_void_p], c.c_void_p),
        ('el_free', [c.c_void_p], None),
        ('el_close', [c.c_void_p], None),
        ('el_command', [c.c_void_p, c.c_char_p], c.c_bool),
    ]:
        func = getattr(lib, name)
        func.argtypes, func.restype = args, result
    return lib


def cli_pin():
    # Independently pin the certificate in the test CLI's fresh profile.
    with Path('config/localsend-cli/identity.pem').open() as stream:
        text = ''
        for line in stream:
            text += line
            if 'END CERTIFICATE' in line:
                break
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(text)).hexdigest().upper()


def poll(timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        yield
        time.sleep(.01)
    raise TimeoutError('No progress within the test deadline')


@contextmanager
def interactive():
    # The official CLI's receive mode needs a controlling terminal.
    pid, fd = pty.fork()
    if not pid:
        termios.tcsetwinsize(0, (50, 160))
        time.sleep(.35)  # Let EasyLink subscribe before the CLI announces itself.
        os.execv(CLI, [CLI, '--alias', OFFICIAL, '--destination', str(DOWNLOADS)])
    try:
        yield fd
    finally:
        os.kill(pid, signal.SIGTERM)
        os.close(fd)
        os.waitpid(pid, 0)


def check_saved(files, directory):
    assert sorted(p.name for p in directory.iterdir()) == sorted(p.name for p in files)
    for path in files:
        dest = directory / path.name
        assert dest.is_file() and not dest.is_symlink()
        assert dest.stat().st_size == path.stat().st_size
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert hashlib.sha256(dest.read_bytes()).hexdigest() == digest
        print(path.name, path.stat().st_size, digest, flush=True)


def to_official(lib, files, options):
    with interactive() as terminal, ExitStack() as stack:
        scan = Job(stack, lib, action='scan')
        log = bytearray()

        def drain():
            while select.select([terminal], [], [], 0)[0]:
                log.extend(os.read(terminal, 65536))
            return ANSI.sub(b'', log).decode(errors='replace')

        for _ in poll():
            if 'Ready to accept requests' in drain():
                break
        os.write(terminal, b'\x1b')  # Close the devices overlay.
        pin = cli_pin()
        for _ in poll():
            msg = scan.event()
            if msg.get('type') == 'finished':
                raise RuntimeError('Official CLI was not discovered')
            if msg.get('type') == 'peer' and msg['alias'] == OFFICIAL:
                assert msg['fingerprint'].upper() == pin and msg['endpoint'] == ENDPOINT
                endpoint = msg['endpoint']
                break

        info = Job(stack, lib, action='verify', endpoint=endpoint, fingerprint=pin)
        for _ in poll():
            msg = info.event()
            if msg:
                assert msg['type'] == 'peer' and msg['alias'] == OFFICIAL
                assert msg['fingerprint'].upper() == pin and msg['endpoint'] == endpoint
                print('Discovered CLI and verified its certificate over HTTPS', flush=True)
                break
        tx = Job(stack, lib, action='send', alias=EASY, endpoint=endpoint,
                 fingerprint=pin, files=[str(f) for f in files], **options)
        accepted = False
        sent = []
        progress = {}
        for _ in poll():
            msg = tx.event()
            text = drain()
            if not accepted and 'Accept? Y/N/P' in text:
                assert EASY in text and f'Files ({len(files)},' in text
                assert all(f.name in text for f in files)
                os.write(terminal, b'y')  # Accept this request without pairing.
                accepted = True
            if msg.get('type') == 'progress':
                progress[msg['phase']] = msg['bytes']
            elif msg.get('type') == 'sent':
                sent.append(msg['index'])
            elif msg.get('type') == 'finished':
                break
        total = sum(f.stat().st_size for f in files)
        assert progress == {'hash': total, 'send': total}
        assert accepted and sorted(sent) == list(range(len(files)))
        for _ in poll():
            if f'Received {len(files)} file' in drain():
                break
        check_saved(files, DOWNLOADS)
        print('PASS EasyLink -> official CLI', flush=True)


def from_official(lib, files, options):
    with ExitStack() as stack:
        rx = Job(stack, lib, action='listen', alias=EASY, **options)
        for _ in poll():
            ready = rx.event()
            if ready:
                assert ready['type'] == 'listening'
                if options:
                    assert ready['fingerprint'] == options['identity']['fingerprint']
                break
        args = [CLI, '--alias', OFFICIAL, 'send', '--to', EASY, *map(str, files)]
        with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT) as proc:
            expected = sorted((f.name, f.stat().st_size) for f in files)
            received = []
            received_bytes = 0
            approved = False
            try:
                for _ in poll():
                    msg = rx.event()
                    kind = msg.get('type')
                    if kind == 'offer':
                        items = sorted((f['name'], f['size']) for f in msg['files'])
                        approved = (msg['alias'] == OFFICIAL and items == expected and
                                    msg['fingerprint'].upper() == cli_pin())
                        rx.decide(action='accept' if approved else 'reject',
                                  id=msg['id'], directory=str(INBOX))
                        assert approved
                    elif kind == 'progress' and msg['phase'] == 'receive':
                        received_bytes = msg['bytes']
                    elif kind == 'received':
                        received.append(msg['index'])
                    elif kind == 'done':
                        break
                    if proc.poll() not in (None, 0):
                        raise RuntimeError('Official CLI send failed')
                output, _ = proc.communicate(timeout=5)
                assert proc.returncode == 0
                assert f'Sent {len(files)} file'.encode() in ANSI.sub(b'', output)
            finally:
                if proc.poll() is None:
                    proc.kill()
            assert approved and sorted(received) == list(range(len(files)))
            assert received_bytes == sum(f.stat().st_size for f in files)
        check_saved(files, INBOX)
        print('PASS official CLI -> EasyLink', flush=True)


def main():
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo', 'lab0', 'lab1'}:
        raise SystemExit('Run with run.sh inside a private network namespace.')
    lib = load(sys.argv[1])
    options = {}
    if sys.argv[3:] == ['--stable']:
        with ExitStack() as stack:
            issuer = Job(stack, lib, action='fileIdentity')
            for _ in poll():
                identity = issuer.event()
                if identity:
                    assert identity['type'] == 'fileIdentity'
                    # Only the in-memory test child handles this credential.
                    options = dict(identity=identity, icon='laptop')
                    break
        print('Using one local file identity for both directions', flush=True)

    for direction, transfer in [('out', to_official), ('in', from_official)]:
        test = Path(f'{direction}-合成📷.bin').resolve()
        test.write_bytes(hashlib.shake_256(direction.encode()).digest(1024 * 1024))
        files = [test]
        if sys.argv[2] == 'batch':
            edge = Path(f'{direction}-额外 文档.dat').resolve()
            edge.write_bytes(hashlib.shake_256(edge.name.encode()).digest(262145))
            empty = Path(f'{direction}-empty.dat').resolve()
            empty.touch()
            files.extend([edge, empty])
        transfer(lib, files, options)


if __name__ == '__main__':
    main()
