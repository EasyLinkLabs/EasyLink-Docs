"""Offline tests for the optional in-place APK gate. No ADB or private keys."""
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

import probe


PREVIOUS = probe.Apk(Path('/fixtures/old.apk'), 17, '0.8.1', 'ab' * 32)
CURRENT = probe.Apk(Path('/fixtures/EasyLink-Android.apk'), 18, '0.8.2', PREVIOUS.signer)


class UpgradeGate(unittest.TestCase):
    def test_no_baseline_keeps_fresh_install(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(probe.upgrade_pair())

    def pair(self, old, new):
        with patch.dict(os.environ, EASYLINK_BASELINE_APK=str(old.path), RUNNER_TEMP='/fixtures'), \
             patch.object(probe, 'inspect_apk', side_effect=[old, new]) as inspect:
            result = probe.upgrade_pair()
            self.assertEqual(inspect.call_args_list, [call(PREVIOUS.path), call(CURRENT.path)])
            return result

    def test_only_higher_codes_same_certificate(self):
        self.assertEqual(self.pair(PREVIOUS, CURRENT), (PREVIOUS, CURRENT))
        self.pair(PREVIOUS, CURRENT._replace(version=PREVIOUS.version))
        for different in [dict(code=17), dict(code=16), dict(signer='01' * 32), dict(version='0.8.0')]:
            with self.subTest(change=different), self.assertRaises(RuntimeError):
                self.pair(PREVIOUS, CURRENT._replace(**different))
        with self.assertRaises(RuntimeError):
            self.pair(PREVIOUS._replace(version='0.7.0'), CURRENT)

    def test_sdk_output(self):
        manifest = ("package: name='io.easylinklabs.easylink' versionCode='18' "
                    "versionName='0.8.2' platformBuildVersionName='16'")
        old_sdk = 'Signer #1 certificate SHA-256 digest: ' + CURRENT.signer
        new_sdk = 'V2 Signer: certificate SHA-256 digest: ' + CURRENT.signer.upper()

        def read(badging, report):
            outputs = [SimpleNamespace(stdout=value.encode()) for value in (badging, report)]
            with patch.object(Path, 'is_file', return_value=True), \
                 patch.object(probe.subprocess, 'run', side_effect=outputs) as run:
                result = probe.inspect_apk(CURRENT.path)
                self.assertTrue(all(command.kwargs['check'] for command in run.call_args_list))
                return result

        for output in (old_sdk, new_sdk, new_sdk + '\n' + old_sdk):
            self.assertEqual(read(manifest, output), CURRENT)
        for invalid in ('', old_sdk + '\n' + old_sdk.replace('#1', '#2'),
                        new_sdk + '\n' + old_sdk.replace(CURRENT.signer, 'ff' * 32)):
            with self.assertRaises(RuntimeError):
                read(manifest, invalid)
        with self.assertRaises(RuntimeError):
            read(manifest.replace('io.easylinklabs', 'com.example'), old_sdk)

    def test_installed_package_must_match(self):
        with patch.object(probe, 'shell', side_effect=[
            'versionCode=18 minSdk=24 targetSdk=35\nversionName=0.8.2',
            'package:io.easylinklabs.easylink uid:10123',
            'versionCode=17 minSdk=24 targetSdk=35\nversionName=0.8.2',
        ]):
            self.assertEqual(probe.installed_uid(CURRENT), '10123')
            with self.assertRaises(RuntimeError):
                probe.installed_uid(CURRENT)

    def simulate_upgrade(self, uid='123', alias='unchanged', pin='same', output='absent'):
        install = Mock(return_value=b'Success')
        reception = Mock()
        with patch.multiple(
            probe, installed_uid=Mock(side_effect=['123', uid]),
            display_alias=Mock(side_effect=['unchanged', alias]), shell=Mock(return_value=output),
            adb=install, start_activity=Mock(), find=Mock(), check_guide_hidden=Mock(),
            check_permissions=Mock(), set_reception=reception, receive_code=lambda: (0, pin),
            passed=Mock(),
        ):
            probe.upgrade((PREVIOUS, CURRENT), 'same')
        install.assert_called_once_with('install', '-r', CURRENT.path, timeout=150)
        self.assertEqual(reception.call_args_list, [call(True), call(False)])

    def test_update_fails_if_state_lost_or_export_exists(self):
        self.simulate_upgrade()
        for change in (dict(uid='456'), dict(alias='changed'), dict(pin='new'), dict(output='')):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                self.simulate_upgrade(**change)


if __name__ == '__main__':
    unittest.main()
