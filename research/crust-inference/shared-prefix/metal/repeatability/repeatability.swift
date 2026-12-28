import Darwin
// SPDX-License-Identifier: Apache-2.0
// Adapted from the ../multihead/multi.swift. See README.md for the source pin.
import Foundation
import Metal

struct Shape {
  var prefix: UInt32
  var suffix: UInt32
  var agents: UInt32
}
func fail(_ message: String) -> Never {
  fputs(message + "\n", stderr)
  exit(1)
}
guard CommandLine.arguments.count == 3 else {
  fail("usage: repeatability attention.metal tiled.metal")
}
guard let device = MTLCreateSystemDefaultDevice(), let queue = device.makeCommandQueue() else {
  fail("Metal unavailable")
}
// Each group gets its own head-major slice. Keep the pinned kernel bodies in one place.
func headOffsets(_ source: String, columns: Int) -> String {
  let marker = "constant Shape &shape [[buffer(6)]],"
  let signature = marker + " uint3 groupID [[threadgroup_position_in_grid]],"
  let offsets = """

        const uint queryBase = groupID.x * shape.agents * \(columns);
        const uint prefixBase = groupID.x * shape.prefix * \(columns);
        q += queryBase;
        out += queryBase;
        k += prefixBase;
        v += prefixBase;
        ks += queryBase * shape.suffix;
        vs += queryBase * shape.suffix;
    """
  var result = source.replacingOccurrences(of: marker, with: signature)
    .replacingOccurrences(
      of: "uint lane [[thread_position_in_grid]]", with: "uint lane [[thread_index_in_threadgroup]]"
    )
  for end in [
    "[[threads_per_threadgroup]]) {", "[[thread_index_in_threadgroup]]) {",
    "[[thread_index_in_simdgroup]]) {",
  ] {
    result = result.replacingOccurrences(of: end, with: end + offsets)
  }
  guard result.components(separatedBy: offsets).count == (columns == 64 ? 3 : 2) else {
    fail("Unexpected Metal source layout; check the pinned revision")
  }
  return result
}
let controls = try String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8)
let tiled = try String(contentsOfFile: CommandLine.arguments[2], encoding: .utf8)
let source = headOffsets(controls, columns: 64) + "\n" + headOffsets(tiled, columns: 32)
let options = MTLCompileOptions()
options.mathMode = .safe
let lib = try device.makeLibrary(source: source, options: options)
let names = ["independent_attention", "shared_attention", "tiled_attention"]
let pipelines = try names.map { name -> MTLComputePipelineState in
  guard let fn = lib.makeFunction(name: name) else { fail("missing " + name) }
  return try device.makeComputePipelineState(function: fn)
}
var seed: UInt64 = 878
func randomValues(_ n: Int) -> [Float] {
  (0..<n).map { _ in
    seed = seed &* 6_364_136_223_846_793_005 &+ 1
    return Float((seed >> 40) & 0xffffff) / Float(0x1000000) * 2 - 1
  }
}
func buffer(_ a: [Float]) -> MTLBuffer {
  a.withUnsafeBytes { raw in
    guard
      let b = device.makeBuffer(
        bytes: raw.baseAddress!, length: raw.count, options: .storageModeShared)
    else { fail("allocation failed") }
    return b
  }
}
guard pipelines[2].threadExecutionWidth == 32,
  pipelines[2].maxTotalThreadsPerThreadgroup >= 512
else { fail("need SIMD32 and 512 threads per group") }
let reverse = ProcessInfo.processInfo.environment["REVERSE"] == "1"
var rows: [[String: Any]] = []
var parity: [[String: Any]] = []
var isolation: [[String: Any]] = []
struct Head {
  let q, k, v, ks, vs, reference: [Float]
  init(prefix p: Int, agents n: Int) {
    let d = 64
    let s = 32
    let q = randomValues(n * d)
    let k = randomValues(p * d)
    let v = randomValues(p * d)
    let ks = randomValues(n * s * d)
    let vs = randomValues(n * s * d)
    self.q = q
    self.k = k
    self.v = v
    self.ks = ks
    self.vs = vs
    // Double-precision scalar oracle, stable softmax with independent normalization.
    var reference = [Float]()
    reference.reserveCapacity(n * d)
    for a in 0..<n {
      var scores = [Double]()
      scores.reserveCapacity(p + s)
      for i in 0..<(p + s) {
        let offset = i < p ? i * d : (a * s + i - p) * d
        var score = 0.0
        for j in 0..<d {
          score += Double(q[a * d + j]) * Double(i < p ? k[offset + j] : ks[offset + j])
        }
        scores.append(score / 8)
      }
      let m = scores.max()!
      let weights = scores.map { exp($0 - m) }
      let total = weights.reduce(0, +)
      for j in 0..<d {
        var x = 0.0
        for i in 0..<(p + s) {
          let offset = i < p ? i * d : (a * s + i - p) * d
          x += weights[i] * Double(i < p ? v[offset + j] : vs[offset + j])
        }
        reference.append(Float(x / total))
      }
    }
    self.reference = reference
  }
}
let shapes = [1024, 4096, 16384].flatMap { p in [1, 2, 4, 8, 16].map { (p, $0) } } + [(17, 3)]
for (p, n) in shapes {
  let d = 64
  let s = 32
  let stride = n * d
  let heads = (0..<8).map { _ in Head(prefix: p, agents: n) }
  let inputs = [
    heads.flatMap { $0.q }, heads.flatMap { $0.k }, heads.flatMap { $0.v }, heads.flatMap { $0.ks },
    heads.flatMap { $0.vs },
  ].map(buffer)
  let strides = [stride, p * d, p * d, n * s * d, n * s * d]
  guard let output = device.makeBuffer(length: 8 * stride * 4, options: .storageModeShared) else {
    fail("allocation failed")
  }
  var shape = Shape(prefix: UInt32(p), suffix: UInt32(s), agents: UInt32(n))
  func run(_ i: Int, first: Int, count: Int) -> (Double, [Float]) {
    guard let command = queue.makeCommandBuffer(), let encoder = command.makeComputeCommandEncoder()
    else { fail("queue failed") }
    encoder.setComputePipelineState(pipelines[i])
    for (j, b) in inputs.enumerated() {
      encoder.setBuffer(b, offset: first * strides[j] * 4, index: j)
    }
    encoder.setBuffer(output, offset: 0, index: 5)
    encoder.setBytes(&shape, length: MemoryLayout<Shape>.stride, index: 6)
    encoder.dispatchThreadgroups(
      MTLSize(width: count, height: 1, depth: 1),
      threadsPerThreadgroup: MTLSize(width: i == 2 ? n * 32 : n, height: 1, depth: 1))
    encoder.endEncoding()
    for j in 0..<(count * stride) {
      output.contents().storeBytes(of: Float.nan, toByteOffset: j * 4, as: Float.self)
    }
    let t = DispatchTime.now().uptimeNanoseconds
    command.commit()
    command.waitUntilCompleted()
    guard command.status == .completed else {
      fail("GPU command failed: \(String(describing:command.error))")
    }
    let elapsed = Double(DispatchTime.now().uptimeNanoseconds - t) / 1e6
    let pointer = output.contents().bindMemory(to: Float.self, capacity: count * stride)
    return (elapsed, Array(UnsafeBufferPointer(start: pointer, count: count * stride)))
  }
  if p == 1024 && (n == 4 || n == 8) {
    let first = 0
    let count = n == 4 ? 4 : 1
    var samples = Array(repeating: [Double](), count: 3)
    var warm = [Double](repeating: 0, count: 3)
    var errors = Array(repeating: [Float](repeating: 0, count: count), count: 3)
    var ratios = errors
    for round in -1..<101 {
      for offset in 0..<3 {
        let slot = (max(round, 0) + offset) % 3
        let i = reverse ? 2 - slot : slot
        let (ms, out) = run(i, first: first, count: count)
        if round < 0 { warm[i] = ms } else { samples[i].append(ms) }
        for h in 0..<count {
          for j in 0..<stride {
            let expected = heads[first + h].reference[j]
            let actual = out[h * stride + j]
            let delta = abs(expected - actual)
            let tolerance: Float = 2e-5 + 1e-4 * abs(expected)
            guard actual.isFinite && delta <= tolerance else {
              fail(
                "oracle mismatch prefix=\(p) agents=\(n) head=\(first+h) count=\(count) variant=\(i) round=\(round)"
              )
            }
            errors[i][h] = max(errors[i][h], delta)
            ratios[i][h] = max(ratios[i][h], delta / tolerance)
          }
        }
      }
    }
    for i in 0..<3 {
      let sorted = samples[i].sorted()
      rows.append([
        "prefix": p, "agents": n, "first": first, "heads": count, "variant": names[i],
        "warm_ms": warm[i], "ms": samples[i], "median_ms": sorted[50], "p90_ms": sorted[90],
        "median_per_head_ms": sorted[50] / Double(count),
        "p90_per_head_ms": sorted[90] / Double(count),
        "max_abs_error": errors[i], "max_tolerance_fraction": ratios[i],
      ])
    }
  }
  // Keep the same random stream for both orders. Run isolation after the timing block.
  if reverse { continue }
  var baseline = Array(repeating: [Int: [Float]](), count: names.count)
  for i in names.indices {
    let solo = (0..<8).map { run(i, first: $0, count: 1).1 }
    for count in [1, 4, 8] {
      let grouped = run(i, first: 0, count: count).1
      baseline[i][count] = grouped
      for h in 0..<count {
        var maxError: Float = 0
        var wrongIndexMismatches = 0
        for j in 0..<stride {
          let actual = grouped[h * stride + j]
          let expected = heads[h].reference[j]
          let delta = abs(actual - expected)
          guard actual.isFinite, actual.bitPattern == solo[h][j].bitPattern,
            delta <= 2e-5 + 1e-4 * abs(expected)
          else { fail("solo/group or CPU mismatch") }
          maxError = max(maxError, delta)
          // A rotated CPU reference must disagree. GPU indexing is never modified.
          let alternate = heads[(h + 1) % 8].reference[j]
          if abs(actual - alternate) > 2e-5 + 1e-4 * abs(alternate) { wrongIndexMismatches += 1 }
        }
        guard wrongIndexMismatches > 0 else { fail("indistinguishable reference slices") }
        parity.append([
          "prefix": p, "agents": n, "variant": names[i], "heads": count, "head": h,
          "max_error": maxError, "identical_values": stride,
          "rotated_mismatches": wrongIndexMismatches,
        ])
      }
    }
  }
  // Shift every V component for just one head. Softmax weights sum to one,
  // so every output of that head must shift by the same constant.
  for count in [1, 4, 8] {
    for target in 0..<count {
      for i in 0..<3 {
        let before = baseline[i][count]!
        for index in [2, 4] {
          let ptr = inputs[index].contents().assumingMemoryBound(to: Float.self)
          for j in 0..<strides[index] { ptr[target * strides[index] + j] += 0.25 }
        }
        let after = run(i, first: 0, count: count).1
        for index in [2, 4] {
          let original = index == 2 ? heads[target].v : heads[target].vs
          original.withUnsafeBytes { raw in
            inputs[index].contents().advanced(by: target * strides[index] * 4).copyMemory(
              from: raw.baseAddress!, byteCount: raw.count)
          }
        }
        var worst: Float = 0
        for j in before.indices {
          let changed = j / stride == target
          let delta = abs((after[j] - before[j]) - (changed ? 0.25 : 0))
          guard
            delta.isFinite && (changed ? delta < 2e-5 : before[j].bitPattern == after[j].bitPattern)
          else {
            fail("isolation failed for \(names[i]), head \(target), index \(j)")
          }
          worst = max(worst, delta)
        }
        isolation.append([
          "prefix": p, "agents": n, "heads": count, "variant": names[i], "target": target,
          "max_shift_error": worst, "unchanged_heads": count - 1,
        ])
      }
    }
  }
  fputs("completed prefix=\(p), agents=\(n)\n", stderr)
}
let result: [String: Any] = [
  "device": device.name, "os": ProcessInfo.processInfo.operatingSystemVersionString,
  "reverse": reverse, "rows": rows, "isolation": isolation, "parity": parity,
]
let data = try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys])
print(String(decoding: data, as: UTF8.self))
