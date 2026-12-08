import Foundation
import AppKit
import Vision

struct OCRResult {
    let confidence: Float
    let text: String
}

func recognize(_ path: String) -> OCRResult {
    guard let image = NSImage(contentsOfFile: path),
          let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        return OCRResult(confidence: 0, text: "__ERR__")
    }

    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    request.recognitionLanguages = ["zh-Hant", "en-US"]
    request.minimumTextHeight = 0.02

    let width = CGFloat(cg.width)
    let height = CGFloat(cg.height)
    let x = 320.0 / width
    let top = 35.0 / height
    let cropWidth = min(920.0 / width, 1.0 - x)
    let cropHeight = 85.0 / height
    request.regionOfInterest = CGRect(
        x: x,
        y: max(0, 1.0 - top - cropHeight),
        width: cropWidth,
        height: cropHeight
    )

    do {
        try VNImageRequestHandler(cgImage: cg, options: [:]).perform([request])
        let observations = (request.results ?? []).sorted {
            if abs($0.boundingBox.midY - $1.boundingBox.midY) > 0.02 {
                return $0.boundingBox.midY > $1.boundingBox.midY
            }
            return $0.boundingBox.minX < $1.boundingBox.minX
        }
        let candidates = observations.compactMap { $0.topCandidates(1).first }
        let text = candidates.map { $0.string }.joined(separator: " | ")
            .replacingOccurrences(of: "\t", with: " ")
            .replacingOccurrences(of: "\n", with: " ")
        return OCRResult(confidence: candidates.first?.confidence ?? 0, text: text.isEmpty ? "__ERR__" : text)
    } catch {
        return OCRResult(confidence: 0, text: "__ERR__")
    }
}

var outputPath: String?
var imagePaths: [String] = []
var index = 1
let arguments = Array(CommandLine.arguments.dropFirst())
while index <= arguments.count {
    let argument = arguments[index - 1]
    if argument == "--output" {
        guard index < arguments.count else { fatalError("--output requires a path") }
        outputPath = arguments[index]
        index += 2
    } else {
        imagePaths.append(argument)
        index += 1
    }
}

guard let outputPath, !imagePaths.isEmpty else {
    fatalError("Usage: ocr_titles --output titles.raw.tsv chat_001.png ...")
}

let rows = imagePaths.map { path -> String in
    let result = recognize(path)
    let name = URL(fileURLWithPath: path).lastPathComponent
    return "\(name)\t\(String(format: "%.4f", result.confidence))\t\(result.text)"
}
try rows.joined(separator: "\n").appending("\n").write(
    to: URL(fileURLWithPath: outputPath),
    atomically: true,
    encoding: .utf8
)
print("rows=\(rows.count) output=\(outputPath)")
