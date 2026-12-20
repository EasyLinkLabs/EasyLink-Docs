#!/usr/bin/env bash
set -euo pipefail
cd "$RUNNER_TEMP"
# Resolve the same "latest" release as the download button, then pin its tag.
curl --proto '=https' --fail --silent --show-error --retry 3 \
  https://api.github.com/repos/EasyLinkLabs/EasyLink/releases/latest -o release.json
tag=$(jq -er 'select(.draft == false and .prerelease == false) | .tag_name' release.json)
[[ "$tag" =~ ^build-[0-9]+$ ]]
digest=$(jq -er '
  [.assets[] | select(.name == "EasyLink-Android.apk" and .state == "uploaded")]
  | if length == 1 then .[0].digest else error("Missing or ambiguous APK") end' release.json)
[[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
curl --proto '=https' --fail --silent --show-error --location --retry 3 \
  "https://github.com/EasyLinkLabs/EasyLink/releases/download/$tag/EasyLink-Android.apk" \
  -o EasyLink-Android.apk
echo "${digest#sha256:}  EasyLink-Android.apk" | sha256sum --check -
tools=$(find "$ANDROID_HOME/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)
"$tools/apksigner" verify EasyLink-Android.apk
"$tools/aapt" dump badging EasyLink-Android.apk > badging.txt
grep -q "^package: name='io.easylinklabs.easylink' " badging.txt
grep -q "^native-code: .*'x86_64'" badging.txt
echo "Verified $tag $digest" | tee -a "$GITHUB_STEP_SUMMARY"
