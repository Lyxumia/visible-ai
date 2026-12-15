import Foundation
import Vision
import CoreImage
let args = CommandLine.arguments
guard args.count >= 2, let ci = CIImage(contentsOf: URL(fileURLWithPath: args[1])) else { exit(1) }
let handler = VNImageRequestHandler(ciImage: ci, options: [:])
let req = VNDetectFaceRectanglesRequest()
try handler.perform([req])
if let f = req.results?.first {
    let b = f.boundingBox
    print(String(format: "%.4f %.4f %.4f %.4f", b.origin.x, b.origin.y, b.size.width, b.size.height))
} else { print("none"); exit(2) }
