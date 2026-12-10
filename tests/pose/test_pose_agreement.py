from unittest import TestCase
from test_small_poses import body
from tile_review import recover_small


def complete(dx=0):
    return body(dx) | {7: (18+dx,16), 8: (30+dx,16),
                                   9: (17+dx,22), 10: (31+dx,22)}


class WeakAgreementTests(TestCase):
    def test_partial_pose_selects_one_complete_observation(self):
        full = complete()
        partial = {j:p for j,p in complete(1).items() if j not in {13,15,16}}
        pair = [(0,.19,partial),(1,.16,full)]
        for order in (pair,pair[::-1]):
            result = recover_small([],order,320)
            self.assertEqual(len(result),1)
            self.assertIs(result[0],full)
        self.assertEqual(recover_small([partial],pair,320),[partial])

    def test_require_two_distinct_crops_and_nine_joints(self):
        base = complete()
        a = (0,.18,base)
        for other in [(0,.18,base),(1,.149,base),(1,.18,body()),(1,.17,complete(35))]:
            self.assertEqual(recover_small([], [a,other],320),[])
        partial = {j:p for j,p in base.items() if j!=15}
        self.assertEqual(recover_small([],[(0,.18,partial),(1,.18,partial)],320),[])

    def test_reversed_torso_is_not_independent_support(self):
        # A symmetric cart wheel produced two high-detail but left/right
        # inconsistent poses in the shop clip.
        a = complete()
        for i,j in ((5,6),(11,12)):
            b = a.copy()
            b[i],b[j] = a[j],a[i]
            self.assertEqual(recover_small([],[(0,.16,a),(1,.25,b)],320),[])
            b[i] = b[j]
            self.assertEqual(recover_small([],[(0,.16,a),(1,.25,b)],320),[])

    def test_tiny_quantized_skeletons_do_not_prove_agreement(self):
        tiny = {i: (x, y//2) for i,(x,y) in complete().items()}
        self.assertEqual(recover_small([], [(0,.18,tiny),(1,.19,tiny)],320),[])
        # The pre-existing path for stronger evidence stays available.
        self.assertEqual(recover_small([], [(0,.30,tiny),(1,.27,tiny)],320),[tiny])
