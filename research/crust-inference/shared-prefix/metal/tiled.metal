// SPDX-License-Identifier: Apache-2.0
// One 32-lane SIMD group owns one query. Each lane keeps two output columns.
constant uint tileRows = 16;

inline void accumulate_row(float2 query, float2 key, float2 value,
                           thread float &peak, thread float &total,
                           thread float2 &weighted) {
    float score = simd_sum(dot(query, key)) * 0.125f;
    float next = max(peak, score);
    float rescale = exp(peak - next);
    float weight = exp(score - next);
    total = total * rescale + weight;
    weighted = weighted * rescale + value * weight;
    peak = next;
}

kernel void tiled_attention(device const float2 *q [[buffer(0)]],
    device const float2 *k [[buffer(1)]], device const float2 *v [[buffer(2)]],
    device const float2 *ks [[buffer(3)]], device const float2 *vs [[buffer(4)]],
    device float2 *out [[buffer(5)]], constant Shape &shape [[buffer(6)]],
    uint tid [[thread_index_in_threadgroup]], uint3 size [[threads_per_threadgroup]],
    uint agent [[simdgroup_index_in_threadgroup]], uint lane [[thread_index_in_simdgroup]]) {
    constexpr uint pairs = 32;
    threadgroup float2 keys[tileRows * pairs], values[tileRows * pairs];
    uint column = agent * pairs + lane;
    float2 query = q[column], weighted = float2(0);
    float peak = -INFINITY, total = 0;
    for (uint base = 0; base < shape.prefix; base += tileRows) {
        uint rows = min(tileRows, shape.prefix - base);
        for (uint j = tid; j < rows * pairs; j += size.x) {
            keys[j] = k[base * pairs + j];
            values[j] = v[base * pairs + j];
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        for (uint row = 0; row < rows; ++row) {
            uint index = row * pairs + lane;
            accumulate_row(query, keys[index], values[index], peak, total, weighted);
        }
        // Even lanes that loaded nothing must finish reading before reuse.
        threadgroup_barrier(mem_flags::mem_threadgroup);
    }
    for (uint row = 0; row < shape.suffix; ++row) {
        uint index = (agent * shape.suffix + row) * pairs + lane;
        accumulate_row(query, ks[index], vs[index], peak, total, weighted);
    }
    out[column] = weighted / total;
}
