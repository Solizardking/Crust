import json
import unittest
from verify.proof_passport import attach_pq_commitment,digest,make_passport

class PassportTest(unittest.TestCase):
    def fixture(self):
        source,elf=b'fictional source',b'fictional artifact'
        row={'schema':'crust/program-proof/v1','source_sha256':digest(source),'elf_sha256':digest(elf),'elf_bytes':len(elf),'bytes':{'status':'proved'},'rules':[{'status':'proved'},{'status':'unknown'}],'toolchain':{'z3':'fictional'},'limits':['fictional example'],'network':'devnet'}
        return source,elf,json.dumps(row).encode()
    def test_metadata_does_not_claim_proof(self):
        args=self.fixture(); v=make_passport(*args)
        self.assertEqual(v['recorded_rule_statuses'],['proved','unknown'])
        self.assertEqual(v['independent_replay'],'not_run')
        self.assertFalse(v['proof_verified_by_passport'])
        self.assertEqual(v,make_passport(*args))
    def test_identity_mismatch(self):
        source,elf,receipt=self.fixture()
        with self.assertRaises(ValueError): make_passport(source,elf+b'x',receipt)
        with self.assertRaises(ValueError): make_passport(source+b'x',elf,receipt)
    def test_missing_receipt(self):
        with self.assertRaises(ValueError): make_passport(b'',b'',b'{}')

    def test_optional_public_commitment_metadata(self):
        passport=make_passport(*self.fixture())
        observation={'network':'local','program_id':'1'*32,'wallet':'2'*32,
                     'commitment_root_hex':'ab'*32,'reference_commit':'cd'*20}
        result=attach_pq_commitment(passport,observation)
        evidence=result.pop('pq_commitment_evidence')
        self.assertEqual(result,passport)
        self.assertEqual(evidence['observation_status'],'caller_supplied_unverified')
        self.assertEqual(evidence['commitment_root_hex'],observation['commitment_root_hex'])
        for field in ('registry_conformance_verified','key_possession_verified','passport_authenticated','vote_authorization'):
            self.assertFalse(evidence[field])
        self.assertNotIn('pq_commitment_evidence',passport)
    def test_commitment_metadata_format(self):
        passport=make_passport(*self.fixture())
        observation={'network':'local','program_id':'1'*32,'wallet':'2'*32,
                     'commitment_root_hex':'ab'*32,'reference_commit':'cd'*20}
        with self.assertRaises(ValueError):
            attach_pq_commitment(passport,{**observation,'network':'unsupported'})
        with self.assertRaises(ValueError):
            attach_pq_commitment(passport,{**observation,'commitment_root_hex':'ab'})
        with self.assertRaises(ValueError):
            attach_pq_commitment(passport,{'network':'local'})

if __name__=='__main__':unittest.main()
