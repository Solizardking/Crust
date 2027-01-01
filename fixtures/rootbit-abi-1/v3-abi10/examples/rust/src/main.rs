fn main() {
    let checks = [
        ("transfer vectors", rootbit_abi_1_v3_abi10_example::check_transfer_vectors()),
        ("vault vectors", rootbit_abi_1_v3_abi10_example::check_vault_vectors()),
        ("boundaries", rootbit_abi_1_v3_abi10_example::check_boundaries()),
    ];
    for (label, result) in checks {
        if let Err(err) = result {
            eprintln!("{label}: {err}");
            std::process::exit(1);
        }
    }
    println!("rootbit-abi-1 v3-abi10 transfer + vault vectors and boundaries match");
}
