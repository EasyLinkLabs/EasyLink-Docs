// Copied into the pinned app's lib/ only in a disposable debug build.
import 'dart:async';
import 'dart:io';

import 'package:easylink/media_session.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';

const _dir = '/data/user/0/io.easylinklabs.easylink/files';
const _nonce = String.fromEnvironment('EASYLINK_AUDIO_CI');

void _require(bool ok) {
  if (!ok) throw StateError('Audio integration check failed');
}

void _stage(String name) {
  File('$_dir/audio-ci-next').writeAsStringSync(name);
  File('$_dir/audio-ci-next').renameSync('$_dir/audio-ci-status');
}

Future<void> _until(bool Function() ready) async {
  final elapsed = Stopwatch()..start();
  while (!ready()) {
    _require(elapsed.elapsed.inSeconds < 30);
    await Future<void>.delayed(const Duration(milliseconds: 100));
  }
}

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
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
      child: Center(child: Text('CI · Android 模拟器麦克风自测')),
    ),
  );
  await WidgetsBinding.instance.endOfFrame;
  var step = 'START';
  void mark(String next) => _stage(step = next);
  mark('LOCAL_ADDRESSES');
  try {
    final addresses = (await NetworkInterface.list(
      type: InternetAddressType.IPv4,
    )).expand((nic) => nic.addresses).map((ip) => ip.address).toSet();
    _require(addresses.isNotEmpty);
    await _exercise(addresses, mark).timeout(const Duration(seconds: 100));
    mark('RELEASED');
  } catch (_) {
    _stage('FAILED_$step');
  }
}

Future<void> _exercise(Set<String> local, void Function(String) mark) async {
  final toPhone = StreamController<SignalMessage>();
  final toViewer = StreamController<SignalMessage>();
  final descriptions = <String>{};
  // Only exchange the two in-process peers' local, audio-only descriptions.
  // The production WebRTC engine also rejects public routes and has no STUN.
  Future<void> send(
    StreamController<SignalMessage> to,
    SignalMessage message,
  ) async {
    if (message case {'sdp': String sdp, 'type': String type}) {
      final lines = sdp.split('\r\n');
      _require(
        lines
            .where((line) => line.startsWith('m='))
            .single
            .startsWith('m=audio '),
      );
      final candidates = lines.where((line) => line.startsWith('a=candidate:'));
      _require(candidates.isNotEmpty);
      for (final candidate in candidates) {
        final fields = candidate.split(' ');
        _require(fields[7] == 'host' && local.contains(fields[4]));
      }
      descriptions.add(type);
      mark(type == 'offer' ? 'AUDIO_OFFER' : 'AUDIO_ANSWER');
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
    sender.request((camera: false, microphone: true), outputMicrophone: true);
    await _until(() => receiver.phase == PreviewPhase.review);
    _require(receiver.microphone && !receiver.camera && receiver.rtc == null);
    receiver.approve();
    await _until(() => sender.phase == PreviewPhase.ready);
    _require(sender.rtc == null);
    mark('GET_USER_MEDIA');
    await sender.startSharing();
    _require(!sender.ended);
    await _until(() {
      _require(!sender.ended && !receiver.ended);
      return sender.active &&
          receiver.active &&
          receiver.rtc?.receivedAudio != null;
    });
    _require(descriptions.containsAll(['offer', 'answer']));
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
