import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from group_review import build_groups, split_into_boxes

class DisplayBoundaryTests(unittest.TestCase):
    def test_control_command_ends_unpunctuated_display(self):
        pointers = [
            {'Type': 'Dialog', 'Original Text': '良かったとき、'},
            {'Type': 22272, 'Original Text': 'bg01'},
            {'Type': 'Dialog', 'Original Text': '悪かったとき。'},
        ]
        self.assertEqual(build_groups(pointers), [[0], [2]])

    def test_contiguous_fragments_still_join(self):
        pointers = [
            {'Type': 'Dialog', 'Original Text': '長い文章の'},
            {'Type': 'Dialog', 'Original Text': '続きです。'},
        ]
        self.assertEqual(build_groups(pointers), [[0, 1]])
        self.assertEqual(split_into_boxes('A complete sentence.', 2), ['A complete sentence.', ''])

    def test_speaker_ends_group(self):
        pointers = [
            {'Type': 'Dialog', 'Original Text': 'そうですね、'},
            {'Type': 'Speaker', 'Original Text': 'ハルヒ'},
            {'Type': 'Dialog', 'Original Text': 'はい。'},
        ]
        self.assertEqual(build_groups(pointers), [[0], [1], [2]])

if __name__ == '__main__':
    unittest.main()
