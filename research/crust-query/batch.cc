// Experimental host adapter: one native call per array. Crust performs arithmetic.
using u64=unsigned long long;
extern "C" int crust_checked_add(u64,u64,u64*);
extern "C" int cq_sum(const u64* values,u64 count,u64* result) {
    u64 sum=0;
    for (u64 i=0;i<count;++i) {
        if (crust_checked_add(sum,values[i],&sum) || sum >= (1ULL<<53)) return 1;
    }
    *result=sum;
    return 0;
}
