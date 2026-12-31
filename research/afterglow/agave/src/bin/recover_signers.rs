//! Which registered BLS keys signed a base-2 Votor certificate?
//!
//! A certificate names its signers only by rank in one epoch's stake order.
//! That order is gone from a public RPC once the epoch is over. The signature
//! still pins the signers: the aggregate verifies for the real signer set and,
//! unless BLS is broken, for no other set of keys whose possession was proven.
//!
//! e(pk_1 + ... + pk_k, H(m)) = e(g1, sig). With t_i = e(pk_i, H(m)) this is a
//! subset-product problem, solved here by meet in the middle, up to 40 keys.
//! A solution identifies signers. It says nothing about their stake or rank.
use blst::*;
use std::collections::HashMap;

const DST: &[u8] = b"BLS_SIG_BLS12381G2_XMD:SHA-256_SSWU_RO_POP_";

fn gt(p: &blst_p1_affine, q: &blst_p2_affine) -> blst_fp12 {
    blst_fp12::miller_loop(q, p).final_exp()
}
fn mul(a: &blst_fp12, b: &blst_fp12) -> blst_fp12 {
    let mut r = blst_fp12::default();
    unsafe { blst_fp12_mul(&mut r, a, b) };
    r
}
fn inv(a: &blst_fp12) -> blst_fp12 {
    // Values here are in the cyclotomic subgroup, where conjugation inverts.
    let mut r = *a;
    unsafe { blst_fp12_conjugate(&mut r) };
    r
}
/// All subset products, indexed by mask.
fn products(t: &[blst_fp12]) -> Vec<blst_fp12> {
    let mut v = vec![blst_fp12::default(); 1 << t.len()];
    for mask in 1usize..v.len() {
        let low = mask.trailing_zeros() as usize;
        v[mask] = mul(&v[mask & (mask - 1)], &t[low]);
    }
    v
}

struct Found { mask: usize }

/// `keys` are compressed G1 points, `sig` an uncompressed G2 point.
fn recover(keys: &[Vec<u8>], sig_bytes: &[u8], payload: &[u8]) -> Vec<Found> {
    assert!(!keys.is_empty() && keys.len() <= 40);
    let mut h = blst_p2::default();
    let mut ha = blst_p2_affine::default();
    let mut sig = blst_p2_affine::default();
    let points: Vec<blst_p1_affine> = unsafe {
        blst_hash_to_g2(&mut h, payload.as_ptr(), payload.len(), DST.as_ptr(), DST.len(), std::ptr::null(), 0);
        blst_p2_to_affine(&mut ha, &h);
        assert_eq!(sig_bytes.len(), 192);
        assert_eq!(blst_p2_deserialize(&mut sig, sig_bytes.as_ptr()), BLST_ERROR::BLST_SUCCESS);
        assert!(blst_p2_affine_in_g2(&sig) && !blst_p2_affine_is_inf(&sig));
        keys.iter().map(|k| {
            assert_eq!(k.len(), 48);
            let mut p = blst_p1_affine::default();
            assert_eq!(blst_p1_uncompress(&mut p, k.as_ptr()), BLST_ERROR::BLST_SUCCESS);
            assert!(blst_p1_affine_in_g1(&p) && !blst_p1_affine_is_inf(&p));
            p
        }).collect()
    };
    let g1 = unsafe { *blst_p1_affine_generator() };
    let target = gt(&g1, &sig);
    let t: Vec<blst_fp12> = points.iter().map(|p| gt(p, &ha)).collect();
    let (left, right) = t.split_at(t.len() / 2);
    let table: HashMap<Vec<u8>, usize> = products(left).iter().enumerate()
        .map(|(m, v)| (v.to_bendian().to_vec(), m)).collect();
    products(right).iter().enumerate().filter_map(|(rm, v)| {
        table.get(&mul(&target, &inv(v)).to_bendian().to_vec())
            .map(|lm| Found { mask: lm | (rm << left.len()) })
    }).collect()
}

fn payload(account: &[u8], shred: u16) -> Vec<u8> {
    let mut p = vec![6u8];
    p.extend_from_slice(&account[..40]);
    p.extend_from_slice(&shred.to_le_bytes());
    p
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let input: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&args[1]).unwrap()).unwrap();
    let account = hex::decode(input["account_hex"].as_str().unwrap()).unwrap();
    let signers = input["signer_count"].as_u64().unwrap() as u32;
    let names: Vec<&str> = input["keys"].as_array().unwrap().iter().map(|k| k["vote"].as_str().unwrap()).collect();
    let keys: Vec<Vec<u8>> = input["keys"].as_array().unwrap().iter().map(|k| hex::decode(k["bls"].as_str().unwrap()).unwrap()).collect();
    let versions: Vec<u16> = match args.get(2).map(String::as_str) {
        Some("--sweep") => (args[3].parse().unwrap()..=args[4].parse().unwrap()).collect(),
        _ => vec![input["shred_version"].as_u64().unwrap() as u16],
    };
    let tried = versions.len();
    let found: Vec<_> = versions.into_iter().flat_map(|v| recover(&keys, &account[40..232], &payload(&account, v)).into_iter().map(move |f| (v, f)))
        .map(|(v, f)| serde_json::json!({
            "shred_version": v, "count": f.mask.count_ones(), "count_matches_bitmap": f.mask.count_ones() == signers,
            "vote_accounts": (0..keys.len()).filter(|i| f.mask >> i & 1 == 1).map(|i| names[i]).collect::<Vec<_>>(),
        })).collect();
    println!("{}", serde_json::to_string_pretty(&serde_json::json!({
        "candidates": keys.len(), "shred_versions_tried": tried, "solutions": found,
    })).unwrap());
}

#[cfg(test)]
mod tests {
    use super::*;
    use solana_bls_signatures::{Keypair, Signature, SignatureProjective};

    /// Fictional keys, derived from public constant seeds. Never a validator's.
    fn planted(n: u8, signers: &[usize], msg: &[u8]) -> (Vec<Vec<u8>>, Vec<u8>) {
        let kp: Vec<Keypair> = (0..n).map(|i| Keypair::derive(&[i; 32]).unwrap()).collect();
        let mut agg = SignatureProjective::identity();
        for &i in signers { agg.aggregate_with(std::iter::once(&kp[i].sign(msg))).unwrap(); }
        let keys = kp.iter().map(|k| {
            let c: solana_bls_signatures::PubkeyCompressed = (*k.public).try_into().unwrap();
            c.0.to_vec()
        }).collect();
        (keys, Signature::from(agg).0.to_vec())
    }

    #[test]
    fn finds_exactly_the_planted_signers() {
        let msg = payload(&[7u8; 40], 1234);
        for signers in [vec![0usize, 3, 4, 9, 10, 13], vec![13], (0..14).collect()] {
            let (keys, sig) = planted(14, &signers, &msg);
            let f = recover(&keys, &sig, &msg);
            assert_eq!(f.len(), 1);
            assert_eq!(f[0].mask, signers.iter().map(|i| 1usize << i).sum::<usize>());
        }
    }

    #[test]
    fn wrong_message_or_missing_key_finds_nothing() {
        let msg = payload(&[7u8; 40], 1234);
        let (keys, sig) = planted(14, &[0, 3, 4, 9, 10, 13], &msg);
        assert!(recover(&keys, &sig, &payload(&[7u8; 40], 1235)).is_empty());
        assert!(recover(&keys[..13], &sig, &msg).is_empty());
    }
}
