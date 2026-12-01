import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from score_context import chances

class ScoreContext(unittest.TestCase):
    def outcome(self,score,sets_and_games=(0,0,0,0),tb=False,server=1,event='australian_open'):
        row=dict(server_score=str(score[0]),returner_score=str(score[1]),is_tiebreak=str(int(tb)))
        return chances(row,'w',event,server,sets_and_games)

    def test_receiver_can_break_to_win_match(self):
        self.assertEqual(self.outcome((2,3),(0,1,4,5)),('R','R','R'))
        self.assertEqual(self.outcome((3,3),(0,1,4,5)),('','',''))

    def test_deciding_tiebreak_uses_ten(self):
        self.assertEqual(self.outcome((6,5),(1,1,6,6),True),('','',''))
        self.assertEqual(self.outcome((9,8),(1,1,6,6),True),('S','S','S'))

    def test_player_two_serving_and_extended_set(self):
        self.assertEqual(self.outcome((3,1),(0,1,6,7),server=2,event='roland_garros'),('S','S','S'))
        self.assertEqual(self.outcome((3,1),(0,0,5,5),server=2),('S','',''))
