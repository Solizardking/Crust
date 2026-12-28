import Darwin
// SPDX-License-Identifier: Apache-2.0
// Adapted from the adjacent Metal replay. See RESULTS.md for the source pin.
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
guard CommandLine.arguments.count == 3 else { fail("usage: compare attention.metal tiled.metal") }
guard let device = MTLCreateSystemDefaultDevice(), let queue = device.makeCommandQueue() else {
  fail("Metal unavailable")
}
let source = try CommandLine.arguments.dropFirst().map {
  try String(contentsOfFile: $0, encoding: .utf8)
}.joined(separator: "\n")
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
let original = [1024, 4096, 16384].flatMap { p in [1, 2, 4, 8, 16].map { (p, $0) } }
let edges = [0, 1, 15, 16, 17, 31, 32, 33, 1025].flatMap { p in [1, 3, 16].map { (p, $0) } }
for (p, n) in original + edges {
  let d = 64
  let s = 32
  let q = randomValues(n * d)
  let k = randomValues(p * d)
  let v = randomValues(p * d)
  let ks = randomValues(n * s * d)
  let vs = randomValues(n * s * d)
  let inputs = [q, k, v, ks, vs].map { buffer($0.isEmpty ? [Float.nan, Float.nan] : $0) }
  guard
    let output = device.makeBuffer(
      length: n * d * MemoryLayout<Float>.stride, options: .storageModeShared)
  else { fail("output allocation failed") }
  var shape = Shape(prefix: UInt32(p), suffix: UInt32(s), agents: UInt32(n))
  func run(_ i: Int) -> (Double, [Float]) {
    guard let command = queue.makeCommandBuffer(), let encoder = command.makeComputeCommandEncoder()
    else { fail("queue failed") }
    encoder.setComputePipelineState(pipelines[i])
    for (j, b) in inputs.enumerated() { encoder.setBuffer(b, offset: 0, index: j) }
    encoder.setBuffer(output, offset: 0, index: 5)
    encoder.setBytes(&shape, length: MemoryLayout<Shape>.stride, index: 6)
    encoder.dispatchThreadgroups(
      MTLSize(width: 1, height: 1, depth: 1),
      threadsPerThreadgroup: MTLSize(width: i == 2 ? n * 32 : n, height: 1, depth: 1))
    encoder.endEncoding()
    for j in 0..<(n * d) {
      output.contents().storeBytes(of: Float.nan, toByteOffset: j * 4, as: Float.self)
    }
    let t = DispatchTime.now().uptimeNanoseconds
    command.commit()
    command.waitUntilCompleted()
    guard command.status == .completed else {
      fail("GPU command failed: \(String(describing:command.error))")
    }
    let elapsed = Double(DispatchTime.now().uptimeNanoseconds - t) / 1e6
    let pointer = output.contents().bindMemory(to: Float.self, capacity: n * d)
    return (elapsed, Array(UnsafeBufferPointer(start: pointer, count: n * d)))
  }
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
  var samples = Array(repeating: [Double](), count: 3)
  var warm = [Double](repeating: 0, count: 3)
  var errors = [Float](repeating: 0, count: 3)
  var ratios = errors
  for round in -1..<9 {
    for offset in 0..<3 {
      let slot = (max(round, 0) + offset) % 3
      let i = reverse ? 2 - slot : slot
      let (ms, result) = run(i)
      if round < 0 { warm[i] = ms } else { samples[i].append(ms) }
      for (actual, expected) in zip(result, reference) {
        let delta = abs(actual - expected)
        let tolerance: Float = 2e-5 + 1e-4 * abs(expected)
        guard actual.isFinite && delta <= tolerance else {
          fail("oracle mismatch p=\(p), agents=\(n), variant=\(names[i]), round=\(round)")
        }
        errors[i] = max(errors[i], delta)
        ratios[i] = max(ratios[i], delta / tolerance)
      }
    }
  }
  for i in 0..<3 {
    let sorted = samples[i].sorted()
    rows.append([
      "prefix": p, "agents": n, "variant": names[i], "warm_ms": warm[i],
      "ms": samples[i], "median_ms": sorted[4], "p90_ms": sorted[8],
      "max_abs_error": errors[i], "max_tolerance_fraction": ratios[i],
    ])
  }
}
let result: [String: Any] = [
  "device": device.name, "os": ProcessInfo.processInfo.operatingSystemVersionString,
  "reverse": reverse, "rows": rows,
]
let data = try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys])
print(String(decoding: data, as: UTF8.self))
