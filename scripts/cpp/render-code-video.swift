import AppKit
import AVFoundation
import CoreVideo
import Foundation
struct Timing:Decodable {var start:Double;var end:Double;var frames:[Double]?}
struct Node:Decodable {var id:String;var label:String;var x:Double;var y:Double;var tone:String}
struct Edge:Decodable {var source:String;var target:String;var label:String;var directed:Bool?}
struct Frame:Decodable {var caption:String;var listing:String;var listing_label:String;var active:[Int];var values:[String];var console:String;var narration:String}
struct Beat:Decodable {var title:String;var narration:String;var screen:String;var frames:[Frame]}
struct Job:Decodable {var title:String;var beats:[Beat];var timings:[Timing];var audio:String;var output:String;var silent:String}
let white=NSColor(calibratedRed:0.89,green:0.94,blue:1,alpha:1)
let gray=NSColor(calibratedRed:0.43,green:0.53,blue:0.64,alpha:1)
let blue=NSColor(calibratedRed:0.40,green:0.81,blue:0.98,alpha:1)
let gold=NSColor(calibratedRed:0.96,green:0.81,blue:0.41,alpha:1)
let pink=NSColor(calibratedRed:0.95,green:0.55,blue:0.72,alpha:1)
func color(_ name:String)->NSColor {switch name {case "gold":return gold;case "pink":return pink;case "gray":return gray;default:return blue}}
func text(_ s:String,_ x:Double,_ y:Double,_ w:Double,_ h:Double,_ size:Double,_ color:NSColor=white){let para=NSMutableParagraphStyle();para.lineBreakMode = .byWordWrapping;para.lineSpacing=5;(s as NSString).draw(in:NSRect(x:x,y:y,width:w,height:h),withAttributes:[.font:NSFont.systemFont(ofSize:size,weight:.medium),.foregroundColor:color,.paragraphStyle:para])}
func line(_ c:CGContext,_ a:CGPoint,_ b:CGPoint,_ color:NSColor){c.setStrokeColor(color.cgColor);c.setLineWidth(2);c.move(to:a);c.addLine(to:b);c.strokePath()}
// The code and console are shared with the browser's code walkthrough view.
func mono(_ s:String,_ x:Double,_ y:Double,_ w:Double,_ h:Double,_ size:Double,_ col:NSColor=white){
 let p=NSMutableParagraphStyle();p.lineBreakMode = .byWordWrapping;p.lineSpacing=4
 (s as NSString).draw(in:NSRect(x:x,y:y,width:w,height:h),withAttributes:[.font:NSFont.monospacedSystemFont(ofSize:size,weight:.medium),.foregroundColor:col,.paragraphStyle:p])
}
func fitted(_ s:String,_ x:Double,_ y:Double,_ w:Double,_ h:Double,_ initial:Double,_ col:NSColor=white,_ monospaced:Bool=false){
 let p=NSMutableParagraphStyle();p.lineBreakMode = .byWordWrapping;p.lineSpacing=3
 var size=initial
 while size>12 {
  let font=monospaced ? NSFont.monospacedSystemFont(ofSize:size,weight:.medium):NSFont.systemFont(ofSize:size,weight:.medium)
  let rect=(s as NSString).boundingRect(with:NSSize(width:w,height:10000),options:[.usesLineFragmentOrigin,.usesFontLeading],attributes:[.font:font,.paragraphStyle:p])
  if rect.height<=h {break};size-=1
 }
 let font=monospaced ? NSFont.monospacedSystemFont(ofSize:size,weight:.medium):NSFont.systemFont(ofSize:size,weight:.medium)
 (s as NSString).draw(in:NSRect(x:x,y:y,width:w,height:h),withAttributes:[.font:font,.foregroundColor:col,.paragraphStyle:p])
}
func panel(_ c:CGContext,_ x:Double,_ y:Double,_ w:Double,_ h:Double){
 c.setFillColor(NSColor(calibratedRed:0.055,green:0.105,blue:0.17,alpha:1).cgColor)
 c.addPath(CGPath(roundedRect:CGRect(x:x,y:y,width:w,height:h),cornerWidth:12,cornerHeight:12,transform:nil));c.fillPath()
}
func draw(_ c:CGContext,_ job:Job,_ index:Int,_ amount:Double){
 let beat=job.beats[index],timing=job.timings[index],elapsed=timing.start+amount*(timing.end-timing.start)
 let fi=timing.frames?.lastIndex(where:{$0<=elapsed}) ?? 0,frame=beat.frames[fi]
 text("\(index+1) / \(job.beats.count) · \(beat.title)",42,108,1180,45,28,gold)
 text(frame.listing_label,54,158,780,32,21,blue)
 panel(c,40,198,790,370)
 let lines=frame.listing.components(separatedBy:"\n")
 for (i,code) in lines.enumerated(){
  let y=212+Double(i)*34,active=frame.active.contains(i+1)
  if active {c.setFillColor(NSColor(calibratedRed:0.25,green:0.23,blue:0.13,alpha:1).cgColor);c.fill(CGRect(x:48,y:y-2,width:774,height:33))}
  mono(String(i+1),55,y,35,33,21,active ? gold:gray)
  let measured=(code as NSString).size(withAttributes:[.font:NSFont.monospacedSystemFont(ofSize:23,weight:.medium)]).width
  let codeSize=max(16,min(23,23*720/max(1,measured)))
  mono(code,100,y,720,34,codeSize,active ? gold:white)
 }
 text("执行状态",870,158,355,35,21,blue)
 panel(c,855,198,385,170)
 for (i,value) in frame.values.enumerated(){fitted(value,874,211+Double(i)*37,350,36,21,i==0 ? gold:white)}
 text("输出 / 构建反馈",870,386,355,35,21,blue)
 panel(c,855,426,385,142);fitted(frame.console,874,442,350,116,22,white,true)
 text(frame.caption,42,580,1190,44,23,gold)
 // Use the active frame's speech, not equally divided paragraphs.
 let parts=beat.frames.count
 // Captions are supplied separately for each precisely timed frame via the job.
 let frameStart=timing.frames?[fi] ?? timing.start
 let frameEnd=(fi+1<parts ? timing.frames?[fi+1]:nil) ?? timing.end
 let local=max(0,min(0.999,(elapsed-frameStart)/max(0.01,frameEnd-frameStart)))
 let spoken=Array(frame.narration),chunk=72,count=max(1,Int(ceil(Double(spoken.count)/Double(chunk)))),part=min(count-1,Int(local*Double(count))),a=part*chunk,b=min(spoken.count,a+chunk)
 text(String(spoken[a..<b]),42,633,1196,76,25,white)
}
@main struct Render {
 static func main() async throws {
  let job=try JSONDecoder().decode(Job.self,from:Data(contentsOf:URL(fileURLWithPath:CommandLine.arguments[1])))
  let audio=AVURLAsset(url:URL(fileURLWithPath:job.audio)),audioDuration=try await audio.load(.duration),seconds=CMTimeGetSeconds(audioDuration)
  guard seconds>0.5 else {fatalError("Empty narration: \(job.audio)")}
  let fps:Int32=12,width=1280,height=720,duration=seconds+0.6,total=Int(ceil(duration*Double(fps)))
  let temp=URL(fileURLWithPath:job.silent),output=URL(fileURLWithPath:job.output)
  try? FileManager.default.removeItem(at:temp);try? FileManager.default.removeItem(at:output)
  let writer=try AVAssetWriter(outputURL:temp,fileType:.mp4)
  let input=AVAssetWriterInput(mediaType:.video,outputSettings:[AVVideoCodecKey:AVVideoCodecType.h264,AVVideoWidthKey:width,AVVideoHeightKey:height,AVVideoCompressionPropertiesKey:[AVVideoAverageBitRateKey:800000,AVVideoMaxKeyFrameIntervalKey:24,AVVideoProfileLevelKey:AVVideoProfileLevelH264MainAutoLevel]])
  input.expectsMediaDataInRealTime=false
  let adapter=AVAssetWriterInputPixelBufferAdaptor(assetWriterInput:input,sourcePixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32ARGB,kCVPixelBufferWidthKey as String:width,kCVPixelBufferHeightKey as String:height,kCVPixelBufferCGImageCompatibilityKey as String:true,kCVPixelBufferCGBitmapContextCompatibilityKey as String:true])
  writer.add(input);guard writer.startWriting() else {throw writer.error!};writer.startSession(atSourceTime:.zero)
  guard job.timings.count==job.beats.count else{fatalError("Incomplete timeline")}
  for frame in 0..<total {
   while !input.isReadyForMoreMediaData {if writer.status == .failed {throw writer.error!};try await Task.sleep(nanoseconds:1_000_000)}
   try autoreleasepool {
    var buffer:CVPixelBuffer?;guard CVPixelBufferPoolCreatePixelBuffer(nil,adapter.pixelBufferPool!,&buffer)==kCVReturnSuccess,let pixel=buffer else {fatalError("Pixel buffer")}
    CVPixelBufferLockBaseAddress(pixel,[]);defer{CVPixelBufferUnlockBaseAddress(pixel,[])}
    let ctx=CGContext(data:CVPixelBufferGetBaseAddress(pixel),width:width,height:height,bitsPerComponent:8,bytesPerRow:CVPixelBufferGetBytesPerRow(pixel),space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.noneSkipFirst.rawValue)!
    ctx.translateBy(x:0,y:Double(height));ctx.scaleBy(x:1,y:-1);NSGraphicsContext.saveGraphicsState();NSGraphicsContext.current=NSGraphicsContext(cgContext:ctx,flipped:true);defer{NSGraphicsContext.restoreGraphicsState()}
    ctx.setFillColor(NSColor(calibratedRed:0.03,green:0.055,blue:0.095,alpha:1).cgColor);ctx.fill(CGRect(x:0,y:0,width:width,height:height))
    let elapsed=Double(frame)/Double(fps)
    let index=job.timings.lastIndex(where:{$0.start<=elapsed}) ?? 0
    let timing=job.timings[index],t=max(0,min(1,(elapsed-timing.start)/max(0.01,timing.end-timing.start)))
    text(job.title,40,20,1200,65,32,white)
    line(ctx,CGPoint(x:35,y:90),CGPoint(x:1240,y:90),gray)
    draw(ctx,job,index,t)
    guard adapter.append(pixel,withPresentationTime:CMTime(value:Int64(frame),timescale:fps)) else {throw writer.error!}
   }
  }
  input.markAsFinished();await writer.finishWriting();guard writer.status == .completed else {throw writer.error!}
  let composition=AVMutableComposition(),videoAsset=AVURLAsset(url:temp)
  let vtrack=try await videoAsset.loadTracks(withMediaType:.video).first!,atrack=try await audio.loadTracks(withMediaType:.audio).first!
  let v=composition.addMutableTrack(withMediaType:.video,preferredTrackID:kCMPersistentTrackID_Invalid)!,a=composition.addMutableTrack(withMediaType:.audio,preferredTrackID:kCMPersistentTrackID_Invalid)!
  try v.insertTimeRange(CMTimeRange(start:.zero,duration:CMTime(seconds:duration,preferredTimescale:600)),of:vtrack,at:.zero)
  try a.insertTimeRange(CMTimeRange(start:.zero,duration:audioDuration),of:atrack,at:.zero)
  let export=AVAssetExportSession(asset:composition,presetName:AVAssetExportPresetHighestQuality)!
  export.shouldOptimizeForNetworkUse=true
  try await export.export(to:output,as:.mp4)
  let result=AVURLAsset(url:output);let d=try await result.load(.duration),vs=try await result.loadTracks(withMediaType:.video),aus=try await result.loadTracks(withMediaType:.audio)
  guard vs.count==1 && aus.count==1 else {fatalError("Missing video/audio")}
  print(String(format:"%.3f",CMTimeGetSeconds(d)))
 }
}
