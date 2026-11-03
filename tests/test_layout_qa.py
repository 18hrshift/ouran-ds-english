import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from layout_qa_report import group_risk_row, risk_reasons

class LayoutChecks(unittest.TestCase):
    def test_four_line_dialogue_fits_but_five_lines_are_flagged(self):
        pointer = {'Original Text': 'Dialogue.', 'New Text': 'One\nTwo\nThree\nFour', 'Type': 'Dialog'}
        self.assertIsNone(group_risk_row('test', [pointer], [0]))
        pointer['New Text'] += '\nFive'
        self.assertIn('display-too-many-lines:5>4', group_risk_row('test', [pointer], [0])['reasons'])

    def test_lowercase_join_is_reported(self):
        pts = [{'Original Text':'クラブの', 'New Text':'club', 'Type':'Dialog'},
               {'Original Text':'ため。', 'New Text':'for students.', 'Type':'Dialog'}]
        self.assertIn('possible-missing-space', group_risk_row('test', pts, [0, 1])['reasons'])

    def test_ordinary_dialogue_is_not_model_commentary(self):
        p = {'Original Text':'楽しそう。', 'New Text':'It looks like fun.', 'Type':'Dialog'}
        self.assertNotIn('model-explanation', risk_reasons(p)[-1])

    def test_observed_bad_names_are_reported(self):
        for name in ('Mirror Night-senpai', 'Kan-senpai', 'Kazuya', 'Morino-senpai'):
            p = {'Original Text':'先輩。', 'New Text':name, 'Type':'Dialog'}
            self.assertIn('name/term-risk', risk_reasons(p)[-1])

if __name__ == '__main__':
    unittest.main()
