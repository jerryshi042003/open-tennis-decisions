import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from chart import selected, target_lane
from notation import annotate_geometry, parse_point

class ChartExamples(unittest.TestCase):
    def test_incoming_short_return_and_drop_reply(self):
        shots,_=parse_point('4b37y1r3n#',1)
        annotate_geometry(shots,2,'deuce')
        rows=list(selected(shots))
        self.assertEqual(rows[0][3],['drop','short_return'])
        self.assertEqual(rows[1][3],['drop_reply'])
        self.assertEqual(rows[1][1]['direction_ours'],'down-the-line')
        self.assertEqual(rows[1][1]['outcome'],'forced-error')

    def test_approach_side_and_handedness(self):
        shots,_=parse_point('6f17b+2f3*',2)
        annotate_geometry(shots,1,'ad')
        self.assertEqual(list(selected(shots))[0][3],['approach','short_return','short_return_approach'])
        self.assertEqual(list(selected(shots))[1][3],['approach_reply'])
        self.assertEqual(target_lane('1','L'),'backhand side')
        self.assertEqual(target_lane('3','R'),'backhand side')
        self.assertEqual(target_lane('3',''),'unknown')
        self.assertEqual(target_lane('2',''),'middle')

    def test_drop_winner_has_no_response(self):
        shots,_=parse_point('6f28y3*',1)
        annotate_geometry(shots,1,'ad')
        self.assertEqual([r[3] for r in selected(shots)],[['drop']])

    def test_depth_on_groundstroke_does_not_establish_short_return(self):
        shots,_=parse_point('4f29b37s+2',1)
        annotate_geometry(shots,1,'deuce')
        self.assertEqual(shots[2]['depth_code_undocumented'],'7')
        self.assertEqual(list(selected(shots))[0][3],['approach'])
