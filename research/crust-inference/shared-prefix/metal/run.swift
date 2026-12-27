import Foundation
import Metal
import Darwin

struct Shape { var prefix: UInt32; var suffix: UInt32; var agents: UInt32 }
struct Row: Codable { let prefix: Int; let agents: Int; let independent_ms: Double; let shared_ms: Double; let max_abs_error: Float }
func fail(_ message: String) -> Never { fputs(message + "\n", stderr); exit(1) }
guard CommandLine.arguments.count == 2 else { fail("usage: metal-replay attention.metal") }
guard let device = MTLCreateSystemDefaultDevice(), let queue = device.makeCommandQueue() else { fail("Metal unavailable") }
let source = try String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8)
let options = MTLCompileOptions()
options.fastMathEnabled = false
let lib = try device.makeLibrary(source: source, options: options)
let names = ["independent_attention", "shared_attention"]
let pipelines = try names.map { name -> MTLComputePipelineState in
    guard let fn = lib.makeFunction(name: name) else { fail("missing " + name) }
    return try device.makeComputePipelineState(function: fn)
}
var seed: UInt64 = 878
func randomValues(_ n: Int) -> [Float] {
    (0..<n).map { _ in
        seed = seed &* 6364136223846793005 &+ 1
        return Float((seed >> 40) & 0xffffff) / Float(0x1000000) * 2 - 1
    }
}
func buffer(_ a: [Float]) -> MTLBuffer {
    a.withUnsafeBytes { raw in
        guard let b = device.makeBuffer(bytes: raw.baseAddress!, length: raw.count, options: .storageModeShared) else { fail("allocation failed") }
        return b
    }
}
func median(_ a: [Double]) -> Double { a.sorted()[a.count/2] }
var rows: [Row] = []
for p in [1024,4096,16384] {
    for n in [1,2,4,8,16] {
        let d=64, s=32
        let q=randomValues(n*d), k=randomValues(p*d), v=randomValues(p*d)
        let ks=randomValues(n*s*d), vs=randomValues(n*s*d)
        let inputs=[q,k,v,ks,vs].map(buffer)
        guard let output=device.makeBuffer(length:n*d*MemoryLayout<Float>.stride,options:.storageModeShared) else { fail("output allocation failed") }
        var shape=Shape(prefix:UInt32(p),suffix:UInt32(s),agents:UInt32(n))
        func run(_ i:Int) -> (Double,[Float]) {
            guard let command=queue.makeCommandBuffer(),let encoder=command.makeComputeCommandEncoder() else { fail("queue failed") }
            encoder.setComputePipelineState(pipelines[i])
            for (j,b) in inputs.enumerated() { encoder.setBuffer(b,offset:0,index:j) }
            encoder.setBuffer(output,offset:0,index:5)
            encoder.setBytes(&shape,length:MemoryLayout<Shape>.stride,index:6)
            encoder.dispatchThreadgroups(MTLSize(width:1,height:1,depth:1),threadsPerThreadgroup:MTLSize(width:n,height:1,depth:1))
            encoder.endEncoding()
            let t=DispatchTime.now().uptimeNanoseconds
            command.commit(); command.waitUntilCompleted()
            guard command.status == .completed else { fail("GPU command failed: \(String(describing:command.error))") }
            let elapsed=Double(DispatchTime.now().uptimeNanoseconds-t)/1e6
            let pointer=output.contents().bindMemory(to:Float.self,capacity:n*d)
            return (elapsed,Array(UnsafeBufferPointer(start:pointer,count:n*d)))
        }
        // Double-precision scalar oracle, stable softmax with independent normalization.
        var reference=[Float](); reference.reserveCapacity(n*d)
        for a in 0..<n {
            var scores=[Double](); scores.reserveCapacity(p+s)
            for i in 0..<(p+s) {
                let offset=i<p ? i*d : (a*s+i-p)*d
                var score=0.0
                for j in 0..<d { score += Double(q[a*d+j])*Double(i<p ? k[offset+j] : ks[offset+j]) }
                scores.append(score/8)
            }
            let m=scores.max()!
            let weights=scores.map { exp($0-m) }
            let total=weights.reduce(0,+)
            for j in 0..<d {
                var x=0.0
                for i in 0..<(p+s) {
                    let offset=i<p ? i*d : (a*s+i-p)*d
                    x += weights[i]*Double(i<p ? v[offset+j] : vs[offset+j])
                }
                reference.append(Float(x/total))
            }
        }
        var timings=[[Double](),[Double]()]
        var error:Float=0
        for i in 0..<2 { _=run(i) }
        for r in 0..<9 {
            for i in (r%2==0 ? [0,1] : [1,0]) {
                let (ms,result)=run(i)
                timings[i].append(ms)
                for (actual,expected) in zip(result,reference) {
                    let delta=abs(actual-expected)
                    guard actual.isFinite && delta<=2e-5+1e-4*abs(expected) else { fail("numeric mismatch p=\(p), agents=\(n), backend=\(i)") }
                    error=max(error,delta)
                }
            }
        }
        rows.append(Row(prefix:p,agents:n,independent_ms:median(timings[0]),shared_ms:median(timings[1]),max_abs_error:error))
    }
}
let encoded=try JSONEncoder().encode(rows)
let result: [String:Any] = ["scope":"synthetic single head, float32, one step, dispatch wall latency", "device":device.name,"os":ProcessInfo.processInfo.operatingSystemVersionString,"rows":try JSONSerialization.jsonObject(with:encoded)]
print(String(data:try JSONSerialization.data(withJSONObject:result,options:[.prettyPrinted,.sortedKeys]),encoding:.utf8)!)
