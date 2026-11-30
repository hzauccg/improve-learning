import AppKit
import AVFoundation
import Foundation
@main struct CheckMedia {
 static func main() async throws {
  let root=URL(fileURLWithPath:CommandLine.arguments[1]),files=try FileManager.default.contentsOfDirectory(at:root,includingPropertiesForKeys:nil).filter{$0.pathExtension=="mp4"}.sorted{$0.lastPathComponent<$1.lastPathComponent}
  guard files.count==24 else{fatalError("Expected 24 clips")}
  for url in files {
   let asset=AVURLAsset(url:url),v=try await asset.loadTracks(withMediaType:.video),a=try await asset.loadTracks(withMediaType:.audio)
   guard v.count==1 && a.count==1 else{fatalError("Missing tracks")}
   let size=try await v[0].load(.naturalSize),duration=try await asset.load(.duration)
   guard size.width==960 && size.height==540 && CMTimeGetSeconds(duration)>2 else{fatalError("Wrong dimensions/duration")}
   let generator=AVAssetImageGenerator(asset:asset);generator.appliesPreferredTrackTransform=true
   let result=try await generator.image(at:CMTime(seconds:CMTimeGetSeconds(duration)*0.5,preferredTimescale:600))
   if ["s01-intro.mp4","s02-explanation.mp4","s10-explanation.mp4"].contains(url.lastPathComponent){let image=NSBitmapImageRep(cgImage:result.image);try image.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:"/private/tmp/pythagorean-video-build/final-"+url.deletingPathExtension().lastPathComponent+".png"))}
   let reader=try AVAssetReader(asset:asset),out=AVAssetReaderTrackOutput(track:a[0],outputSettings:[AVFormatIDKey:kAudioFormatLinearPCM,AVLinearPCMIsFloatKey:true,AVLinearPCMBitDepthKey:32,AVLinearPCMIsBigEndianKey:false,AVLinearPCMIsNonInterleaved:false])
   reader.add(out);guard reader.startReading() else{throw reader.error!}
   var energy=0.0,count=0
   while let sample=out.copyNextSampleBuffer(){if let block=CMSampleBufferGetDataBuffer(sample){let length=CMBlockBufferGetDataLength(block);var samples=[Float](repeating:0,count:length/4);_ = samples.withUnsafeMutableBytes{CMBlockBufferCopyDataBytes(block,atOffset:0,dataLength:length,destination:$0.baseAddress!)};for n in samples{energy+=Double(n*n)};count+=samples.count}}
   guard reader.status == .completed && count>0 && sqrt(energy/Double(count))>0.0001 else{fatalError("Empty or silent audio: "+url.lastPathComponent)}
   print("PASS \(url.lastPathComponent): 960x540, decodable picture, non-silent narration")
  }
 }
}
