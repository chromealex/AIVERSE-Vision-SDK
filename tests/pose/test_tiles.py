from unittest import TestCase

from tile_review import origins, same, counts

class TileChecks(TestCase):
    def test_coverage(self):
        for length,side in [(1280,512),(720,512),(854,342),(480,342),(355,355)]:
            positions=origins(length,side)
            self.assertEqual(positions[0],0)
            self.assertEqual(positions[-1]+side,length)
            self.assertTrue(all(0<b-a<=.8*side+1 for a,b in zip(positions,positions[1:])))
    def test_duplicate(self):
        p={5:(40,20),6:(60,20),11:(44,50),12:(56,50)}
        q={i:(x+3,y+1) for i,(x,y) in p.items()}
        self.assertTrue(same(p,q))
        self.assertTrue(same(q,p))
    def test_separate(self):
        p={5:(40,20),6:(60,20),11:(44,50),12:(56,50)}
        q={i:(x+26,y) for i,(x,y) in p.items()}
        self.assertFalse(same(p,q))
        self.assertEqual(counts([p,q],[[20,0,65,70],[66,0,99,70]]),2)
        self.assertEqual(counts([p,p],[[20,0,65,70]]),1)
