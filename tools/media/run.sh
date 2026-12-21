#!/usr/bin/env bash
set -Eeuo pipefail
trap 'echo "Android media check failed at run.sh line $LINENO" >&2' ERR
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]]
[[ "${EASYLINK_AUDIO_CI:-}" =~ ^[0-9a-f]{32}$ ]]
apk=EasyLink/app/build/app/outputs/flutter-apk/app-debug.apk
test -f "$apk"
if [[ ! -w /dev/kvm ]]; then
  sudo apt-get update -qq
  sudo apt-get install -y --no-install-recommends acl
  sudo setfacl -m "u:$(id -un):rw" /dev/kvm
fi
image='system-images;android-35;google_apis;x86_64'
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
sdkmanager "emulator" "platform-tools" "$image" >/dev/null
export ANDROID_AVD_HOME="$RUNNER_TEMP/audio-avd"
mkdir -p "$ANDROID_AVD_HOME"
echo no | avdmanager create avd -n EasyLinkAudioCI -k "$image" --device pixel_6
if [[ ! -f "$ANDROID_AVD_HOME/EasyLinkAudioCI.ini" ]]; then
  profile=$(find "$HOME" -name EasyLinkAudioCI.ini -print -quit)
  test -f "$profile"
  ANDROID_AVD_HOME="$(dirname "$profile")"
fi
case "$PROBE_SOURCE" in
  audio) front=none; grant=RECORD_AUDIO; denied=CAMERA ;;
  video) front=emulated; grant=CAMERA; denied=RECORD_AUDIO ;;
  *) exit 1 ;;
esac
serial=emulator-5570
adb start-server
if adb devices | grep -q '^emulator-5570[[:space:]]'; then exit 1; fi
"$ANDROID_HOME/emulator/emulator" -avd EasyLinkAudioCI -port 5570 \
  -no-window -no-snapshot -wipe-data -no-boot-anim -noaudio -gpu swiftshader_indirect \
  -camera-front "$front" -camera-back none -memory 4096 -cores 2 \
  > "$RUNNER_TEMP/audio-avd.log" 2>&1 &
emu=$!
trap 'kill "$emu" 2>/dev/null || true' EXIT
device() { adb -s "$serial" "$@"; }
prop() { device shell getprop "$1" | tr -d '\r'; }
for _ in {1..150}; do
  kill -0 "$emu"
  if [[ "$(prop sys.boot_completed 2>/dev/null || true)" == 1 ]]; then break; fi
  sleep 2
done
[[ "$(prop sys.boot_completed)" == 1 && "$(prop ro.boot.qemu)" == 1 ]]
[[ "$(prop ro.build.version.sdk)" == 35 && "$(prop ro.product.cpu.abi)" == x86_64 ]]
device emu avd name | tr -d '\r' | grep -Fx EasyLinkAudioCI
pkg=io.easylinklabs.easylink
device install -t "$apk"
device shell input keyevent KEYCODE_WAKEUP
device shell wm dismiss-keyguard
echo "Granting only $grant on the disposable AVD."
device shell pm grant "$pkg" "android.permission.$grant"
check_permissions() {
  local state ops
  state="$(device shell dumpsys package "$pkg")"
  grep -E 'android[.]permission[.](RECORD_AUDIO|CAMERA)(:|[[:space:]]|$)' <<< "$state" || true
  grep -Eq "android[.]permission[.]$grant:[[:space:]]*granted=true" <<< "$state"
  grep -Eq "^[[:space:]]+android[.]permission[.]$denied(:|[[:space:]]|$)" <<< "$state"
  if grep -Eq "android[.]permission[.]$denied:[[:space:]]*granted=true" <<< "$state"; then
    echo "Unexpected $denied grant" >&2
    return 1
  fi
  ops="$(device shell cmd appops get "$pkg" "$denied")"
  if [[ "$ops" == *time=* || "$ops" == *running* || "$ops" == *Error* ]]; then
    echo "Cannot confirm unused $denied app-op" >&2
    return 1
  fi
}
check_permissions
echo "Launching the one-time $PROBE_SOURCE probe."
device shell "run-as $pkg sh -c 'mkdir -p files && echo $EASYLINK_AUDIO_CI > files/audio-ci-once'"
device shell am start -W -n "$pkg/.MainActivity" >/dev/null
last=''
for _ in {1..120}; do
  kill -0 "$emu"
  stage="$(device shell run-as "$pkg" cat files/audio-ci-status 2>/dev/null | tr -d '\r\n' || true)"
  if [[ "$last" != "$stage" && "$stage" =~ ^[A-Z_]+$ ]]; then
    printf 'Probe stage %s\n' "$stage"
    last="$stage"
  fi
  case "$stage" in
    FAILED_*)
      check_permissions
      ops="$(device shell cmd appops get "$pkg" "$grant")"
      if [[ "$ops" == *time=* || "$ops" == *running* ]]; then
        echo 'Android AppOps saw selected source access before the probe failed.'
      else
        echo 'Android AppOps did not confirm selected source access before failure.'
      fi
      exit 1 ;;
    RELEASED) break ;;
  esac
  sleep 1
done
[[ "$last" == RELEASED ]] || { echo 'Probe never reported release.' >&2; exit 1; }
check_permissions
# No raw logs, SDP, sound or APK are exported from this job.
for _ in {1..15}; do
  ops="$(device shell cmd appops get "$pkg" "$grant")"
  if [[ "$ops" == *time=* && "$ops" != *running* ]]; then
    echo 'Android recorded selected source access and released it. Other permission remained denied.'
    exit 0
  fi
  sleep 1
done
echo 'Could not verify completed selected source access through Android AppOps.' >&2
exit 1
