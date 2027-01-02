import AppKit

// Skyline.png is the 2x export of Skyline.svg. Only Finder draws the icons and
// their localized captions. Use the same coordinates as dmg-settings.py.
let artwork = NSImage(contentsOfFile: "packaging/Skyline.png")!
let ink = NSColor(srgbRed: 0.075, green: 0.20, blue: 0.30, alpha: 1)
let red = NSColor(srgbRed: 0.90, green: 0.10, blue: 0.19, alpha: 1)
let size = NSSize(width: 760, height: 440)
for scale in [1, 2] {
    let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 760 * scale,
        pixelsHigh: 440 * scale, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true,
        isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    bitmap.size = size
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
    artwork.draw(in: NSRect(origin: .zero, size: size))

    func label(_ text: String, _ x: CGFloat, _ top: CGFloat, _ font: NSFont,
               _ color: NSColor, _ tracking: CGFloat = 0) {
        let line = NSAttributedString(string: text, attributes: [
            .font: font, .foregroundColor: color, .kern: tracking])
        line.draw(at: NSPoint(x: x, y: size.height - top - line.size().height))
    }
    label("RunnerBuilder", 44, 34, .systemFont(ofSize: 41, weight: .heavy), ink, -1.6)
    label("Drag RunnerBuilder to Applications", 46, 90,
          .systemFont(ofSize: 17, weight: .medium), ink)
    func polygon(_ points: [(CGFloat, CGFloat)], alpha: CGFloat = 1) {
        let path = NSBezierPath()
        for (i, p) in points.enumerated() {
            let pt = NSPoint(x: p.0, y: size.height - p.1)
            if i == 0 { path.move(to: pt) } else { path.line(to: pt) }
        }
        path.close()
        red.withAlphaComponent(alpha).setFill()
        path.fill()
    }
    // A three-part speed mark and a directional arrow along the drag axis.
    for i in 0..<3 {
        let x = 46 + CGFloat(i * 16)
        polygon([(x,29),(x+6,17),(x+17,17),(x+11,29)])
    }
    polygon([(316,226),(392,226),(375,209),(394,209),(418,232),(394,255),
             (375,255),(392,238),(310,238)])
    for i in 0..<2 {
        let x = CGFloat(426 + i * 22)
        polygon([(x,213),(x+20,232),(x,251),(x-12,251),(x+8,232),(x-12,213)],
                alpha: i == 0 ? 0.58 : 0.23)
    }
    NSGraphicsContext.restoreGraphicsState()
    let file = scale == 1 ? "install.png" : "install@2x.png"
    try bitmap.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: file))
}
