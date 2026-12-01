import AppKit
import AVFoundation
import CoreVideo
import Foundation
struct Timing:Decodable {var start:Double;var end:Double}
struct Node:Decodable {var id:String;var label:String;var x:Double;var y:Double;var tone:String}
struct Edge:Decodable {var source:String;var target:String;var label:String;var directed:Bool?}
struct Frame:Decodable {var caption:String;var nodes:[Node];var edges:[Edge]}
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
func draw(_ c:CGContext,_ job:Job,_ index:Int,_ amount:Double){
 let beat=job.beats[index],scaled=min(Double(beat.frames.count)-0.001,max(0,amount)*Double(beat.frames.count)),fi=Int(scaled),frame=beat.frames[fi]
 let previous=fi>0 ? beat.frames[fi-1] : (index>0 ? job.beats[index-1].frames.last! : frame)
 let ease=min(1,(scaled-Double(fi))*4),t=ease*ease*(3-2*ease)
 func pos(_ n:Node)->CGPoint {let old=previous.nodes.first(where:{$0.id==n.id}) ?? n;return CGPoint(x:48+(old.x+(n.x-old.x)*t)*8.2,y:115+(old.y+(n.y-old.y)*t)*4.6)}
 for (edgeIndex,edge) in frame.edges.enumerated() {
  guard let from=frame.nodes.first(where:{$0.id==edge.source}),let to=frame.nodes.first(where:{$0.id==edge.target}) else{continue}
  let a=pos(from),b=pos(to),dx=b.x-a.x,dy=b.y-a.y,len=max(1,hypot(dx,dy)),ux=dx/len,uy=dy/len
  if edge.source==edge.target {
   let start=CGPoint(x:a.x+70,y:a.y-35),end=CGPoint(x:a.x+100,y:a.y-8)
   c.setStrokeColor(gray.cgColor);c.setLineWidth(2);c.move(to:start);c.addCurve(to:end,control1:CGPoint(x:a.x+135,y:a.y-110),control2:CGPoint(x:a.x+185,y:a.y-25));c.strokePath()
   if edge.directed != false {line(c,end,CGPoint(x:end.x+12,y:end.y-9),gray);line(c,end,CGPoint(x:end.x+15,y:end.y+3),gray)}
   text(edge.label,a.x+95,a.y-92,110,35,17,gold);continue
  }
  // Clip edges at the box boundary so arrowheads remain outside the nodes.
  let clearance=min(103/max(abs(ux),0.0001),38/max(abs(uy),0.0001))
  let start=CGPoint(x:a.x+ux*clearance,y:a.y+uy*clearance),end=CGPoint(x:b.x-ux*clearance,y:b.y-uy*clearance),tip=CGPoint(x:start.x+(end.x-start.x)*min(1,ease*1.5),y:start.y+(end.y-start.y)*min(1,ease*1.5))
  let peers=frame.edges.indices.filter{ let e=frame.edges[$0];return (e.source==edge.source && e.target==edge.target)||(e.source==edge.target && e.target==edge.source) }
  let bend=peers.count>1 ? (Double(peers.firstIndex(of:edgeIndex)!)-Double(peers.count-1)/2)*60*(edge.source<edge.target ? 1.0 : -1.0) : 0
  let control=CGPoint(x:(start.x+tip.x)/2-uy*bend,y:(start.y+tip.y)/2+ux*bend)
  c.setStrokeColor(gray.cgColor);c.setLineWidth(2);c.move(to:start);c.addQuadCurve(to:tip,control:control);c.strokePath()
  let tx=tip.x-control.x,ty=tip.y-control.y,tl=max(1,hypot(tx,ty)),vx=tx/tl,vy=ty/tl
  if edge.directed != false {line(c,tip,CGPoint(x:tip.x-vx*12+vy*6,y:tip.y-vy*12-vx*6),gray);line(c,tip,CGPoint(x:tip.x-vx*12-vy*6,y:tip.y-vy*12+vx*6),gray)}
  if !edge.label.isEmpty {
   let labelWidth=Double((edge.label as NSString).size(withAttributes:[.font:NSFont.systemFont(ofSize:17,weight:.medium)]).width)
   let x=(a.x+b.x)/2-uy*bend/2-labelWidth/2,y=(a.y+b.y)/2+ux*bend/2-25
   c.setFillColor(NSColor(calibratedRed:0.03,green:0.055,blue:0.095,alpha:1).cgColor);c.fill(CGRect(x:x-3,y:y,width:labelWidth+6,height:23))
   text(edge.label,x,y,labelWidth+2,40,17,gold)
  }
 }
 for node in frame.nodes {
  let p=pos(node),col=color(node.tone),rect=CGRect(x:p.x-100,y:p.y-35,width:200,height:70)
  c.setFillColor(NSColor(calibratedRed:0.045,green:0.09,blue:0.15,alpha:1).cgColor);c.setStrokeColor(col.cgColor);c.setLineWidth(2.5)
  let path=CGPath(roundedRect:rect,cornerWidth:12,cornerHeight:12,transform:nil);c.addPath(path);c.drawPath(using:.fillStroke)
  text(node.label,p.x-88,p.y-27,180,65,node.label.count>14 ? 18:22,col)
 }
 text(frame.caption,50,565,800,50,24,gold)
 text("\(index+1) / \(job.beats.count) · \(beat.title)",920,130,310,80,25,gold)
 text(beat.screen,920,235,310,250,23,blue)
 text("状态 \(fi+1) / \(beat.frames.count)",920,515,310,45,19,gray)
 // Caption chunks preserve every narration character instead of overflowing the video frame.
 let chars=Array(beat.narration),chunk=72,count=max(1,Int(ceil(Double(chars.count)/Double(chunk)))),part=min(count-1,Int(amount*Double(count))),start=part*chunk,end=min(chars.count,start+chunk)
 text(String(chars[start..<end]),42,633,1196,76,25,white)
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
