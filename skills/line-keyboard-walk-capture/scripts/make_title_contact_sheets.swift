import Foundation
import AppKit

let arguments = Array(CommandLine.arguments.dropFirst())
guard arguments.count >= 3, arguments[0] == "--output-dir" else {
    fatalError("Usage: make_title_contact_sheets --output-dir DIR chat_001.png ...")
}

let outputDirectory = arguments[1]
let imagePaths = Array(arguments.dropFirst(2))
try FileManager.default.createDirectory(
    at: URL(fileURLWithPath: outputDirectory),
    withIntermediateDirectories: true
)

let rowsPerSheet = 10
let labelWidth: CGFloat = 70
let headerWidth: CGFloat = 930
let rowHeight: CGFloat = 105
let canvasWidth = labelWidth + headerWidth
let canvasHeight = rowHeight * CGFloat(rowsPerSheet)
let attributes: [NSAttributedString.Key: Any] = [
    .font: NSFont.monospacedSystemFont(ofSize: 18, weight: .bold),
    .foregroundColor: NSColor.black,
]

for pageStart in stride(from: 0, to: imagePaths.count, by: rowsPerSheet) {
    let canvas = NSImage(size: NSSize(width: canvasWidth, height: canvasHeight))
    canvas.lockFocus()
    NSColor.white.setFill()
    NSRect(x: 0, y: 0, width: canvasWidth, height: canvasHeight).fill()

    for offset in 0..<min(rowsPerSheet, imagePaths.count - pageStart) {
        let absoluteIndex = pageStart + offset
        let path = imagePaths[absoluteIndex]
        let y = canvasHeight - rowHeight * CGFloat(offset + 1)
        NSString(format: "%03d", absoluteIndex + 1).draw(
            in: NSRect(x: 8, y: y + 38, width: labelWidth - 12, height: 30),
            withAttributes: attributes
        )
        guard let image = NSImage(contentsOfFile: path) else { continue }
        let sourceHeight = min(100, image.size.height)
        let sourceWidth = min(headerWidth, max(1, image.size.width - 320))
        let source = NSRect(
            x: min(320, max(0, image.size.width - 1)),
            y: max(0, image.size.height - 120),
            width: sourceWidth,
            height: sourceHeight
        )
        let destination = NSRect(
            x: labelWidth,
            y: y + 2,
            width: headerWidth,
            height: rowHeight - 4
        )
        image.draw(in: destination, from: source, operation: .copy, fraction: 1)
        NSColor.lightGray.setStroke()
        NSBezierPath(rect: NSRect(x: 0, y: y, width: canvasWidth, height: rowHeight)).stroke()
    }

    canvas.unlockFocus()
    guard let tiff = canvas.tiffRepresentation,
          let bitmap = NSBitmapImageRep(data: tiff),
          let png = bitmap.representation(using: .png, properties: [:]) else {
        fatalError("Cannot render contact sheet")
    }
    let page = pageStart / rowsPerSheet + 1
    let output = URL(fileURLWithPath: outputDirectory)
        .appendingPathComponent(String(format: "title_sheet_%02d.png", page))
    try png.write(to: output, options: .atomic)
}

print("sheets=\((imagePaths.count + rowsPerSheet - 1) / rowsPerSheet) output=\(outputDirectory)")
