"""APK release tests, restricted to the disposable EasyLinkCI Android emulator."""
import ctypes as c
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from contextlib import ExitStack
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from duplex import Job

PACKAGE = 'io.easylinklabs.easylink'
SERIAL = 'emulator-5568'
SENDER = 'EasyLink-CI'
FILENAME = 'EasyLink-CI.bin'
RECEIVE_OFF = '开启后，附近设备可以找到你'
RECEIVE_ON = '已开启，每次收件都需要你同意'
GUIDE = '新手指南与自检'


def check(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def passed(message):
    print('PASS', message)
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as out:
        print('- PASS', message, file=out)


def adb(*args, timeout=20):
    return subprocess.run(['adb', '-s', SERIAL, *map(str, args)], timeout=timeout,
                          capture_output=True, check=True).stdout


def shell(*args):
    return adb('shell', *args).decode(errors='replace').strip()


def check_emulator():
    check(os.environ.get('GITHUB_ACTIONS') == 'true' and
          os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted', 'CI only')
    check(adb('emu', 'avd', 'name').splitlines()[0] == b'EasyLinkCI', 'Unexpected AVD')
    check(shell('getprop', 'ro.boot.qemu') == '1', 'Emulator required')
    check(shell('getprop', 'ro.build.version.sdk') == '35', 'API 35 required')
    check(shell('getprop', 'ro.product.cpu.abi') == 'x86_64', 'x86_64 required')


class Apk(NamedTuple):
    path: Path
    code: int
    version: str
    signer: str


def inspect_apk(path):
    check(path.is_absolute() and path.is_file() and not path.is_symlink(),
          'Expected an absolute path to a regular APK')
    badging = subprocess.run(['aapt', 'dump', 'badging', path], capture_output=True,
                             check=True, timeout=30).stdout.decode(errors='replace')
    package = re.findall(r"^package: name='([^']+)' versionCode='([1-9]\d*)' "
                         r"versionName='(\d+\.\d+\.\d+)'", badging, re.M)
    check(len(package) == 1 and package[0][0] == PACKAGE, 'Unexpected APK identity')
    _, code, version = package[0]
    report = subprocess.run(['apksigner', 'verify', '--print-certs', path],
                            capture_output=True, check=True, timeout=60).stdout.decode(errors='replace')
    # Android SDKs may repeat the same signer across signature schemes.
    certs = re.findall(r'^(Signer #\d+|V[1-4](?:\.\d+)? Signer(?: #\d+)?:) '
                       r'certificate SHA-256 digest: ([0-9a-fA-F]{64})$', report, re.M)
    digests = {value.lower() for _, value in certs}
    check(len(digests) == 1 and all('#' not in name or name.rstrip(':').endswith('#1')
                                    for name, _ in certs), 'Expected one APK signing certificate')
    return Apk(path, int(code), version, digests.pop())


def upgrade_pair():
    if 'EASYLINK_BASELINE_APK' not in os.environ:
        return None
    previous = inspect_apk(Path(os.environ['EASYLINK_BASELINE_APK']))
    current = inspect_apk(Path(os.environ['RUNNER_TEMP']) / 'EasyLink-Android.apk')
    check(previous.signer == current.signer, 'APK signer changed')
    check(previous.code < current.code, 'APK versionCode must increase')
    check((0, 8, 0) <= tuple(map(int, previous.version.split('.')))
          <= tuple(map(int, current.version.split('.'))),
          'Expected v0.8 or newer without a versionName downgrade')
    return previous, current


def installed_uid(apk):
    state = shell('dumpsys', 'package', PACKAGE).split()
    check(f'versionCode={apk.code}' in state and f'versionName={apk.version}' in state,
          'Installed APK version mismatch')
    listing = shell('pm', 'list', 'packages', '-U', '--user', '0', PACKAGE)
    uid = re.findall(rf'^package:{re.escape(PACKAGE)} uid:(\d+)\s*$', listing, re.M)
    check(len(uid) == 1, 'Expected exactly one installed package UID')
    return uid[0]


def check_permissions():
    state = shell('dumpsys', 'package', PACKAGE)
    for item in ('CAMERA', 'RECORD_AUDIO'):
        check(f'android.permission.{item}: granted=false' in state,
              f'Expected {item} to remain ungranted')


def public_v02():
    # Docs can still be testing the previous public pair. The client build's
    # pre-release gate must always exercise the new navigation and persistence.
    return (os.environ.get('GITHUB_REPOSITORY') == 'EasyLinkLabs/EasyLink-Docs' and
            'versionName=0.2.0' in shell('dumpsys', 'package', PACKAGE).split())


def has_guide(minimum=(0, 8, 0)):
    state = shell('dumpsys', 'package', PACKAGE)
    version = re.search(r'\bversionName=(\d+)\.(\d+)\.(\d+)\b', state)
    check(version is not None, 'Cannot determine installed app version')
    return tuple(map(int, version.groups())) >= minimum


def receive_home():
    return has_guide((0, 10, 4))


def simple_receive():
    return has_guide((0, 10, 3))


def unified():
    return has_guide((0, 10, 2))


def v2():
    return has_guide((0, 10, 0))


def split_navigation():
    return has_guide((0, 9, 9))


def nodes():
    # Never log the hierarchy, screenshots, aliases, fingerprints or QR payload.
    path = '/data/local/tmp/easylink-ci.xml'
    try:
        shell('uiautomator', 'dump', path)
        root = ET.fromstring(adb('exec-out', 'cat', path))
        return list(root.iter('node'))
    except (ET.ParseError, subprocess.CalledProcessError):
        return []
    finally:
        shell('unlink', path, '2>/dev/null', '||', 'true')


def label(node):
    return (node.get('text', '') + '\n' + node.get('content-desc', '')).strip()


def screen_state(items):
    allowed = [GUIDE, '文件传输组件已加载', '重新检查网络',
               '媒体', '音视频', '摄像头', '麦克风', '选择共享内容', '附近电脑', '扫码连接',
               '收到文件请求', SENDER, FILENAME, '接收', '拒绝', '显示收件码',
               '允许接收文件', '文件互传', '传输历史', '已停止接收', '等待接收', '文件保存位置', '收件箱', '传输记录', '已接收', '已发送', '部分完成', '未完成', '已取消', '清空记录',
               '已收到 1 个文件', '另存为', '已收文件',
               '秒后过期', '关闭', '已开启', '开启后', '下载', 'Downloads', 'Save', 'SAVE',
               '暂时无法另存', '文件已另存', '正在处理', '没有可打开此文件的应用']
    return [key for key in allowed if any(key in label(n) for n in items)]


def find(text, *, exact=False, tab=False, timeout=35):
    choices = (text,) if isinstance(text, str) else text
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        items = nodes()
        for node in items:
            if node.get('package') != PACKAGE or node.get('enabled') == 'false':
                continue
            value = label(node)
            if tab:
                # Flutter appends a localized tab position. Match the button's
                # title, never a receipt message mentioning the inbox.
                if node.get('clickable') == 'true' and re.fullmatch(
                        re.escape(text) + r'(?:[\s,，]+(?:第\s*\d+\s*个标签|Tab \d+).*)?', value):
                    return node
            elif value in choices or (not exact and any(option in value for option in choices)):
                return node
        time.sleep(.35)
    count = sum(n.get('package') == PACKAGE for n in items)
    raise RuntimeError(f'Expected {text!r}, found {count} app nodes, markers {screen_state(items)}')


def tap(node):
    left, top, right, bottom = map(int, re.findall(r'\d+', node.get('bounds', '')))
    check(left < right and top < bottom, 'Control is outside the viewport')
    shell('input', 'tap', (left + right) // 2, (top + bottom) // 2)
    time.sleep(.5)


def set_reception(enabled):
    if simple_receive():
        tap(find('接收' if enabled else '发送', exact=True))
        find('二维码' if enabled else '媒体', exact=True)
        check_permissions()
        return
    if v2():
        tap(find('接收', exact=True) if enabled else find('停止接收', exact=True))
        find('等待接收' if enabled else '已停止接收')
        check_permissions()
        return
    tap(find('允许接收文件'))
    find(RECEIVE_ON if enabled else RECEIVE_OFF)
    check_permissions()


def check_guide_hidden(*, launch=False):
    # Only count a complete file screen. An empty accessibility dump or
    # another activity in the foreground must not pass the absence check.
    marker = "二维码" if launch and receive_home() else "媒体" if v2() else RECEIVE_OFF
    for _ in range(5):
        labels = [label(n) for n in nodes() if n.get('package') == PACKAGE]
        if any(marker in text for text in labels):
            check(not any(GUIDE in text for text in labels), 'First-use hint reappeared')
            return
        time.sleep(.35)
    raise RuntimeError('Could not verify first-use hint on file screen')


def first_use():
    if v2():
        tap(find('设置', exact=True))
        tap(find('使用帮助'))
    else:
        tap(find(GUIDE))
    # Do not start Android's accessibility dumper during the page transition.
    # A shell response and process check distinguish a stalled AVD from an
    # unavailable app. Never print the tree, process ID, or network details.
    time.sleep(2)
    check(shell('pidof', PACKAGE), 'App exited while opening guide')
    print('AVD and app process present after guide navigation')
    find('文件传输组件已加载')
    # This AVD has a private 10.0.x.x address, also required by receive_code().
    tap(find('重新检查网络'))
    find('已找到本机局域网地址')
    check_permissions()
    passed('Guide showed loaded transfer component and Android LAN with no media permissions')
    shell('input', 'keyevent', 'KEYCODE_BACK')
    # Wait for the reverse route animation to settle as on guide entry.
    time.sleep(3)
    check(shell('pidof', PACKAGE), 'App exited while returning from guide')
    if v2():
        tap(find('发送', exact=True))
    if v2():
        find('媒体')
    else:
        find(RECEIVE_OFF)
    check_guide_hidden()
    passed('Opened first-use guide, rechecked local network and returned without media permissions')


def start_activity():
    # The accessibility assertions below use Chinese labels on the API 35 AVD.
    if int(shell("getprop", "ro.build.version.sdk").strip()) >= 33:
        shell("cmd", "locale", "set-app-locales", PACKAGE, "--user", "0", "--locales", "zh-CN")
    # Use a CPU surface for route transitions in this headless AVD only.
    # Both launches must exercise the same installed APK and renderer.
    shell('am', 'start', '-W', '-n', PACKAGE + '/.MainActivity',
          '--ez', 'enable-impeller', 'false', '--ez', 'enable-software-rendering', 'true')


def resumed_media_picker():
    # Named originals use ACTION_OPEN_DOCUMENT. Older clients and the fallback
    # use Photo Picker. A background picker or the Files launcher is not enough.
    for line in shell('dumpsys', 'activity', 'activities').lower().splitlines():
        if 'resumedactivity' not in line:
            continue
        if re.search(r'\bcom\.(?:google\.)?android\.documentsui/\S*\.picker\.pickactivity\b', line):
            return 'DocumentsUI picker'
        if re.search(r'\bcom\.(?:google\.)?android\.providers\.media(?:\.module)?/\S*photopicker', line):
            return 'Photo Picker'
    return None


def open_media_tab():
    # The published APK and the candidate can have the same versionName.
    tab = find(('音视频', '摄像头'), exact=True)
    tap(tab)
    if label(tab) == '音视频':
        # Flutter can join the adjacent title and hint in one accessibility
        # label. Keep exact matches for the two tappable source controls.
        find('选择共享内容')
        # A fresh install starts with audio only. Deselecting it must disable
        # requests, and choosing the camera must re-enable them without capture.
        tap(find('麦克风', exact=True))
        find('请至少选择一项')
        tap(find('摄像头', exact=True))
        find('点击电脑或扫码请求共享')
        check_permissions()
        passed('Switched sharing sources without granting camera or microphone access')
    find('附近电脑')
    find('扫码连接')


def launch(apk):
    pair = upgrade_pair()
    if pair:
        check(PACKAGE not in shell('pm', 'list', 'packages', PACKAGE), 'Expected a clean emulator')
        apk = pair[0].path
        passed('Verified APK signatures, matching signer, package, and increasing versionCode')
    check(b'Success' in adb('install', apk, timeout=150), 'Installation failed')
    if pair:
        installed_uid(pair[0])
    shell('input', 'keyevent', 'KEYCODE_WAKEUP')
    shell('wm', 'dismiss-keyguard')
    # Keep the same logical Pixel 6 layout with fewer software-rendered pixels.
    shell('wm', 'size', '720x1600')
    shell('wm', 'density', '240')
    time.sleep(1)
    start_activity()
    if receive_home():
        find('二维码', exact=True)
        passed('Opened Receive by default without granting camera or microphone access')
        tap(find('发送', exact=True))
    if v2():
        find('文件', exact=True)
        find('媒体')
    else:
        find('选择文件')
        find(RECEIVE_OFF)
    check_permissions()
    passed('Installed the APK and verified the file screen')
    if receive_home():
        tap(find('媒体', exact=True))
        for _ in range(12):
            picker = resumed_media_picker()
            if picker:
                break
            time.sleep(.5)
        else:
            raise RuntimeError('Android 15 media selection did not open a system picker')
        # ActivityResumed can precede the first interactive picker frame.
        # Retry Back only when the system picker still owns the activity.
        for _ in range(3):
            time.sleep(2)
            if resumed_media_picker() != picker:
                break
            shell('input', 'keyevent', 'KEYCODE_BACK')
        find('媒体', exact=True)
        check_permissions()
        passed(f'Media opened the Android {picker} and returned without a selection')
    if has_guide():
        first_use()
    if v2():
        open_media_tab()
    elif split_navigation():
        tap(find('摄像头', tab=True))
        find('手机摄像头')
    else:
        tap(find('音视频预览', tab=not public_v02()))
        find('将手机连接到电脑')
    if not v2():
        find('查找电脑', exact=True)
    check_permissions()
    passed('Opened media preview without granting camera or microphone permission')
    shell('input', 'keyevent', 'KEYCODE_BACK')
    set_reception(True)
    find('二维码' if unified() else '收件码', exact=True) if v2() else find('显示收件码')
    passed('Enabled file reception; camera and microphone remain ungranted')


def receive_code():
    button = find('二维码' if unified() else '收件码', exact=True) if v2() else find('显示收件码')
    # Only log allowlisted phase names. No digests, addresses or real aliases.
    for node in nodes():
        stage = node.get('resource-id', '').split('receiver-profile-')[-1]
        if node.get('package') == PACKAGE and stage in {
                'read', 'generate', 'validate', 'commit', 'check', 'devices', 'unavailable', 'ready'}:
            print('Receiver profile state:', stage)
    tap(button)
    find('秒后过期')
    for _ in range(5):
        # Read this emulator's own short-lived code entirely in memory.
        image = adb('exec-out', 'screencap', '-p')
        result = subprocess.run(['zbarimg', '-q', '--raw', '-'], input=image,
                                capture_output=True, timeout=10)
        match = re.fullmatch(rb'easylink:files:1:10\.0\.\d+\.\d+:(\d+):([0-9A-F]{64}):(\d{13}):[\w=-]+',
                             result.stdout.strip())
        if match:
            port, pin, expires = match.groups()
            check(1024 <= int(port) <= 65535 and int(expires) > time.time() * 1000,
                  'Invalid or expired receive code')
            tap(find('关闭', exact=True))
            return int(port), pin.decode()
        time.sleep(.5)
    raise RuntimeError('Could not decode the displayed receive code')


def send(library, port, pin):
    lib = c.CDLL(library)
    for name, args, result in [
        ('el_start_v1', [c.c_char_p], c.c_void_p),
        ('el_poll', [c.c_void_p], c.c_void_p),
        ('el_free', [c.c_void_p], None),
        ('el_close', [c.c_void_p], None),
    ]:
        func = getattr(lib, name)
        func.argtypes, func.restype = args, result
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        sample = Path(tmp) / FILENAME
        payload = os.urandom(1024 * 1024)
        sample.write_bytes(payload)
        tx = Job(stack, lib, action='send', alias=SENDER, endpoint=f'127.0.0.1:{port}',
                 fingerprint=pin, files=[str(sample)])
        deadline = time.monotonic() + 100
        accepted = sent = False
        while time.monotonic() < deadline:
            event = tx.event()
            kind = event.get('type')
            if kind == 'waiting':
                # Waiting starts before the handshake. Surface native errors
                # promptly, and match only the generated file and sender.
                for attempt in range(10):
                    pending = tx.event()
                    check(not pending, 'Sender advanced before approval')
                    snapshot = nodes()
                    app = [n for n in snapshot if n.get('package') == PACKAGE]
                    labels = [label(n) for n in app]
                    controls = [n for n in app if label(n) in ('接收文件', '接收')]
                    if any(label(n) == '接收文件' for n in controls):
                        controls = [n for n in controls if label(n) == '接收文件']
                    if attempt == 1:
                        print('Visible controls:', screen_state(snapshot))
                    if (len(controls) == 1 and any(SENDER in text for text in labels)
                            and any(FILENAME in text for text in labels)):
                        tap(controls[0])
                        passed("Approved the matching file offer")
                        accepted = True
                        break
                    time.sleep(.5)
                check(accepted, 'No matching incoming offer or accept control')
            elif kind == 'sent':
                sent = event.get('name') == FILENAME
            elif kind == 'finished':
                check(accepted and sent, 'No transfer confirmation')
                if has_guide((0, 11, 8)):
                    find('接收完成', exact=True)
                    find(SENDER)
                    find(FILENAME)
                    tap(find('完成', exact=True))
                    find('二维码', exact=True)
                    passed('Confirmed the peer and file on the receipt screen')
                else:
                    find('已收到 1 个文件')
                return payload
            time.sleep(.05)
    items = nodes()
    print('Visible transfer markers:', screen_state(items))
    print('System permission controller visible:', any(
        n.get('package', '').endswith('.permissioncontroller') for n in items))
    print('App running:', bool(shell('pidof', PACKAGE)))
    raise TimeoutError('File transfer did not finish')


def open_history():
    marker = "历史选项" if unified() else "清空记录"
    # The transition may still be settling after closing the receipt panel.
    for attempt in range(4):
        items = [n for n in nodes() if n.get('package') == PACKAGE]
        if any(marker in label(n) for n in items):
            return
        controls = [n for n in items if label(n) == '传输历史']
        if len(controls) == 1:
            tap(controls[0])
        time.sleep(1)
    find(marker)


def downloads():
    # A second save in the same folder gets a provider-generated suffix.
    return {name for name in shell('ls', '-1', '/sdcard/Download').splitlines()
            if re.fullmatch(r'EasyLink-CI(?: ?\(\d+\))?\.bin', name)}


def export(payload, legacy):
    before = downloads()
    modern = unified()
    if modern:
        open_history()
        find(FILENAME)
        tap(find('文件操作'))
    elif v2():
        open_history()
        tap(find('收件箱'))
    elif split_navigation():
        tap(find('传输', tab=True))
        tap(find('收件箱'))
    else:
        tap(find('收件箱', exact=legacy, tab=not legacy))
    if not modern:
        find('已收文件')
        find(FILENAME)
    tap(find('另存为', exact=True))
    passed('Selected the received file for export')
    # Match either AOSP or Google DocumentsUI. Text and content-desc can
    # duplicate each other, and the actual text can be upper case.
    for attempt in range(6):
        items = nodes()
        system = [n for n in items if n.get('package', '').endswith('.documentsui')]
        for marker in ('暂时无法另存', '无法打开系统保存窗口', '找不到已收文件',
                       '这个位置无法保存', '保存失败', '请先完成正在进行的另存操作'):
            if any(marker in label(n) for n in items):
                raise RuntimeError('APK export error: ' + marker)
        choices = [n for n in system if n.get('enabled') == 'true' and (
            n.get('resource-id') in ('android:id/button1', 'com.android.documentsui:id/save_button')
            or any(n.get(key, '').lower() in ('save', '保存') for key in ('text', 'content-desc')))]
        if attempt < 2:
            print('DocumentsUI nodes:', len(system), 'Save controls:', len(choices),
                  'markers:', screen_state(items))
        if choices:
            tap(choices[0])
            break
        if legacy and not system and any(label(n) == '收件箱' for n in items):
            print('No DocumentsUI activity, retrying export once from the inbox')
            tap(find('收件箱', exact=True))
            tap(find('另存为', exact=True))
        time.sleep(.35)
    else:
        raise RuntimeError('System Save button unavailable')
    for _ in range(20):
        for name in downloads() - before:
            data = subprocess.run(['adb', '-s', SERIAL, 'shell', '-T', "cat '/sdcard/Download/" + name + "'"],
                                  capture_output=True, timeout=10).stdout
            if hashlib.sha256(data).digest() == hashlib.sha256(payload).digest():
                passed('Saved through Android DocumentsUI and verified all 1,048,576 bytes by SHA-256')
                return
        time.sleep(.5)
    raise RuntimeError('Exported file not found or content mismatch')


def verify_received_entry():
    # Require the result on the same entry as the test sender. A selectable
    # filename owns its own accessibility node. Never dump the UI tree.
    find('历史选项' if unified() else '清空记录')
    find(FILENAME)
    for _ in range(12):
        items = nodes()
        for node in items:
            if node.get('package') != PACKAGE:
                continue
            result = node.get('resource-id', '').split('/')[-1]
            value = label(node)
            # Some OEM accessibility bridges omit resource-id. Require the
            # explicit status and direction in the spoken label in either case.
            if (result in ('', 'transfer-incoming-completed') and
                    '已接收' in value and f'来自 {SENDER}' in value):
                return
        time.sleep(.4)
    raise RuntimeError(f'No completed incoming history row for the test sender: {screen_state(items)}')


def verify_restart(pin):
    if v2():
        for _ in range(1 if unified() else 2):
            shell('input', 'keyevent', 'KEYCODE_BACK')
            time.sleep(1)
        find('媒体' if simple_receive() else '已停止接收')
    else:
        tap(find('首页' if split_navigation() else '文件互传', tab=True))
        find(RECEIVE_OFF)
    old_pid = shell('pidof', PACKAGE)
    shell('am', 'force-stop', PACKAGE)
    start_activity()
    find('二维码' if receive_home() else '媒体' if v2() else RECEIVE_OFF)
    check(shell('pidof', PACKAGE) != old_pid, 'App process did not restart')
    if has_guide():
        check_guide_hidden(launch=True)
        passed('First-use hint remained dismissed after restart')
    set_reception(True)
    _, restarted_pin = receive_code()
    set_reception(False)
    same_identity = restarted_pin == pin
    if same_identity:
        passed('Decoded a new receive code and confirmed the receiver identity survived restart')
    else:
        print('Receiver fingerprint changed after restart')
    if v2():
        open_history()
    else:
        tap(find('传输' if split_navigation() else '传输记录', tab=True))
    verify_received_entry()
    passed('Verified received file name, sender and status after force-stop and restart')
    check(same_identity, 'Receiver fingerprint changed after restart')


def display_alias(legacy=False):
    if not legacy and v2():
        # The first settings row contains the alias and the platform label.
        for _ in range(6):
            for n in nodes():
                text = label(n)
                if n.get('package') == PACKAGE and n.get('resource-id', '').endswith('local-device-alias') and text:
                    return text.removesuffix('Android').strip(' ,，\n')
                if n.get('package') == PACKAGE and 'Android' in text:
                    alias = text.split('Android')[0].strip(' ,，\n')
                    if alias:
                        return alias
            time.sleep(.5)
        raise RuntimeError('Could not read the device name from settings')
    # The app generates a random display name on fresh install. Compare only
    # in memory, and never include the name in a failure or job summary.
    for _ in range(5):
        names = {name for node in nodes() if node.get('package') == PACKAGE
                 for name in re.findall(r'易连 \d{4}(?!\d)', label(node))}
        if len(names) == 1:
            return names.pop()
        time.sleep(.5)
    raise RuntimeError('Could not read the display name on the file screen')


def upgrade(pair, pin):
    previous, current = pair
    uid = installed_uid(previous)
    if tuple(map(int, previous.version.split('.'))) >= (0, 10, 0):
        tap(find('设置', exact=True))
    alias = display_alias()
    shell('am', 'force-stop', PACKAGE)
    check(b'Success' in adb('install', '-r', current.path, timeout=150), 'In-place update failed')
    check(installed_uid(current) == uid, 'Package UID changed during update')
    start_activity()
    modern = tuple(map(int, current.version.split('.'))) >= (0, 10, 0)
    find('二维码' if tuple(map(int, current.version.split('.'))) >= (0, 10, 4) else '媒体' if modern else RECEIVE_OFF)
    check_guide_hidden(launch=True)
    if modern:
        tap(find('设置', exact=True))
    check(display_alias(legacy=tuple(map(int, previous.version.split('.'))) < (0, 10, 0)) == alias, 'Display name changed during update')
    check_permissions()
    set_reception(True)
    _, current_pin = receive_code()
    set_reception(False)
    check(current_pin == pin, 'Receiver fingerprint changed during update')
    passed(f'In-place upgrade {previous.version}+{previous.code} → {current.version}+{current.code}'
           ' preserved app UID, display name, guide preference and receiver identity')
    # Export for the first time only after the upgrade. No stale external
    # copy can satisfy the subsequent digest check.
    if tuple(map(int, previous.version.split('.'))) < (0, 10, 4):
        check(shell('test', '!', '-e', '/sdcard/Download/' + FILENAME, '&&', 'echo', 'absent')
              == 'absent', 'Unexpected pre-existing export')


def transfer(library):
    port, pin = receive_code()
    find('二维码' if simple_receive() else '等待接收' if v2() else RECEIVE_ON)
    passed('Decoded and closed the in-app receive code without camera access')
    local = int(adb('forward', 'tcp:0', f'tcp:{port}'))
    try:
        payload = send(library, local, pin)
        passed('Linux sender and Android receiver confirmed a 1 MiB HTTPS transfer via ADB')
    finally:
        adb('forward', '--remove', f'tcp:{local}')
    if simple_receive():
        directory = '/sdcard/Download/' if receive_home() else '/sdcard/Download/EasyLink/'
        for _ in range(20):
            data = subprocess.run(['adb', '-s', SERIAL, 'exec-out', 'cat', directory + FILENAME],
                                  capture_output=True, timeout=10).stdout
            if hashlib.sha256(data).digest() == hashlib.sha256(payload).digest():
                passed('Verified default download file by SHA-256')
                break
            time.sleep(.5)
        else:
            raise RuntimeError('Default download missing or incomplete')
    set_reception(False)
    passed('Disabled file reception and checked runtime permissions')
    pair = upgrade_pair()
    if pair:
        upgrade(pair, pin)
    legacy = public_v02()
    export(payload, legacy)
    if not legacy:
        verify_restart(pin)


if __name__ == '__main__':
    check_emulator()
    {'launch': launch, 'transfer': transfer}[sys.argv[1]](sys.argv[2])
