"""macOS control probe for same-host IPv4 multicast. No EasyLink code or files.

Only random tokens on an ephemeral port, TTL 0. Never print system identifiers.
Exit 77 means the control could not confirm delivery to both local sockets.
"""
from contextlib import ExitStack
from ipaddress import IPv4Address, IPv4Network
import errno
import re
import secrets
import select
import socket
import subprocess
import time

GROUP = '224.0.0.167'
DISCOVERY_PORT = 53317


def default_interface():
    # Query the local routing table only. Capture and discard system details.
    def query(*args):
        return subprocess.run(args, check=True, capture_output=True, timeout=5).stdout

    route = query('/sbin/route', '-n', 'get', 'default')
    device = re.search(rb'^\s*interface:\s*([a-zA-Z0-9.]+)\s*$', route, re.M)
    if device:
        ip = IPv4Address(query('/usr/sbin/ipconfig', 'getifaddr', device[1]).strip().decode())
        if any(ip in IPv4Network(net) for net in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')):
            return ip.packed
    return None


def probe(interface):
    with ExitStack() as stack:
        sockets = []
        port = 0
        for _ in range(2):
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            sock.bind(('', port))
            port = sock.getsockname()[1]
            if port == DISCOVERY_PORT:
                raise OSError(errno.EADDRINUSE, 'Reserved for discovery')
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                            socket.inet_aton(GROUP) + interface)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, interface)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, b'\x01')
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, b'\x00')
            sockets.append(sock)

        tokens = {secrets.token_bytes(24): sock for sock in sockets}
        seen = set()
        for _ in range(3):
            for token, sender in tokens.items():
                sender.sendto(token, (GROUP, port))
            deadline = time.monotonic() + 1
            while len(seen) < 4 and time.monotonic() < deadline:
                ready, _, _ = select.select(sockets, [], [], max(0, deadline - time.monotonic()))
                for receiver in ready:
                    packet = receiver.recv(64)
                    if packet in tokens:
                        seen.add((tokens[packet], receiver))
            if len(seen) == 4:
                break
        own = sum(sender is receiver for sender, receiver in seen)
        print(f'IPv4 multicast control (TTL 0) received self {own}/2, other socket {len(seen)-own}/2.')
        return 0 if len(seen) == 4 else 77


if __name__ == '__main__':
    try:
        interface = default_interface()
    except (OSError, subprocess.SubprocessError, ValueError):
        interface = None
    if not interface:
        print('IPv4 multicast control unavailable. No eligible default private IPv4 interface identified.')
        raise SystemExit(77)
    try:
        raise SystemExit(probe(interface))
    except OSError as exc:
        print('IPv4 multicast control socket error', errno.errorcode.get(exc.errno, 'unknown'))
        raise SystemExit(77)
