// High-quality foreground cutout using Apple Vision subject lifting (macOS 14+).
// Usage: swift tools/vision_cutout.swift <input image> <output RGBA png> [feather]
import Foundation
import Vision
import CoreImage
import CoreImage.CIFilterBuiltins

let args = CommandLine.arguments
guard args.count >= 3 else {
    fputs("usage: vision_cutout <input> <output.png> [feather]\n", stderr)
    exit(1)
}
let inURL = URL(fileURLWithPath: args[1])
let outURL = URL(fileURLWithPath: args[2])
let feather = args.count > 3 ? (Double(args[3]) ?? 0.0) : 0.0

guard let ciImage = CIImage(contentsOf: inURL) else {
    fputs("could not load input image\n", stderr)
    exit(2)
}
let handler = VNImageRequestHandler(ciImage: ciImage, options: [:])
let request = VNGenerateForegroundInstanceMaskRequest()
do {
    try handler.perform([request])
} catch {
    fputs("vision request failed: \(error)\n", stderr)
    exit(3)
}
guard let observation = request.results?.first else {
    fputs("no foreground instance found\n", stderr)
    exit(4)
}
let maskBuffer: CVPixelBuffer
do {
    maskBuffer = try observation.generateScaledMaskForImage(forInstances: observation.allInstances, from: handler)
} catch {
    fputs("mask generation failed: \(error)\n", stderr)
    exit(5)
}
let ctx = CIContext(options: [.useSoftwareRenderer: false])
var maskImage = CIImage(cvPixelBuffer: maskBuffer)
// Vision returns the mask in the pixel dimensions of the input image (already scaled). Ensure orientation matches.
let extent = ciImage.extent
if maskImage.extent.size != extent.size {
    maskImage = maskImage.transformed(by: CGAffineTransform(scaleX: extent.width / maskImage.extent.width, y: extent.height / maskImage.extent.height))
}
if feather > 0 {
    let blur = CIFilter.gaussianBlur()
    blur.inputImage = maskImage.clampedToExtent()
    blur.radius = Float(feather)
    if let blurred = blur.outputImage?.cropped(to: extent) { maskImage = blurred }
}
let blend = CIFilter.blendWithMask()
blend.inputImage = ciImage
blend.backgroundImage = CIImage(color: .clear).cropped(to: extent)
blend.maskImage = maskImage
guard let out = blend.outputImage?.cropped(to: extent) else {
    fputs("blend failed\n", stderr)
    exit(6)
}
let srgb = CGColorSpace(name: CGColorSpace.sRGB)!
do {
    try ctx.writePNGRepresentation(of: out, to: outURL, format: .RGBA8, colorSpace: srgb)
} catch {
    fputs("write failed: \(error)\n", stderr)
    exit(7)
}
print("cutout written: \(outURL.path)")
