/* Six ABI-level argument permutations of the pinned checked-debit operation. */
typedef unsigned long long u64;
typedef unsigned int u32;

#define RESULT(balance, amount, expected) \
    ((balance >= amount) && ((balance - amount) == expected))

__attribute__((visibility("default"), used))
u32 checked_debit_bae(u64 balance, u64 amount, u64 expected) {
    if (balance < amount) return 0;
    volatile u64 debited = balance - amount;
    return debited == expected;
}
__attribute__((visibility("default"), used))
u32 checked_debit_bea(u64 balance, u64 expected, u64 amount) {
    if (balance < amount) return 0;
    volatile u64 debited = balance - amount;
    return debited == expected;
}
__attribute__((visibility("default"), used))
u32 checked_debit_abe(u64 amount, u64 balance, u64 expected) {
    if (balance < amount) return 0;
    volatile u64 debited = balance - amount;
    return debited == expected;
}
__attribute__((visibility("default"), used))
u32 checked_debit_aeb(u64 amount, u64 expected, u64 balance) {
    if (balance < amount) return 0;
    volatile u64 debited = balance - amount;
    return debited == expected;
}
__attribute__((visibility("default"), used))
u32 checked_debit_eba(u64 expected, u64 balance, u64 amount) {
    if (balance < amount) return 0;
    volatile u64 debited = balance - amount;
    return debited == expected;
}
__attribute__((visibility("default"), used))
u32 checked_debit_eab(u64 expected, u64 amount, u64 balance) {
    if (balance < amount) return 0;
    volatile u64 debited = balance - amount;
    return debited == expected;
}
