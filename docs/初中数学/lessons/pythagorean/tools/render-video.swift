import AppKit
import AVFoundation
import CoreVideo
import Foundation

struct Job: Decodable { var scene:Int; var phase:String; var title:String; var sentences:[String]; var formulas:[String]; var audio:String; var output:String; var silent:String }
let blue=NSColor(calibratedRed:0.40,green:0.81,blue:0.98,alpha:1)
let gold=NSColor(calibratedRed:0.96,green:0.81,blue:0.41,alpha:1)
let pink=NSColor(calibratedRed:0.95,green:0.55,blue:0.72,alpha:1)
let white=NSColor(calibratedRed:0.89,green:0.94,blue:1,alpha:1)
let gray=NSColor(calibratedRed:0.43,green:0.53,blue:0.64,alpha:1)
typealias P = CGPoint
func p(_ x:Double,_ y:Double)->P {P(x:x,y:y)}
func text(_ s:String,_ x:Double,_ y:Double,_ w:Double,_ h:Double,_ size:Double,_ color:NSColor=white){let para=NSMutableParagraphStyle();para.lineBreakMode = .byWordWrapping;para.lineSpacing=6;(s as NSString).draw(in:NSRect(x:x,y:y,width:w,height:h),withAttributes:[.font:NSFont.systemFont(ofSize:size,weight:.medium),.foregroundColor:color,.paragraphStyle:para])}
func line(_ c:CGContext,_ ps:[P],_ color:NSColor=white,_ dash:Bool=false){c.setStrokeColor(color.cgColor);c.setLineWidth(2);c.setLineDash(phase:0,lengths:dash ? [6,5]:[]);c.beginPath();c.addLines(between:ps);c.strokePath();c.setLineDash(phase:0,lengths:[])}
func poly(_ c:CGContext,_ ps:[P],_ color:NSColor){c.setFillColor(color.withAlphaComponent(0.15).cgColor);c.setStrokeColor(color.cgColor);c.setLineWidth(2);c.beginPath();c.addLines(between:ps);c.closePath();c.drawPath(using:.fillStroke)}
func label(_ s:String,_ pt:P,_ color:NSColor=white){
 let font=NSFont.systemFont(ofSize:19,weight:.medium),size=(s as NSString).size(withAttributes:[.font:font])
 text(s,pt.x-size.width/2,pt.y-12,size.width+2,34,19,color)
}
// Derive every length label from the segment it describes, including during motion.
func segmentLabel(_ c:CGContext,_ a:P,_ b:P,_ s:String,_ color:NSColor=white,_ offset:Double=24,_ dimension:Bool=false){
 let dx=b.x-a.x,dy=b.y-a.y,length=hypot(dx,dy)
 guard length>0.000001 else{return}
 let nx = -dy/length,ny=dx/length,m=p((a.x+b.x)/2,(a.y+b.y)/2),at=p(m.x+nx*offset,m.y+ny*offset)
 if dimension {
  let u=p(a.x+nx*offset,a.y+ny*offset),v=p(b.x+nx*offset,b.y+ny*offset)
  line(c,[a,u,v,b],color.withAlphaComponent(0.5))
 }else{line(c,[m,p(at.x-nx*(offset>0 ? 10:-10),at.y-ny*(offset>0 ? 10:-10))],color.withAlphaComponent(0.65))}
 let size=(s as NSString).size(withAttributes:[.font:NSFont.systemFont(ofSize:19,weight:.medium)])
 c.setFillColor(NSColor(calibratedRed:0.03,green:0.055,blue:0.095,alpha:1).cgColor)
 c.fill(CGRect(x:at.x-size.width/2-3,y:at.y-12,width:size.width+6,height:26))
 label(s,at,color)
}
func geom(_ c:CGContext,_ job:Job,_ t:Double,_ sentence:Int){
 let explain=job.phase=="explanation", smooth=t*t*(3-2*t)
 c.saveGState();c.translateBy(x:65,y:88);c.scaleBy(x:0.85,y:0.85)
 switch job.scene {
 case 1:
  if sentence < (explain ? 1:2) {
   let x=130.0,y=65.0,cell=80.0
   for row in 0..<3 {for col in 0..<3 {
    let px=x+Double(col)*cell,py=y+Double(row)*cell
    poly(c,[p(px,py),p(px+cell,py),p(px+cell,py+cell),p(px,py+cell)],blue)
    text("1 cm²",px+10,py+28,75,32,17,blue)
   }}
   segmentLabel(c,p(x,y),p(x+240,y),"3 cm",blue,-30,true)
   text(explain ? "3 行 × 每行 3 格 = 9 cm²":"3 行，每行 3 个小方格",110,325,440,45,24,white)
  } else {
   c.saveGState();c.translateBy(x:0,y:30)
   let O=p(210,245),A=p(330,245),B=p(210,85)
   poly(c,[O,A,p(330,365),p(210,365)],blue);poly(c,[O,B,p(50,85),p(50,245)],gold);poly(c,[A,B,p(370,-35),p(490,125)],pink)
   line(c,[O,A,B,O]);line(c,[p(210,230),p(225,230),p(225,245)],gray)
   segmentLabel(c,O,A,"3 cm",blue,20);segmentLabel(c,O,B,"4 cm",gold,25);segmentLabel(c,A,B,"c cm",pink,25)
   text(explain ? "9 cm²":"面积？",235,295,110,32,22,blue)
   text(explain ? "16 cm²":"面积？",85,150,120,32,22,gold)
   text(explain ? "c² cm²":"面积？",320,65,150,32,22,pink)
   text("数值未知",335,103,130,30,17,pink)
   c.restoreGState()
  }
 case 2:
  let x=150.0,y=65.0,a=100.0,b=140.0,L=a+b,pack=min(1,t*2)
  let tris=[[p(0,0),p(a,0),p(0,b)],[p(L,0),p(L,a),p(a,0)],[p(L,L),p(b,L),p(L,a)],[p(0,L),p(0,b),p(b,L)]]
  let shifts=[p(-45,-35),p(45,-35),p(45,35),p(-45,35)]
  let moved=(0..<4).map{i in tris[i].map{p(x+$0.x+shifts[i].x*(1-pack),y+$0.y+shifts[i].y*(1-pack))}}
  for i in 0..<4 {poly(c,moved[i],i%2==0 ? blue:gold)}
  if explain && pack==1 {poly(c,[p(x+a,y),p(x+L,y+a),p(x+b,y+L),p(x,y+b)],pink);label("c²",p(x+L/2,y+L/2),pink)}
  segmentLabel(c,moved[0][0],moved[0][1],"a",blue,-24);segmentLabel(c,moved[1][2],moved[1][0],"b",gold,-24)
  if pack==1 {segmentLabel(c,p(x,y+L),p(x+L,y+L),"a+b",white,30,true)}
 case 3:
  let theta=(explain ? 90.0:90-35*sin(t*Double.pi))*Double.pi/180,O=p(210,300),A=p(450,300),B=p(210+180*cos(theta),300-180*sin(theta))
  poly(c,[O,A,B],gray);line(c,[O,A],gold);line(c,[O,B],blue);line(c,[A,B],pink);segmentLabel(c,O,A,"4",gold,24);segmentLabel(c,O,B,"3",blue,-24);segmentLabel(c,A,B,"c",pink,24);label(String(format:"%.0f°",theta*180/Double.pi),p(235,280))
 case 4:
  let offset=explain ? 270*(1-smooth):270
  for dx in [0.0,offset] {let O=p(40+dx,290),A=p(220+dx,290),B=p(40+dx,215);poly(c,[O,A,B],dx==0 ? blue:gold);segmentLabel(c,O,A,"12",gold,24);segmentLabel(c,O,B,"5",blue,-22);segmentLabel(c,A,B,"13",pink,24)}
 case 5:
  let m=explain ? Double(2+min(2,Int(t*3))):2.0,a=m*m-1,b=2*m,k=min(320/b,230/a),O=p(110,320),A=p(110+b*k,320),B=p(110,320-a*k)
  poly(c,[O,A,B],blue);segmentLabel(c,O,B,String(Int(a)),blue,-24);segmentLabel(c,O,A,String(Int(b)),gold,24);segmentLabel(c,A,B,String(Int(m*m+1)),pink,24)
 case 6:
  let O=p(80,295),A=p(340,295),B=p(340,165),q=atan(0.5)*(1-(explain ? smooth:0)),r=sqrt(5)*130,tip=p(80+r*cos(q),295-r*sin(q))
  line(c,[p(35,295),p(510,295)],gray);line(c,[O,A,B],blue);line(c,[O,B],gray,true);line(c,[O,tip],pink);label("O",p(65,320));segmentLabel(c,O,A,"2",blue,30,true);segmentLabel(c,A,B,"1",gold,-28);segmentLabel(c,O,tip,"√5",pink,-24)
 case 7:
  let x=explain ? 3.0:2.0+1.5*smooth,h=sqrt(25-x*x),O=p(100,330),A=p(100+x*55,330),B=p(100,330-h*55)
  line(c,[p(100,30),O,p(490,330)],gray);line(c,[A,B],pink);segmentLabel(c,O,A,String(format:"x = %.1f m",x),blue,30,true);segmentLabel(c,A,B,"5 m",pink,28);segmentLabel(c,O,B,explain ? "h = 4 m":"h",gold,-44,true)
 case 8:
  let x=explain ? 0.5+smooth:0.5, map:(Double,Double)->P={p(150+$0*70,340-$1*70)},O=map(0,0),A=map(3,0),Op=map(0,4),V=map(x,2)
  line(c,[map(-0.6,2),map(4,2)],gray);line(c,[O,V,A],blue);if explain {line(c,[Op,V],pink);line(c,[Op,A],gold,true);label("O′",p(Op.x-15,Op.y-18))};label("O",p(O.x-15,O.y+18));label("A",p(A.x+10,A.y+18));label("P",p(V.x,V.y-20))
 case 9:
  let E=[0.0,4.0/3,0],B=[0.0,3.0,0],C=[5.0,3.0,0],A=[0.0,0.0,0],D=[5.0,0.0,0],F=[1.0,0.0,0],ang=smooth*Double.pi,l=hypot(5,5.0/3),ux=5/l,uy=(5.0/3)/l,vy=B[1]-E[1],dot=vy*uy
  let M=[ux*dot*(1-cos(ang)),E[1]+vy*cos(ang)+uy*dot*(1-cos(ang)),ux*vy*sin(ang)]
  let proj:([Double])->P={p(85+$0[0]*75+$0[2]*15,90+$0[1]*75-$0[2]*50)}
  poly(c,[A,B,C,D].map(proj),gray);line(c,[proj(E),proj(C)],gold,true);poly(c,[proj(E),proj(M),proj(C)],pink)
  for (q,s) in [(A,"A"),(B,"B"),(C,"C"),(D,"D"),(E,"E"),(F,"F")] {let pt=proj(q);label(s,p(pt.x-5,pt.y-18))}
  segmentLabel(c,proj(A),proj(B),"AB = 3",blue,48,true);segmentLabel(c,proj(B),proj(C),"BC = 5",gold,34,true)
 case 10:
  let unfold=min(1,smooth/0.8),k=(1-unfold)*2*Double.pi/12,yaw = -0.3
  func q(_ s:Double,_ h:Double)->P {let u=s-6,x=abs(k)<1e-8 ? u:sin(k*u)/k,z=abs(k)<1e-8 ? 0:(1-cos(k*u))/k;return p(275+31*(x*cos(yaw)+z*sin(yaw)),290-45*h+12*(-x*sin(yaw)+z*cos(yaw)))}
  for j in 0...24 {line(c,[q(Double(j)/2,0),q(Double(j)/2,5)],blue)}
  for h in 0...5 {line(c,(0...96).map{q(Double($0)/8,Double(h))},gray)}
  line(c,(0...120).map{q(Double($0)/10,5*Double($0)/120)},pink);let pa=q(0,0),pb=q(12,5);label("A",p(pa.x,pa.y+25));label(unfold<0.01 ? "B":"B′",p(pb.x+12,pb.y-10))
  if unfold==1 {segmentLabel(c,q(0,0),q(12,0),"12 m",blue,32,true);segmentLabel(c,q(12,0),q(12,5),"5 m",gold,30,true)}
 case 11:
  let A=p(100,55),B=p(225,355),C=p(225,55),D=p(180,115);poly(c,[A,B,C,D],blue);if explain {line(c,[A,C],pink,true);segmentLabel(c,A,C,"AC = 5",pink,-24)}
  for (pt,s) in [(A,"A"),(B,"B"),(C,"C"),(D,"D")] {label(s,p(pt.x-5,pt.y-20))};segmentLabel(c,A,D,"4",blue,-12);segmentLabel(c,D,C,"3",gold,-12);segmentLabel(c,C,B,"BC = 12",gold,-46);segmentLabel(c,A,B,"AB = 13",white,36)
 default:
  for (i,s) in ["面积与角","拼图证明","勾股定理","构造 + 全等","逆定理"].enumerated(){let y=25.0+Double(i)*68;c.setFillColor(blue.withAlphaComponent(0.12).cgColor);c.fill(CGRect(x:140,y:y,width:260,height:46));text(s,155,y+7,250,42,23,i%2==0 ? blue:gold);if i<4 {text("↓",260,y+42,40,30,20)}}
 }
 c.restoreGState()
}
@main struct Render {
 static func main() async throws {
  let job=try JSONDecoder().decode(Job.self,from:Data(contentsOf:URL(fileURLWithPath:CommandLine.arguments[1])))
  let audio=AVURLAsset(url:URL(fileURLWithPath:job.audio)),audioDuration=try await audio.load(.duration),seconds=CMTimeGetSeconds(audioDuration)
  guard seconds>0.5 else {fatalError("Empty narration: \(job.audio)")}
  let fps:Int32=12,width=960,height=540,duration=seconds+0.6,total=Int(ceil(duration*Double(fps)))
  let temp=URL(fileURLWithPath:job.silent),output=URL(fileURLWithPath:job.output)
  try? FileManager.default.removeItem(at:temp);try? FileManager.default.removeItem(at:output)
  let writer=try AVAssetWriter(outputURL:temp,fileType:.mp4)
  let input=AVAssetWriterInput(mediaType:.video,outputSettings:[AVVideoCodecKey:AVVideoCodecType.h264,AVVideoWidthKey:width,AVVideoHeightKey:height,AVVideoCompressionPropertiesKey:[AVVideoAverageBitRateKey:550000,AVVideoMaxKeyFrameIntervalKey:24,AVVideoProfileLevelKey:AVVideoProfileLevelH264MainAutoLevel]])
  input.expectsMediaDataInRealTime=false
  let adapter=AVAssetWriterInputPixelBufferAdaptor(assetWriterInput:input,sourcePixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32ARGB,kCVPixelBufferWidthKey as String:width,kCVPixelBufferHeightKey as String:height,kCVPixelBufferCGImageCompatibilityKey as String:true,kCVPixelBufferCGBitmapContextCompatibilityKey as String:true])
  writer.add(input);guard writer.startWriting() else {throw writer.error!};writer.startSession(atSourceTime:.zero)
  let weights=job.sentences.map{Double($0.count)},sum=weights.reduce(0,+)
  for frame in 0..<total {
   while !input.isReadyForMoreMediaData {if writer.status == .failed {throw writer.error!};try await Task.sleep(nanoseconds:1_000_000)}
   try autoreleasepool {
    var buffer:CVPixelBuffer?;guard CVPixelBufferPoolCreatePixelBuffer(nil,adapter.pixelBufferPool!,&buffer)==kCVReturnSuccess,let pixel=buffer else {fatalError("Pixel buffer")}
    CVPixelBufferLockBaseAddress(pixel,[]);defer{CVPixelBufferUnlockBaseAddress(pixel,[])}
    let ctx=CGContext(data:CVPixelBufferGetBaseAddress(pixel),width:width,height:height,bitsPerComponent:8,bytesPerRow:CVPixelBufferGetBytesPerRow(pixel),space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.noneSkipFirst.rawValue)!
    ctx.translateBy(x:0,y:Double(height));ctx.scaleBy(x:1,y:-1);NSGraphicsContext.saveGraphicsState();NSGraphicsContext.current=NSGraphicsContext(cgContext:ctx,flipped:true);defer{NSGraphicsContext.restoreGraphicsState()}
    ctx.setFillColor(NSColor(calibratedRed:0.03,green:0.055,blue:0.095,alpha:1).cgColor);ctx.fill(CGRect(x:0,y:0,width:width,height:height))
    let t=min(1,Double(frame)/Double(fps)/seconds)
    text(String(format:"%02d / 12",job.scene)+"  ·  "+job.title,32,22,880,60,29,white)
    line(ctx,[p(30,80),p(930,80)],gray)
    let fraction=t*sum;var accumulated=0.0,index=0
    for (i,w) in weights.enumerated(){accumulated+=w;index=i;if fraction<=accumulated {break}}
    geom(ctx,job,t,index)
    text(job.phase=="intro" ? "观察 · 预测":"推理 · 核对",640,125,280,50,25,gold)
    let fi=min(job.formulas.count-1,index)
    text(job.phase=="intro" ? "先提出你的解释\n\n视频结束后暂停\n提交答案再继续":job.formulas[fi],640,185,285,230,24,blue)
    ctx.setFillColor(NSColor(calibratedWhite:0.08,alpha:1).cgColor);ctx.fill(CGRect(x:18,y:443,width:924,height:80))
    text(job.sentences[index],35,451,890,75,22,white)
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
