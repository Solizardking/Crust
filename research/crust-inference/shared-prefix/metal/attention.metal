#include <metal_stdlib>
using namespace metal;
struct Shape { uint prefix, suffix, agents; };
constant uint D=64;
// One thread per sequence, up to 16. All threads cooperatively stage each
// prefix K/V row once per group; each sequence owns its output and softmax.
kernel void shared_attention(device const float *q [[buffer(0)]],
    device const float *k [[buffer(1)]], device const float *v [[buffer(2)]],
    device const float *ks [[buffer(3)]], device const float *vs [[buffer(4)]],
    device float *out [[buffer(5)]], constant Shape &shape [[buffer(6)]],
    uint lane [[thread_index_in_threadgroup]], uint3 groupSize [[threads_per_threadgroup]]) {
    threadgroup float tk[64], tv[64];
    float accum[64]; for (uint j=0;j<D;j++) accum[j]=0;
    float maximum=-INFINITY, sum=0;
    for (uint i=0;i<shape.prefix;i++) {
        for (uint j=lane;j<D;j+=groupSize.x) { tk[j]=k[i*D+j]; tv[j]=v[i*D+j]; }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        float score=0; for (uint j=0;j<D;j++) score+=q[lane*D+j]*tk[j];
        score*=0.125f;
        float next=max(maximum,score), old=exp(maximum-next), w=exp(score-next);
        sum=sum*old+w;
        for (uint j=0;j<D;j++) accum[j]=accum[j]*old+w*tv[j];
        maximum=next;
        threadgroup_barrier(mem_flags::mem_threadgroup);
    }
    for(uint i=0;i<shape.suffix;i++) {
        uint offset=(lane*shape.suffix+i)*D;
        float score=0; for(uint j=0;j<D;j++) score+=q[lane*D+j]*ks[offset+j];
        score*=0.125f;
        float next=max(maximum,score), old=exp(maximum-next), w=exp(score-next);
        sum=sum*old+w;
        for(uint j=0;j<D;j++) accum[j]=accum[j]*old+w*vs[offset+j];
        maximum=next;
    }
    for(uint j=0;j<D;j++) out[lane*D+j]=accum[j]/sum;
}
// Independent GPU baseline: each sequence traverses the same prefix on its
// own; no explicit cross-sequence threadgroup sharing. Same online softmax.
kernel void independent_attention(device const float *q [[buffer(0)]],
    device const float *k [[buffer(1)]], device const float *v [[buffer(2)]],
    device const float *ks [[buffer(3)]], device const float *vs [[buffer(4)]],
    device float *out [[buffer(5)]], constant Shape &shape [[buffer(6)]],
    uint lane [[thread_position_in_grid]]) {
    if(lane>=shape.agents) return;
    float accum[64]; for(uint j=0;j<D;j++) accum[j]=0;
    float maximum=-INFINITY,sum=0;
    for(uint i=0;i<shape.prefix+shape.suffix;i++) {
        bool pre=i<shape.prefix;
        uint offset=pre?i*D:(lane*shape.suffix+i-shape.prefix)*D;
        float score=0;
        for(uint j=0;j<D;j++) score+=q[lane*D+j]*(pre?k[offset+j]:ks[offset+j]);
        score*=0.125f;
        float next=max(maximum,score),old=exp(maximum-next),w=exp(score-next);
        sum=sum*old+w;
        for(uint j=0;j<D;j++) accum[j]=accum[j]*old+w*(pre?v[offset+j]:vs[offset+j]);
        maximum=next;
    }
    for(uint j=0;j<D;j++) out[lane*D+j]=accum[j]/sum;
}
