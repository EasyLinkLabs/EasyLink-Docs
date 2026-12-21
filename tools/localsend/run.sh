#!/bin/sh
# Reproduce with unmodified official CLI and a fresh network namespace per case.
set -eu
umask 077
if [ "$#" -ne 2 ] && { [ "$#" -ne 3 ] || [ "$3" != --stable ]; }; then
    echo "Usage: $0 libeasylink_core.so LocalSend-CLI-1.19.1-linux-x86-64.tar.gz [--stable]" >&2
    exit 2
fi
lib=$(realpath "$1")
archive=$(realpath "$2")
script=$(realpath "$(dirname "$0")/probe.py")
expected=25c1c91cfb2f13cbe316441f087887174dad9891975d4005306af12461d590b2
if [ "$(sha256sum < "$archive" | cut -d' ' -f1)" != "$expected" ]; then
    echo 'Invalid official archive checksum' >&2
    exit 1
fi

work=$(mktemp -d --tmpdir="$(realpath "${TMPDIR:-/tmp}")" easylink-interop.XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
tar -xOzf "$archive" localsend-cli > localsend-cli
echo '26b799d69d55ffd7d6da3393a39890adc373dd380231e56c52eb2bca123d0403  localsend-cli' | sha256sum -c -
chmod 700 localsend-cli
for mode in single batch; do
    echo "Testing $mode"
    mkdir "$work/$mode"
    cd "$work/$mode"
    mkdir config data cache state downloads inbox
    env -i PATH=/usr/bin:/usr/sbin:/bin LANG=C.UTF-8 HOME="$PWD" TMPDIR="$PWD" \
        XDG_CONFIG_HOME="$PWD/config" XDG_CACHE_HOME="$PWD/cache" \
        XDG_DATA_HOME="$PWD/data" XDG_STATE_HOME="$PWD/state" \
        unshare --user --map-root-user --net sh -ec '
            ip link set lo up
            ip link add lab0 type veth peer name lab1
            ip addr add 10.67.1.1/24 dev lab0
            ip link set lab0 up
            ip link set lab1 up
            ip route add 224.0.0.0/4 dev lab0 src 10.67.1.1
            ../localsend-cli --version
            exec python3 -IB "$1" "$2" "$3" "$4"
        ' sh "$script" "$lib" "$mode" "${3:-}"
done
