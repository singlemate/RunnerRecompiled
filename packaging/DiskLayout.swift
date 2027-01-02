import AppKit

// The two icons and their localized labels are drawn by Finder.
let size = NSSize(width: 640, height: 320)
let canvas = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 640, pixelsHigh: 320,
    bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
    colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
canvas.size = size
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: canvas)
let red = NSColor(srgbRed: 0.88, green: 0.10, blue: 0.14, alpha: 1)
let ink = NSColor(srgbRed: 0.09, green: 0.16, blue: 0.24, alpha: 1)
NSColor.white.setFill()
NSRect(origin: .zero, size: size).fill()
func label(_ str: String, _ y: CGFloat, _ font: NSFont) {
    let attributes: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: ink]
    let text = NSAttributedString(string: str, attributes: attributes)
    text.draw(at: NSPoint(x: (size.width - text.size().width)/2, y: y))
}
label("RunnerBuilder", 254, .boldSystemFont(ofSize: 26))
label("Drag RunnerBuilder to Applications", 32, .systemFont(ofSize: 16))
red.setStroke()
let arrow = NSBezierPath()
arrow.lineWidth = 6
arrow.lineCapStyle = .round
arrow.lineJoinStyle = .round
arrow.move(to: NSPoint(x: 280, y: 158))
arrow.line(to: NSPoint(x: 360, y: 158))
arrow.move(to: NSPoint(x: 341, y: 177))
arrow.line(to: NSPoint(x: 360, y: 158))
arrow.line(to: NSPoint(x: 341, y: 139))
arrow.stroke()
NSGraphicsContext.restoreGraphicsState()
try canvas.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: "install.png"))
