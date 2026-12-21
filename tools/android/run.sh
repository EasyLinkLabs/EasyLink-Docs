#!/usr/bin/env bash
set -euo pipefail
# Only for a clean GitHub-hosted VM. Never target a default or physical device.
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]]
serial=emulator-5568
export PATH="$ANDROID_HOME/platform-tools:$PATH"
# Supplying an older signed APK turns this run into an in-place upgrade
# check. The caller validates provenance/digests before staging both APKs.
if [[ -v EASYLINK_BASELINE_APK ]]; then
  [[ "$EASYLINK_BASELINE_APK" == /* && -f "$EASYLINK_BASELINE_APK" ]]
  tools=$(find "$ANDROID_HOME/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)
  [[ -x "$tools/apksigner" && -x "$tools/aapt" ]]
  export PATH="$tools:$PATH"
fi
adb start-server
if adb devices | grep -q '^emulator-5568[[:space:]]'; then exit 1; fi
# Use Android's GLES path for a headless software GPU. This leaves the
# installed release APK and system permissions unchanged.
"$ANDROID_HOME/emulator/emulator" -avd EasyLinkCI -port 5568 \
  -no-window -no-snapshot -no-boot-anim -noaudio -gpu swiftshader -feature -Vulkan \
  -camera-front none -camera-back none -memory 4096 -cores 2 \
  > "$RUNNER_TEMP/avd.log" 2>&1 &
emu=$!
trap 'kill "$emu" 2>/dev/null || true' EXIT
# Build while the AVD boots. The sender talks only to its ADB loopback forward.
(sh EasyLink-Core/prepare.sh && cargo build --locked --manifest-path EasyLink-Core/Cargo.toml --release --lib) &
build=$!
for i in {1..150}; do
  if ! kill -0 "$emu" 2>/dev/null; then
    grep -E '^ERROR|^FATAL' "$RUNNER_TEMP/avd.log" || true
    exit 1
  fi
  if [[ "$(adb -s "$serial" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)" == 1 ]]; then
    break
  fi
  sleep 2
done
[[ "$(adb -s "$serial" shell getprop sys.boot_completed | tr -d '\r')" == 1 ]]
python3 -u tools/android/probe.py launch "$RUNNER_TEMP/EasyLink-Android.apk"
wait "$build"
python3 -u tools/android/probe.py transfer EasyLink-Core/target/release/libeasylink_core.so
