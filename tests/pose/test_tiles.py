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

    def test_mirror_support_is_one_to_one(self):
        from tile_review import corroborates
        p={5:(0,0),6:(1,0),7:(10,20),11:(0,50),12:(15,50)}
        q={6:(0,0),8:(10,20),12:(0,50),11:(15,50)}
        self.assertFalse(corroborates(.6,p,[(.6,q,[])]))
        q[5]=(1,0)
        self.assertTrue(corroborates(.48,p,[(.6,q,[])]))
        self.assertFalse(corroborates(.48,p,[(.47,q,[])]))
        self.assertFalse(corroborates(.39,p,[(.9,q,[])]))
        self.assertFalse(corroborates(.6,p,[(.6,{i:(x+20,y) for i,(x,y) in q.items()},[])]))

    def test_nested_fragment(self):
        from tile_review import nested
        full={5:(10,10),6:(50,10),11:(20,90),12:(40,90)}
        small={5:(20,10),6:(30,10),11:(20,35),12:(30,35)}
        self.assertTrue(nested(small,full))
        self.assertFalse(nested(full,small))
        self.assertFalse(nested({i:(x+80,y) for i,(x,y) in small.items()},full))

    def test_recheck_only_rejected_candidates_and_preserve_base(self):
        from unittest.mock import patch
        from PIL import Image
        import tile_review as model
        image=Image.new('RGB',(320,320))
        pose={5:(28,25),6:(38,25),7:(22,37),11:(29,50),12:(37,50)}
        q=(.48,pose,[])
        with patch.object(model,'estimate',create=True,side_effect=[[q],[(.62,pose,[])]]) as est, \
             patch.object(model,'supported',create=True,return_value=False):
            out,_=model.expanded(image,[],1,mirror_check=True)
            self.assertEqual(out,[pose])
            self.assertEqual(est.call_count,2)
            self.assertTrue(est.call_args.args[1])
        for enabled, accepted in [(False,False),(True,True)]:
            with patch.object(model,'estimate',create=True,return_value=[q]) as est, \
                 patch.object(model,'supported',create=True,return_value=accepted):
                base=[pose]
                out,_=model.expanded(image,base,1,mirror_check=enabled)
                self.assertEqual(out,[pose])
                self.assertEqual(base,[pose])
                est.assert_called_once()
