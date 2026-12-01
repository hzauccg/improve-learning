import AppKit
import AVFoundation
import Foundation
struct Timing:Decodable {var start:Double;var end:Double;var frames:[Double]?}
struct Clip:Decodable {var file:String;var duration:Double;var timings:[Timing]}
struct Frame:Decodable {}
struct Beat:Decodable {var frames:[Frame]}
struct Lesson:Decodable {var beats:[Beat]}
struct Course:Decodable {var clips:[String:Clip];var sections:[String:Lesson]}
@main struct Check {
 static func main() async throws {
  let course=try JSONDecoder().decode(Course.self,from:Data(contentsOf:URL(fileURLWithPath:CommandLine.arguments[1]))),root=URL(fileURLWithPath:CommandLine.arguments[2]),shots=URL(fileURLWithPath:CommandLine.arguments[3])
  try FileManager.default.createDirectory(at:shots,withIntermediateDirectories:true)
  for (id,clip) in course.clips.sorted(by:{$0.key<$1.key}) {
   let asset=AVURLAsset(url:root.appendingPathComponent(clip.file)),video=try await asset.loadTracks(withMediaType:.video),audio=try await asset.loadTracks(withMediaType:.audio),duration=CMTimeGetSeconds(try await asset.load(.duration))
   guard video.count==1 && audio.count==1,abs(duration-clip.duration)<0.2 else{fatalError("Track/duration mismatch: "+id)}
   let size=try await video[0].load(.naturalSize)
   guard size.width==1280 && size.height==720 && duration>clip.timings.last!.end else{fatalError("Dimensions/timeline mismatch: "+id)}
   let gen=AVAssetImageGenerator(asset:asset);gen.appliesPreferredTrackTransform=true
   var hashes=Set<Int>()
   for (i,t) in clip.timings.enumerated(){
    let result=try await gen.image(at:CMTime(seconds:(t.start+t.end)/2,preferredTimescale:600)),image=NSBitmapImageRep(cgImage:result.image),bytes=image.representation(using:.png,properties:[:])!
    hashes.insert(bytes.hashValue)
    // Compare the actual diagram region at the first/last state, excluding
    // scene titles and subtitles that would hide a static-board regression.
    var boards=[Data]()
    let frameCount=course.sections[id]!.beats[i].frames.count
    for state in 0..<frameCount {
     let amount=(Double(state)+0.7)/Double(frameCount)
     let from=t.frames?[state] ?? t.start
     let to=(state+1<frameCount ? t.frames?[state+1]:nil) ?? t.end
     let seconds=t.frames == nil ? t.start+(t.end-t.start)*amount : from+(to-from)*0.6
     let sample=try await gen.image(at:CMTime(seconds:seconds,preferredTimescale:600))
     guard let crop=sample.image.cropping(to:CGRect(x:40,y:105,width:850,height:440)) else{fatalError("Diagram crop")}
     boards.append(NSBitmapImageRep(cgImage:crop).representation(using:.png,properties:[:])!)
    }
    guard Set(boards).count>1 else{fatalError("Static diagram in \(id) beat \(i)")}

    if ["intro-01-s01","intro-04-s01","basic-01-s06","basic-04-s03","basic-06-s05","basic-07-s02","basic-07-s05","basic-09-s02","advanced-01-s03","advanced-04-s06","advanced-09-s03","advanced-10-s03"].contains(id) && i==clip.timings.count/2 {try bytes.write(to:shots.appendingPathComponent(id+".png"))}
   }
   guard hashes.count==clip.timings.count else{fatalError("Repeated static beat picture: "+id)}
   let reader=try AVAssetReader(asset:asset),out=AVAssetReaderTrackOutput(track:audio[0],outputSettings:[AVFormatIDKey:kAudioFormatLinearPCM,AVLinearPCMIsFloatKey:true,AVLinearPCMBitDepthKey:32,AVLinearPCMIsBigEndianKey:false,AVLinearPCMIsNonInterleaved:false]);reader.timeRange=CMTimeRange(start:.zero,duration:CMTime(seconds:4,preferredTimescale:600));reader.add(out);guard reader.startReading() else{throw reader.error!}
   var energy=0.0,count=0
   while let sample=out.copyNextSampleBuffer(){if let block=CMSampleBufferGetDataBuffer(sample){let length=CMBlockBufferGetDataLength(block);var samples=[Float](repeating:0,count:length/4);_ = samples.withUnsafeMutableBytes{CMBlockBufferCopyDataBytes(block,atOffset:0,dataLength:length,destination:$0.baseAddress!)};for n in samples{energy+=Double(n*n)};count+=samples.count}}
   guard count>0 && sqrt(energy/Double(count))>0.0001 else{fatalError("Silent audio: "+id)}
   print("PASS \(id): \(clip.timings.count) changing scenes, audio, duration")
  }
 }
}
