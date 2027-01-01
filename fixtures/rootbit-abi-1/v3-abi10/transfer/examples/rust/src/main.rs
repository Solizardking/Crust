fn main() {
    if let Err(err) = rootbit_abi_1_v3_transfer_example::check_vectors() {
        eprintln!("{err}");
        std::process::exit(1);
    }
    println!("rootbit-abi-1 v3-abi10 transfer vectors match");
}
