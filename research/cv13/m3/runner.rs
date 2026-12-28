// Fixed local arithmetic observation adapter; no message or transaction execution.
fn main() {
    let args: Vec<u64> = std::env::args().skip(1).map(|v| v.parse().expect("u64")).collect();
    let [a,b,c,amount,fee] = args.as_slice() else { panic!("fixture width") };
    println!("{} {} {}", debit_with_fee(*a,*amount,*fee).expect("fixture debit"), credit(*b,*amount).expect("fixture credit"), c);
}
