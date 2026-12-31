import copy, unittest, itertools
from evidence import evaluate, digest, Refusal, MAX_U64

G, B = 'a'*64, 'b'*64
S = {'genesis':G,'epoch':5,'validators':[{'index':i,'identity':f'{i:064x}','weight':w} for i,w in enumerate([20,20,20,20,20])]}
def candidate(s=S, kind='abstract_80', ids=(0,1,2,3)):
    return {'genesis':G,'epoch':5,'slot':30,'block':B,'kind':kind,'indices':list(ids),'snapshot_sha256':digest(s)}
def check(s=S,c=None,**kwargs):
    opts=dict(expected_snapshot_sha256=digest(s),expected_genesis=G,expected_epoch=5,expected_slot=30,expected_block=B)
    opts.update(kwargs)
    return evaluate(s,c or candidate(s),**opts)
class Tests(unittest.TestCase):
    def test_thresholds(self):
        for kind,threshold in [('abstract_80',4),('abstract_60',3)]:
            for size in range(1,6):
                self.assertEqual(check(c=candidate(kind=kind,ids=range(size)))['arithmetic_threshold_met'],size>=threshold)
    def test_never_authenticates(self):
        result=check()
        for key in ['cryptographic_signatures_verified','stake_authenticated','finality_verified','voting_authorized']:
            self.assertIs(result[key],False)
    def test_bad_candidate(self):
        for field,value in [('indices',[0,0,1,2]),('indices',[1,0,2]),('indices',[0,9]),('indices',[False]),('indices',[]),('kind','finalized'),('slot',True),('slot',31),('epoch',6),('genesis','c'*64),('block','c'*64),('snapshot_sha256','d'*64)]:
            with self.subTest(field=field,value=value):
                c=candidate(); c[field]=value
                with self.assertRaises(Refusal): check(c=c)
    def test_mutated_snapshot(self):
        for mutate in [lambda s:s['validators'][1].update(index=0),lambda s:s['validators'][1].update(identity=s['validators'][0]['identity']),lambda s:s['validators'][1].update(weight=0),lambda s:s['validators'][1].update(weight=MAX_U64),lambda s:s['validators'][1].update(weight=True)]:
            s=copy.deepcopy(S); mutate(s)
            with self.assertRaises(Refusal): check(s)
        s=copy.deepcopy(S); s['validators'][0]['weight']+=1
        with self.assertRaises(Refusal): check(s,expected_snapshot_sha256=digest(S))
    def test_unknown_fields(self):
        c=candidate(); c['verified']=True
        with self.assertRaises(Refusal):check(c=c)
    def test_weighted_overlap_exhaustive(self):
        # All 4 membership categories for every configuration of four weights 0..3.
        n=0
        for ws in itertools.product(range(4),repeat=4):
            T=sum(ws)
            for flags in itertools.product(range(4),repeat=4):
                A=sum(w for w,f in zip(ws,flags) if f&1); D=sum(w for w,f in zip(ws,flags) if f&2); O=sum(w for w,f in zip(ws,flags) if f==3)
                self.assertLessEqual(A+D,T+O)
                if 5*A>=4*T and 5*D>=4*T:self.assertGreaterEqual(5*O,3*T)
                if 5*A>=4*T and 5*D>=3*T:self.assertGreaterEqual(5*O,2*T)
                if 5*A>=3*T and 5*D>=3*T:self.assertGreaterEqual(5*O,T)
                if 3*A>2*T and 3*D>2*T:self.assertGreater(3*O,T)
                n+=1
        self.assertEqual(n,65536)
if __name__=='__main__': unittest.main(verbosity=2)
