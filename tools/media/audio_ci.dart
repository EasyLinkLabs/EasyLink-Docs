// Copied into the pinned app's lib/ only in a disposable debug build.
import 'dart:async';
import 'dart:io';

import 'package:easylink/media_session.dart';
import 'package:easylink/pairing_code.dart' show isLanAddress;
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';

const _dir = '/data/user/0/io.easylinklabs.easylink/files';
const _video = String.fromEnvironment('PROBE_SOURCE') == 'video';
const _nonce = String.fromEnvironment('EASYLINK_AUDIO_CI');

void _require(bool ok) {
  if (!ok) throw StateError('Audio integration check failed');
}

void _stage(String name) {
  File('$_dir/audio-ci-next').writeAsStringSync(name);
  File('$_dir/audio-ci-next').renameSync('$_dir/audio-ci-status');
}

// Observe only the method-name prefix, never arguments or results. Calls,
// handlers and response futures still go through Flutter's real messenger.
class _ProbeBinding extends WidgetsFlutterBinding {
  ValueChanged<String>? mark;

  @override
  BinaryMessenger createBinaryMessenger() =>
      _ProbeMessenger(super.createBinaryMessenger(), this);
}

class _ProbeMessenger implements BinaryMessenger {
  _ProbeMessenger(this.real, this.binding);
  final BinaryMessenger real;
  final _ProbeBinding binding;

  @override
  Future<ByteData?>? send(String channel, ByteData? message) {
    if (binding.mark != null &&
        channel == 'FlutterWebRTC.Method' &&
        message != null) {
      final name = const StandardMessageCodec().readValue(ReadBuffer(message));
      final stage = switch (name) {
        'initialize' => 'RTC_INIT',
        'getUserMedia' => 'GET_USER_MEDIA',
        'createPeerConnection' => 'CREATE_PEER',
        'addTransceiver' => 'ADD_TRANSCEIVER',
        'createOffer' => 'CREATE_OFFER',
        'createAnswer' => 'CREATE_ANSWER',
        'setLocalDescription' => 'GATHER_ICE',
        'getLocalDescription' => 'FILTER_LAN_SDP',
        'setRemoteDescription' => 'APPLY_REMOTE_SDP',
        _ => null,
      };
      if (stage != null) binding.mark!(stage);
    }
    return real.send(channel, message);
  }

  @override
  void setMessageHandler(String channel, MessageHandler? handler) =>
      real.setMessageHandler(channel, handler);

  @override
  Future<void> handlePlatformMessage(
    String channel,
    ByteData? data,
    PlatformMessageResponseCallback? callback,
  ) =>
      // ignore: deprecated_member_use
      real.handlePlatformMessage(channel, data, callback);
}

Future<Set<String>> _lan() async =>
    (await NetworkInterface.list(type: InternetAddressType.IPv4))
        .expand((nic) => nic.addresses)
        .map((ip) => ip.address)
        .where(isLanAddress)
        .toSet();

Future<void> _waitForLan() async {
  // sys.boot_completed may precede DHCP. Do not keep this first address
  // snapshot: Android can bring up another interface during ICE gathering.
  final elapsed = Stopwatch()..start();
  while ((await _lan()).isEmpty) {
    _require(elapsed.elapsed.inSeconds < 15);
    await Future<void>.delayed(const Duration(milliseconds: 250));
  }
}

Future<void> _until(bool Function() ready) async {
  final elapsed = Stopwatch()..start();
  while (!ready()) {
    _require(elapsed.elapsed.inSeconds < 30);
    await Future<void>.delayed(const Duration(milliseconds: 100));
  }
}

Future<void> main() async {
  final binding = _ProbeBinding();
  final guard = File('$_dir/audio-ci-once');
  if (!Platform.isAndroid ||
      !kDebugMode ||
      _nonce.length != 32 ||
      !guard.existsSync() ||
      guard.readAsStringSync().trim() != _nonce) {
    return;
  }
  guard.deleteSync();
  runApp(
    const Directionality(
      textDirection: TextDirection.ltr,
      child: Center(child: Text('CI · Android 模拟器音视频自测')),
    ),
  );
  await WidgetsBinding.instance.endOfFrame;
  var step = 'START';
  void mark(String next) => _stage(step = next);
  mark('WAIT_FOR_LAN');
  try {
    await _waitForLan();
    binding.mark = mark;
    await _exercise(mark).timeout(const Duration(seconds: 100));
    mark('RELEASED');
  } catch (_) {
    _stage('FAILED_$step');
  } finally {
    binding.mark = null;
  }
}

Future<void> _exercise(void Function(String) mark) async {
  final toPhone = StreamController<SignalMessage>();
  final toViewer = StreamController<SignalMessage>();
  final descriptions = <String>{};
  // Only exchange the two in-process peers' local, single-track descriptions.
  // The production WebRTC engine also rejects public routes and has no STUN.
  Future<void> send(
    StreamController<SignalMessage> to,
    SignalMessage message,
  ) async {
    if (message case {'sdp': String sdp, 'type': String type}) {
      mark('CHECK_DESCRIPTION');
      _require(type == (to == toViewer ? 'offer' : 'answer'));
      final lines = sdp.split('\r\n');
      _require(
        lines
            .where((line) => line.startsWith('m='))
            .single
            .startsWith(_video ? 'm=video ' : 'm=audio '),
      );
      final candidates = lines.where((line) => line.startsWith('a=candidate:'));
      _require(candidates.isNotEmpty);
      mark(type == 'offer' ? 'CHECK_OFFER_LAN' : 'CHECK_ANSWER_LAN');
      final local = await _lan();
      _require(local.isNotEmpty);
      for (final candidate in candidates) {
        final fields = candidate.split(' ');
        _require(
          fields.length >= 8 &&
              fields[2].toLowerCase() == 'udp' &&
              fields[6] == 'typ' &&
              fields[7] == 'host' &&
              local.contains(fields[4]),
        );
      }
      descriptions.add(type);
      mark(type == 'offer' ? 'MEDIA_OFFER' : 'MEDIA_ANSWER');
    }
    to.add(message);
  }

  PreviewSession peer(bool phone) {
    final destination = phone ? toViewer : toPhone;
    return PreviewSession(
      phone: phone,
      remoteAlias: 'CI',
      checkCode: 'CI',
      messages: (phone ? toPhone : toViewer).stream,
      send: (message) => send(destination, message),
      disconnect: destination.close,
    );
  }

  final sender = peer(true);
  final receiver = peer(false);
  try {
    mark('REQUEST');
    sender.request(
      (camera: _video, microphone: !_video),
      outputMicrophone: !_video,
      outputCamera: _video,
      lowBandwidth: _video,
    );
    await _until(() => receiver.phase == PreviewPhase.review);
    _require(
      receiver.microphone != _video &&
          receiver.camera == _video &&
          receiver.rtc == null,
    );
    receiver.approve();
    await _until(() => sender.phase == PreviewPhase.ready);
    _require(sender.rtc == null);
    mark('START_SHARING');
    await sender.startSharing();
    _require(!sender.ended);
    await _until(() {
      _require(!sender.ended && !receiver.ended);
      return sender.active &&
          receiver.active &&
          (_video
              ? receiver.rtc?.receivedVideo != null
              : receiver.rtc?.receivedAudio != null);
    });
    mark('VERIFY_TRACKS');
    _require(descriptions.containsAll(['offer', 'answer']));
    if (_video) {
      mark('WAIT_FOR_VIDEO');
      _require(
        receiver.rtc!.receivedAudio == null && !receiver.allowMicrophone,
      );
      await _until(() {
        _require(sender.active && receiver.active);
        return receiver.rtc!.firstFrame &&
            (receiver.rtc!.stats.frames ?? 0) > 1;
      });
      mark('VIDEO_ONLY');
      _require(sender.allowCamera && receiver.allowCamera && sender.canMirror);
      final old = receiver.mirror;
      await sender.toggleMirror();
      await _until(() => receiver.mirror != old);
      mark('REVOKING_CAMERA');
      await sender.revokeCameraOutput();
      await _until(() => !receiver.allowCamera);
      _require(
        !receiver.canOutputCamera && !sender.allowCamera && receiver.active,
      );
      sender.end();
      await _until(() => sender.ended && receiver.ended);
      _require(sender.rtc == null && receiver.rtc == null);
      return;
    }
    final audio = receiver.rtc!.receivedAudio!;
    _require(audio.kind == 'audio' && !audio.enabled);
    _require(
      receiver.rtc!.receivedVideo == null && sender.rtc!.renderer == null,
    );
    _require(!receiver.canOutputMicrophone && !receiver.monitor);
    mark('AUDIO_ONLY');
    await Future<void>.delayed(const Duration(seconds: 2));
    mark('MUTING');
    await sender.toggleMute();
    await _until(() => sender.muted && receiver.muted);
    _require(sender.active && receiver.active);
    mark('UNMUTING');
    await sender.toggleMute();
    await _until(() => !sender.muted && !receiver.muted);
    _require(receiver.muteEpoch == 1 && sender.active && receiver.active);
    await Future<void>.delayed(const Duration(seconds: 1));
    mark('REVOKING');
    _require(sender.allowMicrophone && receiver.allowMicrophone);
    await sender.revokeMicrophoneOutput();
    await _until(() => sender.ended && receiver.ended);
    _require(
      sender.rtc == null && receiver.rtc == null && !sender.allowMicrophone,
    );
  } finally {
    sender.dispose();
    receiver.dispose();
  }
}
