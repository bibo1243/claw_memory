import Vision
import AppKit

// Usage: swift ocr.swift <image-path> [zoom originX originY]
// Prints: "<text>\t[x=<absX>, y=<absY(top-origin)>, conf=<0..1>]"
// For a crop saved at Nx zoom, pass zoom=N originX=... originY=... (full-image coords of crop origin)
// so reported coordinates map back to the ORIGINAL screenshot.

let args = CommandLine.arguments
guard args.count >= 2 else { print("usage: swift ocr.swift <image> [zoom originX originY]"); exit(1) }
let path = args[1]
let zoom = args.count >= 5 ? CGFloat(Double(args[2]) ?? 1.0) : 1.0
let ox = args.count >= 5 ? Int(args[3]) ?? 0 : 0
let oy = args.count >= 5 ? Int(args[4]) ?? 0 : 0

guard let image = NSImage(contentsOfFile: path),
      let cgImage = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    print("Cannot load image: \(path)"); exit(1)
}

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.recognitionLanguages = ["zh-Hant", "zh-Hans", "en-US"]
request.usesLanguageCorrection = false

let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
try? handler.perform([request])

let w = CGFloat(cgImage.width) / zoom
let h = CGFloat(cgImage.height) / zoom

var out: [(String, Int, Int, Double)] = []
for observation in request.results ?? [] {
    guard let top = observation.topCandidates(1).first else { continue }
    let b = observation.boundingBox
    // Break expressions into named vars: long CGFloat chains type-check too slowly.
    let px = b.origin.x * w
    let pyTop = (1 - b.origin.y - b.height) * h
    out.append((top.string, Int(px) + ox, Int(pyTop) + oy, Double(top.confidence)))
}
out.sort { ($0.2, $0.1) < ($1.2, $1.1) }
for (text, x, y, conf) in out {
    let c = String(format: "%.2f", conf)
    print("\(text)\t[x=\(x), y=\(y), conf=\(c)]")
}
