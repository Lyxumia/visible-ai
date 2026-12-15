// VISIBLE AI – native macOS speech synthesis helper (AVSpeechSynthesizer → 22.05 kHz WAV + word timing markers).
// Usage: visible-tts voices [langPrefix] | speak <out.wav> <voiceId|auto> <text> [rate=0.5] [markers.json]
// Optional env: VISIBLE_TTS_PITCH (default 1.0)
import Foundation
import AVFoundation

final class Synth: NSObject, AVSpeechSynthesizerDelegate {
    let synth = AVSpeechSynthesizer()
    var samples: [Int16] = []
    var markers: [[String: Any]] = []
    var sampleRate: Double = 22050
    var done = false
    override init() { super.init(); synth.delegate = self }

    func speak(text: String, voiceID: String?, rate: Float, pitch: Float) {
        let utt = AVSpeechUtterance(string: text)
        if let vid = voiceID, let v = AVSpeechSynthesisVoice(identifier: vid) { utt.voice = v }
        else { utt.voice = AVSpeechSynthesisVoice(language: "de-DE") }
        utt.rate = rate
        utt.pitchMultiplier = max(0.5, min(2.0, pitch))
        utt.preUtteranceDelay = 0
        utt.postUtteranceDelay = 0.04
        synth.write(utt, toBufferCallback: { [weak self] rawBuffer in
            guard let self = self, let buffer = rawBuffer as? AVAudioPCMBuffer else { return }
            let n = Int(buffer.frameLength)
            if n == 0 { if !self.samples.isEmpty { self.done = true }; return }
            self.sampleRate = buffer.format.sampleRate
            if let ch = buffer.floatChannelData {
                let p = ch[0]
                self.samples.reserveCapacity(self.samples.count + n)
                for i in 0..<n { let v = max(-1.0, min(1.0, p[i])); self.samples.append(Int16(v * 32767.0)) }
            } else if let ch = buffer.int16ChannelData {
                let p = ch[0]
                for i in 0..<n { self.samples.append(p[i]) }
            }
        }, toMarkerCallback: { [weak self] ms in
            guard let self = self else { return }
            for m in ms {
                var d: [String: Any] = ["offset": m.byteSampleOffset, "type": m.mark.rawValue]
                let ns = m.textRange
                if ns.location != NSNotFound && ns.length < 100000 { d["location"] = ns.location; d["length"] = ns.length }
                if m.mark == .phoneme { d["phoneme"] = m.phoneme }
                self.markers.append(d)
            }
        })
    }

    func writeWav(_ path: String) throws {
        let sr = UInt32(sampleRate)
        let dataSize = UInt32(samples.count * 2)
        var d = Data()
        func le(_ s: String) { d.append(s.data(using: .ascii)!) }
        func u32(_ v: UInt32) { var x = v.littleEndian; withUnsafeBytes(of: &x) { d.append(contentsOf: $0) } }
        func u16(_ v: UInt16) { var x = v.littleEndian; withUnsafeBytes(of: &x) { d.append(contentsOf: $0) } }
        le("RIFF"); u32(36 + dataSize); le("WAVE"); le("fmt "); u32(16); u16(1); u16(1); u32(sr); u32(sr * 2); u16(2); u16(16); le("data"); u32(dataSize)
        samples.withUnsafeBufferPointer { d.append(UnsafeBufferPointer(start: UnsafeRawPointer($0.baseAddress!).assumingMemoryBound(to: UInt8.self), count: samples.count * 2)) }
        try d.write(to: URL(fileURLWithPath: path))
    }
}

let args = CommandLine.arguments
if args.count > 1 && args[1] == "voices" {
    let prefix = args.count > 2 ? args[2] : ""
    for v in AVSpeechSynthesisVoice.speechVoices() where prefix.isEmpty || v.language.hasPrefix(prefix) {
        print("\(v.identifier) | \(v.name) | \(v.language) | q=\(v.quality.rawValue) | gender=\(v.gender.rawValue)")
    }
    exit(0)
}
if args.count > 1 && args[1] == "serve" {
    // Persistent line-based worker: {"id":1,"out":"/abs/out.wav","voice":"...","text":"...","rate":0.5,"pitch":1.0}
    while let line = readLine(strippingNewline: true) {
        if line.isEmpty { continue }
        guard let data = line.data(using: .utf8), let req = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else {
            print("{\"ok\":false,\"error\":\"bad request\"}"); fflush(stdout); continue
        }
        let rid = req["id"] ?? 0
        let out = req["out"] as? String ?? ""
        let vid = (req["voice"] as? String) == "auto" ? nil : (req["voice"] as? String)
        let text = req["text"] as? String ?? ""
        let rate = Float(req["rate"] as? Double ?? 0.5) ?? 0.5
        let pitch = Float(req["pitch"] as? Double ?? 1.0) ?? 1.0
        let s = Synth(); s.speak(text: text, voiceID: vid, rate: rate, pitch: pitch)
        let deadline = Date().addingTimeInterval(45)
        while !s.done && Date() < deadline { RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.015)) }
        var resp: [String: Any] = ["id": rid]
        if s.samples.isEmpty { resp["ok"] = false; resp["error"] = "TTS produced no audio" }
        else {
            do {
                try s.writeWav(out)
                resp["ok"] = true; resp["sampleRate"] = s.sampleRate; resp["samples"] = s.samples.count
                resp["markers"] = s.markers; resp["text"] = text; resp["done"] = s.done
            } catch { resp["ok"] = false; resp["error"] = "write error \(error)" }
        }
        if let d = try? JSONSerialization.data(withJSONObject: resp, options: []), let str = String(data: d, encoding: .utf8) {
            print(str); fflush(stdout)
        }
    }
    exit(0)
}
guard args.count >= 5 else { print("usage: visible-tts voices [langPrefix] | speak <out.wav> <voiceId|auto> <text> [rate] [markers.json] | serve"); exit(1) }
let out = args[2]; let vid = args[3] == "auto" ? nil : args[3]; let text = args[4]
let rate = args.count > 5 ? (Float(args[5]) ?? 0.5) : 0.5
let pitch = Float(ProcessInfo.processInfo.environment["VISIBLE_TTS_PITCH"] ?? "1.0") ?? 1.0
let s = Synth(); s.speak(text: text, voiceID: vid, rate: rate, pitch: pitch)
let deadline = Date().addingTimeInterval(45)
while !s.done && Date() < deadline { RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.05)) }
if s.samples.isEmpty { fputs("TTS produced no audio\n", stderr); exit(3) }
do { try s.writeWav(out) } catch { fputs("write err \(error)\n", stderr); exit(2) }
fputs("sr=\(s.sampleRate) samples=\(s.samples.count) dur=\(Double(s.samples.count)/s.sampleRate) done=\(s.done)\n", stderr)
if args.count > 6 {
    let d = try! JSONSerialization.data(withJSONObject: ["text": text, "voice": vid ?? "auto", "markers": s.markers, "samples": s.samples.count, "sampleRate": s.sampleRate], options: [.prettyPrinted, .sortedKeys])
    try! d.write(to: URL(fileURLWithPath: args[6]))
}
