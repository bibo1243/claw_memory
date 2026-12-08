import AppKit
import Foundation
import Vision

if CommandLine.arguments.count == 3 {
    let mode = CommandLine.arguments[1]
    let url = URL(fileURLWithPath: CommandLine.arguments[2])
    if mode == "clipboard-save" {
        let items = (NSPasteboard.general.pasteboardItems ?? []).map { item in
            Dictionary(uniqueKeysWithValues: item.types.compactMap { type in
                item.data(forType: type).map { (type.rawValue, $0.base64EncodedString()) }
            })
        }
        do { try JSONSerialization.data(withJSONObject: items).write(to: url); exit(0) }
        catch { exit(2) }
    }
    if mode == "clipboard-restore" {
        do {
            let items = try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as! [[String: String]]
            let values = items.map { row -> NSPasteboardItem in
                let item = NSPasteboardItem()
                for (type, text) in row {
                    if let data = Data(base64Encoded: text) { item.setData(data, forType: NSPasteboard.PasteboardType(type)) }
                }
                return item
            }
            NSPasteboard.general.clearContents()
            if !values.isEmpty && !NSPasteboard.general.writeObjects(values) { exit(2) }
            exit(0)
        } catch { exit(2) }
    }
}

// 本機辨識；結果只寫入本次走訪目錄，不傳到網路。
guard CommandLine.arguments.count == 2,
      let image = NSImage(contentsOfFile: CommandLine.arguments[1]),
      let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(2) }
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.recognitionLanguages = ["zh-Hant", "en-US"]
request.usesLanguageCorrection = false
do {
    try VNImageRequestHandler(cgImage: cg).perform([request])
    let rows: [[String: Any]] = (request.results ?? []).compactMap { observation in
        guard let text = observation.topCandidates(1).first else { return nil }
        let b = observation.boundingBox
        return ["text": text.string, "confidence": text.confidence,
                "x": b.minX * Double(cg.width), "y": (1 - b.maxY) * Double(cg.height),
                "w": b.width * Double(cg.width), "h": b.height * Double(cg.height)]
    }
    let data = try JSONSerialization.data(withJSONObject: rows)
    FileHandle.standardOutput.write(data)
} catch { exit(2) }
