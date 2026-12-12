// ocr-mask <in.png> <out.png>: find email-like text with Vision OCR and paint solid boxes over it (macOS).
// Prints "masked N" (N boxes). Exit 2 on read/write failure. Built and cached by scripts/mock-lib.mjs.
import AppKit
import Vision

let args = CommandLine.arguments
guard args.count == 3, let src = NSImage(contentsOfFile: args[1]),
      let cg = src.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
  FileHandle.standardError.write("usage: ocr-mask <in.png> <out.png>\n".data(using: .utf8)!); exit(2)
}
let email = try! NSRegularExpression(pattern: "[A-Za-z0-9._%+-]+\\s?@\\s?[A-Za-z0-9.-]+\\.[A-Za-z]{2,}")
var boxes: [CGRect] = []
let req = VNRecognizeTextRequest { r, _ in
  for obs in (r.results as? [VNRecognizedTextObservation]) ?? [] {
    guard let cand = obs.topCandidates(1).first else { continue }
    let s = cand.string
    for m in email.matches(in: s, range: NSRange(s.startIndex..., in: s)) {
      guard let range = Range(m.range, in: s), let b = try? cand.boundingBox(for: range) else { continue }
      boxes.append(b.boundingBox)
    }
  }
}
req.recognitionLevel = .accurate
req.usesLanguageCorrection = false
try VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
let w = cg.width, h = cg.height
guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
                          space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { exit(2) }
ctx.draw(cg, in: CGRect(x: 0, y: 0, width: w, height: h))
ctx.setFillColor(CGColor(red: 0.5, green: 0.5, blue: 0.5, alpha: 1))
for b in boxes {
  let r = CGRect(x: b.minX * CGFloat(w), y: b.minY * CGFloat(h), width: b.width * CGFloat(w), height: b.height * CGFloat(h))
  ctx.fill(r.insetBy(dx: -4, dy: -4))
}
guard let out = ctx.makeImage(), let dest = CGImageDestinationCreateWithURL(URL(fileURLWithPath: args[2]) as CFURL, "public.png" as CFString, 1, nil) else { exit(2) }
CGImageDestinationAddImage(dest, out, nil)
guard CGImageDestinationFinalize(dest) else { exit(2) }
print("masked \(boxes.count)")
