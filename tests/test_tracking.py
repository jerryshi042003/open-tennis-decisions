import sys
import unittest
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from linkage import same_player, score_pair, chart_for_point
from tracking import eligible_bounce, landmarks, depth_band, lane

class LinkageTests(unittest.TestCase):
    def test_partial_names_require_initial_and_surname(self):
        self.assertTrue(same_player('J. DEL POTRO','Juan Martin Del Potro'))
        self.assertFalse(same_player('V. Williams','Serena Williams'))
        self.assertFalse(same_player('Williams','Venus Williams'))
    def test_score_and_point_links(self):
        self.assertEqual(score_pair('5','4',False),'AD-40')
        self.assertEqual(score_pair('5','4',True),'5-4')
        source=dict(set_num='1',game_num='2',point_num='8',serve_num='2',server_id='B',point_winner_id='A',server_score='4',returner_score='4',is_tiebreak='0')
        index={(1,2,8,2):(16,2,1,'40-40','5f29b3d@')}
        audit=Counter();args=(index,{'A':1,'B':2},source)
        self.assertEqual(chart_for_point(*args,{1,2,3},audit)[0],16)
        self.assertIsNone(chart_for_point(*args,{1,2},audit))
        source['point_winner_id']='B'
        self.assertIsNone(chart_for_point(*args,{1,2,3},audit))
    def test_geometry_and_prebounce_apex(self):
        self.assertFalse(eligible_bounce((-4,2,.03),1))
        self.assertTrue(eligible_bounce((-4,2,.03),-1))
        self.assertEqual(depth_band(6.40),'short');self.assertEqual(depth_band(10),'deep')
        self.assertEqual(lane(1.8),'receiver-right')
        items=[('hit',(-8,2,1)),('peak',(-3,1,2)),('bounce',(8,0,.03)),('peak',(10,0,1.3))]
        self.assertEqual(landmarks(items)['peak'],(-3,1,2))
