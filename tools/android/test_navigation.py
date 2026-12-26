"""Offline fixtures for system pickers and the two supported Android layouts."""
import unittest
from unittest.mock import call, patch

import probe


class Navigation(unittest.TestCase):
    def test_only_the_resumed_system_picker_matches(self):
        documents = 'com.google.android.documentsui/com.android.documentsui.picker.PickActivity'
        photo = 'com.google.android.providers.media.module/com.android.providers.media.photopicker.PhotoPickerActivity'
        for component, expected in [
            (documents, 'DocumentsUI picker'),
            ('com.android.documentsui/.picker.PickActivity', 'DocumentsUI picker'),
            (photo, 'Photo Picker'),
            ('com.android.documentsui/.files.FilesActivity', None),
            ('com.example/.photopicker.PhotoPickerActivity', None),
            (probe.PACKAGE + '/.MainActivity', None),
        ]:
            dump = (f'ActivityRecord{{abc u0 {photo} t3}}\n'
                    f'mLastPausedActivity: ActivityRecord{{def u0 {documents} t4}}\n'
                    f'topResumedActivity=ActivityRecord{{ghi u0 {component} t5}}')
            with self.subTest(component=component), patch.object(probe, 'shell', return_value=dump):
                self.assertEqual(probe.resumed_media_picker(), expected)

    def check_tab(self, labels, taps):
        screens = [[{'package': probe.PACKAGE, 'content-desc': text}] for text in labels]
        screens[0][:0] = [{'package': 'other', 'text': '摄像头'},
                          {'package': probe.PACKAGE, 'text': '音视频预览'},
                          {'package': probe.PACKAGE, 'text': '摄像头', 'enabled': 'false'}]
        with patch.object(probe, 'nodes', side_effect=screens), \
             patch.object(probe, 'tap') as tap, patch.object(probe, 'passed'), \
             patch.object(probe, 'check_permissions') as permissions:
            probe.open_media_tab()
        self.assertEqual(tap.call_args_list, [
            call({'package': probe.PACKAGE, 'content-desc': text}) for text in taps])
        self.assertEqual(permissions.call_count, int(labels[0] == '音视频'))

    def test_unified_sources_before_pairing(self):
        title = '选择共享内容'
        ready = '点击电脑或扫码请求共享'
        empty = '请至少选择一项'
        for prefix in ('', title + '\n'):
            with self.subTest(merged=bool(prefix)):
                self.check_tab(['音视频', prefix + ready if prefix else title, '麦克风',
                                prefix + empty, '摄像头', prefix + ready, '附近电脑', '扫码连接'],
                               ['音视频', '麦克风', '摄像头'])

    def test_previous_release_still_opens_camera(self):
        self.check_tab(['摄像头', '附近电脑', '扫码连接'], ['摄像头'])


if __name__ == '__main__':
    unittest.main()
