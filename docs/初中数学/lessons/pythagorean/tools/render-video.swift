import AppKit
import AVFoundation
import CoreVideo
import Foundation

struct Timing: Decodable { var start:Double; var end:Double }
struct Job: Decodable { var cues:[String]; var timings:[Timing]; var scene:Int; var phase:String; var title:String; var sentences:[String]; var formulas:[String]; var audio:String; var output:String; var silent:String }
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
func lerp(_ a:P,_ b:P,_ t:Double)->P {p(a.x+(b.x-a.x)*t,a.y+(b.y-a.y)*t)}
func trace(_ c:CGContext,_ a:P,_ b:P,_ color:NSColor,_ t:Double){line(c,[a,lerp(a,b,max(0,min(1,t)))],color)}
func rightMark(_ c:CGContext,_ o:P,_ u:P,_ v:P){line(c,[p(o.x+u.x*13,o.y+u.y*13),p(o.x+(u.x+v.x)*13,o.y+(u.y+v.y)*13),p(o.x+v.x*13,o.y+v.y*13)],gray)}
func triangle(_ c:CGContext,_ o:P,_ a:P,_ b:P,_ la:String,_ lb:String,_ lc:String,_ mark:Bool=true){
 poly(c,[o,a,b],gray);line(c,[o,a],gold);line(c,[o,b],blue);line(c,[a,b],pink)
 if !la.isEmpty {segmentLabel(c,o,a,la,gold,24)}
 if !lb.isEmpty {segmentLabel(c,o,b,lb,blue,-25)}
 if !lc.isEmpty {segmentLabel(c,a,b,lc,pink,25)}
 if mark{rightMark(c,o,p(1,0),p(0,-1))}
}
func geom(_ c:CGContext,_ job:Job,_ t:Double,_ sentence:Int){
 let cue=job.cues[sentence],u=max(0,min(1,(t-0.08)/0.72)),ease=u*u*(3-2*u)
 c.saveGState();c.translateBy(x:65,y:88);c.scaleBy(x:0.85,y:0.85)
 switch job.scene {
 case 1:
  if cue.hasPrefix("grid") {
   let x=130.0,y=65.0,cell=80.0,count=cue=="grid_count" ? Int(ceil(u*9)):9
   for row in 0..<3 {for col in 0..<3 {let px=x+Double(col)*cell,py=y+Double(row)*cell
    poly(c,[p(px,py),p(px+cell,py),p(px+cell,py+cell),p(px,py+cell)],row*3+col<count ? blue:gray)
    if row*3+col<count{text("1 cm²",px+10,py+28,75,32,17,blue)}
   }}
   segmentLabel(c,p(x,y),p(x+240,y),"3 cm",blue,-30,true)
   text(cue=="grid_result" ? "3 × 3 = 9 cm²":"每格 1 cm²，数出总格数",115,325,440,45,24)
  } else {
   c.saveGState();c.translateBy(x:0,y:30)
   let O=p(210,245),A=p(330,245),B=p(210,85),build=cue=="squares_build",amounts=cue=="squares_values" || cue=="squares_sum" || cue=="squares_unknown"
   let ka=build ? min(1,u*3):1,kb=build ? max(0,min(1,u*3-1)):1,kc=build ? max(0,min(1,u*3-2)):1
   poly(c,[O,A,p(A.x,A.y+120*ka),p(O.x,O.y+120*ka)],blue)
   poly(c,[O,B,p(B.x-160*kb,B.y),p(O.x-160*kb,O.y)],gold)
   poly(c,[A,B,p(B.x+160*kc,B.y-120*kc),p(A.x+160*kc,A.y-120*kc)],pink)
   line(c,[O,A,B,O]);rightMark(c,O,p(1,0),p(0,-1))
   segmentLabel(c,O,A,"3 cm",blue,-16);segmentLabel(c,O,B,"4 cm",gold,26);segmentLabel(c,A,B,"c cm",pink,25)
   if ka==1{label(amounts ? "9 cm²":"面积？",p(270,305),blue)}
   if kb==1{label(amounts ? "16 cm²":"面积？",p(125,165),gold)}
   if kc==1{label(amounts ? "c² cm²":"面积？",p(365,75),pink);text("数值未知",330,102,130,30,17,pink)}
   c.restoreGState()
  }
 case 2:
  if cue.hasPrefix("zhao") {
   let outer=[p(0,0),p(4,3),p(1,7),p(-3,4)],inner=[p(0,3),p(1,3),p(1,4),p(0,4)]
   func q(_ pt:P)->P {p(240+42*pt.x,35+42*pt.y)}
   poly(c,outer.map(q),pink)
   for i in 0..<4 {if cue=="zhao_area" || Double(i)<u*4{poly(c,[q(outer[i]),q(outer[(i+1)%4]),q(inner[i])],i%2==0 ? blue:gold)}}
   poly(c,inner.map(q),NSColor.systemGreen);segmentLabel(c,q(outer[0]),q(outer[1]),"c",pink,-25);segmentLabel(c,q(inner[0]),q(inner[1]),"b−a",NSColor.systemGreen,-25)
  }else{
   let x=145.0,y=65.0,a=100.0,b=140.0,L=a+b,pack=cue=="proof_scatter" ? 0:(cue=="proof_pack" ? ease:1)
   let tris=[[p(0,0),p(a,0),p(0,b)],[p(L,0),p(L,a),p(a,0)],[p(L,L),p(b,L),p(L,a)],[p(0,L),p(0,b),p(b,L)]]
   let shifts=[p(-45,-35),p(45,-35),p(45,35),p(-45,35)],moved=(0..<4).map{i in tris[i].map{p(x+$0.x+shifts[i].x*(1-pack),y+$0.y+shifts[i].y*(1-pack))}}
   for i in 0..<4 {poly(c,moved[i],i%2==0 ? blue:gold)}
   segmentLabel(c,moved[0][0],moved[0][1],"a",blue,-24);segmentLabel(c,moved[1][2],moved[1][0],"b",gold,-24)
   if pack==1 {
    let middle=[p(x+a,y),p(x+L,y+a),p(x+b,y+L),p(x,y+b)]
    poly(c,middle,pink)
    if cue=="proof_angles" {let n=hypot(a,b);rightMark(c,middle[0],p(b/n,a/n),p(-a/n,b/n));label("α",p(x+a+35,y+18),gold);label("β",p(x+a-28,y+18),blue);text("180° − α − β = 90°",105,350,470,45,24)}
    else if cue=="proof_pack" {segmentLabel(c,middle[0],middle[1],"c",pink,18)}
    else {label("c²",p(x+L/2,y+L/2),pink);segmentLabel(c,p(x,y+L),p(x+L,y+L),"a+b",white,30,true)}
    if cue=="proof_area" {for i in 0..<4 where Double(i)<u*4 {let m=moved[i];label("ab/2",p((m[0].x+m[1].x+m[2].x)/3,(m[0].y+m[1].y+m[2].y)/3),white)}}
    if cue=="proof_cancel" || cue=="proof_result" {var left=50.0;for piece in ["a² + ","2ab"," + b² = ","2ab"," + c²"] {let w=(piece as NSString).size(withAttributes:[.font:NSFont.systemFont(ofSize:24,weight:.medium)]).width;text(piece,left,352,w+2,45,24);if piece=="2ab" && (cue=="proof_result" || u>0.45){line(c,[p(left,357),p(left+w,379)],pink)};left+=w}}
   }
  }
 case 3:
  let hyp=cue=="roles_hyp" || cue=="roles_subtract",theta=cue=="angle_vary" ? (90-35*sin(u*Double.pi))*Double.pi/180:Double.pi/2
  let o=p(145,310),a=p(hyp ? 145+sqrt(7)*50:345,310),b=p(145+150*cos(theta),310-150*sin(theta))
  triangle(c,o,a,b,hyp ? (cue=="roles_subtract" ? "√7":"x"):"4","3",hyp ? "4":(cue=="roles_legs" || cue=="roles_summary" ? "5":"c"),!cue.hasPrefix("angle_vary"))
  if cue=="angle_vary" {label(String(format:"%.0f°",theta*180/Double.pi),p(175,290),gold)}
  if cue=="roles_invalid" {text("3 不能作斜边：3 < 4",100,55,490,55,27,pink);trace(c,p(160,100),p(460,100),pink,u)}
  if cue=="roles_summary" {text("另一种：4 为斜边，未知边 √7",65,355,520,45,24)}
 case 4:
  let construct=cue=="inverse_construct",overlap=cue=="inverse_overlap" ? ease:(cue=="inverse_general" || cue=="inverse_summary" ? 1:0)
  let o=p(50,290),a=p(230,290),b=p(50,215)
  triangle(c,o,a,b,"12","5","13",false)
  text("待判断：不预设直角",10,145,250,40,20)
  if cue != "inverse_given" {
   let dx=270*(1-overlap),r=p(o.x+dx,o.y),ra=p(a.x+dx,a.y),rb=p(b.x+dx,b.y)
   if construct {trace(c,r,ra,gold,min(1,u*2));trace(c,r,rb,blue,max(0,u*2-1));if u>0.8{rightMark(c,r,p(1,0),p(0,-1))}}
   else {triangle(c,r,ra,rb,"12","5",cue=="inverse_compute" && u<0.6 ? "?":"13")}
   if overlap<0.1{text("对照：主动构造直角",280,145,280,40,20,gold)}
  }
  if cue=="inverse_general" || cue=="inverse_summary" {text("三边对应相等 → 全等 → 对应角相等",20,350,550,60,24)}
 case 5:
  var a=3.0,b=4.0,h=5.0
  if cue=="triples_half" {let k=1-0.5*ease;a*=k;b*=k;h*=k}
  if cue=="triples_double" {let k=1+ease;a*=k;b*=k;h*=k}
  if cue=="triples_generate" {let second=u>0.5;a=second ? 8:5;b=second ? 6:12;h=second ? 10:13}
  let scale=(cue=="triples_half" || cue=="triples_double") ? 48:min(340/b,230/a),o=p(100,315),pa=p(100+b*scale,315),pb=p(100,315-a*scale)
  func fmt(_ n:Double)->String{n==floor(n) ? String(Int(n)):String(format:"%.1f",n)}
  triangle(c,o,pa,pb,fmt(b),fmt(a),fmt(h))
  if cue=="triples_formula" || cue=="triples_difference" || cue=="triples_identity" {text("a=m²−n²    b=2mn    c=m²+n²",50,25,540,50,23);text("正整数 m > n → a、b、c 都为正整数",40,360,550,50,21)}
  if cue=="triples_definition" {text("平方关系 + 三个正整数",85,30,500,50,27,gold)}
 case 6:
  if cue.hasPrefix("grid") {
   let origin=p(90,350),a=p(150,290),b=p(330,50),knee=p(330,290)
   for i in 0...7 {line(c,[p(origin.x+Double(i)*60,35),p(origin.x+Double(i)*60,origin.y)],gray.withAlphaComponent(0.4))}
   for i in 0...5 {line(c,[p(90,origin.y-Double(i)*60),p(510,origin.y-Double(i)*60)],gray.withAlphaComponent(0.4))}
   line(c,[a,b],pink);label("A(1,1)",p(a.x-10,a.y+27));label("B(4,5)",p(b.x+25,b.y-23));trace(c,a,knee,gold,cue=="grid_build" ? min(1,u*2):1);trace(c,knee,b,blue,cue=="grid_build" ? max(0,u*2-1):1)
   if cue=="grid_distance" || u>0.85 {segmentLabel(c,a,knee,"3",gold,24);segmentLabel(c,knee,b,"4",blue,25);rightMark(c,knee,p(-1,0),p(0,-1))}
   if cue=="grid_distance" {segmentLabel(c,a,b,"5",pink,-25)}
  }else{
   let o=p(80,295),a=p(340,295),b=p(340,165),rotation=cue=="root_rotate" ? ease:0,q=atan(0.5)*(1-rotation),r=sqrt(5)*130,tip=p(o.x+r*cos(q),o.y-r*sin(q))
   line(c,[p(35,295),p(510,295)],gray);label("O",p(65,320))
   if cue=="root_base" || cue=="root_build" {text("5 = 2² + 1² ?",120,80,400,60,32,gold);if cue=="root_build"{trace(c,o,a,gold,u);trace(c,a,b,blue,u)}}
   else {line(c,[o,a],gold);line(c,[a,b],blue);line(c,[o,b],gray,true);rightMark(c,a,p(-1,0),p(0,-1));line(c,[o,tip],pink);segmentLabel(c,o,a,"2",gold,32,true);segmentLabel(c,a,b,"1",blue,-25);segmentLabel(c,o,tip,"√5",pink,-25)
    if cue=="root_rotate" {let arc=(0...80).map { i in let ang=atan(0.5)*(1-rotation*Double(i)/80);return p(o.x+r*cos(ang),o.y-r*sin(ang)) };line(c,arc,pink);label(rotation==1 ? "P":"B′",p(tip.x+22,tip.y-15))}
   }
  }
 case 7:
  let moving=cue=="ladder_move",x=moving ? 3+ease:3,h=sqrt(25-x*x),o=p(110,325),a=p(110+x*55,325),b=p(110,325-h*55)
  if cue=="ladder_slope" {let slope=p(420,245);line(c,[p(110,35),o,slope],gray);line(c,[slope,p(110,85)],pink);text("这个夹角不再由条件保证为 90°",70,360,520,50,22,gold);trace(c,o,p(180,307),gold,u)}
  else {line(c,[p(110,30),o,p(480,325)],gray);triangle(c,o,a,b,String(format:"x = %.0f m",x),cue=="ladder_solve" || moving || cue=="ladder_summary" ? String(format:"h = %.1f m",h):"h","5 m");if cue=="ladder_move_question" {text("同一架梯子：5 m 不变",90,40,450,50,26,gold)}}
 case 8:
  let mirroring=cue=="reflect_mirror",align=cue=="reflect_align" ? ease:((cue=="reflect_calculate" || cue=="reflect_summary") ? 1:0),x=cue=="reflect_move" ? 0.2+2.6*ease:0.5+align
  func q(_ x:Double,_ y:Double)->P {p(140+x*70,335-y*70)}
  let o=q(0,0),a=q(3,0),v=q(x,2),op=q(0,mirroring ? 4*ease:4)
  line(c,[q(-0.7,2),q(4,2)],gray);line(c,[o,v],blue);line(c,[v,a],gold);label("O(0,0)",p(o.x-5,o.y+25));label("A(3,0)",p(a.x+25,a.y+25));label("P",p(v.x,v.y-20));text("y=2",440,180,100,35,19,gray)
  if !["reflect_move","reflect_question"].contains(cue){line(c,[o,q(0,4)],gray,true);line(c,[op,v],pink);label("O′",p(op.x-24,op.y-15));if !mirroring{line(c,[q(0,4),a],pink,true)}}
  if cue=="reflect_calculate" || cue=="reflect_summary" {segmentLabel(c,q(0,4),q(0,0),"4",blue,45,true);segmentLabel(c,o,a,"3",gold,45,true);segmentLabel(c,q(0,4),a,"5",pink,-25)}
 case 9:
  let E=[0.0,4.0/3,0],B=[0.0,3.0,0],C=[5.0,3.0,0],A=[0.0,0.0,0],D=[5.0,0.0,0],F=[1.0,0.0,0],turn=cue=="fold_open" ? 0:(cue=="fold_turn" ? ease:1)
  let ang=turn*Double.pi,l=hypot(5,5.0/3),ux=5/l,uy=(5.0/3)/l,vy=B[1]-E[1],dot=vy*uy,M=[ux*dot*(1-cos(ang)),E[1]+vy*cos(ang)+uy*dot*(1-cos(ang)),ux*vy*sin(ang)]
  func q(_ v:[Double])->P {p(100+v[0]*70+v[2]*15,65+v[1]*70-v[2]*50)}
  poly(c,[A,B,C,D].map(q),gray);line(c,[q(E),q(C)],gold,true);poly(c,[q(E),q(M),q(C)],pink)
  for (point,s,offset) in [(A,"A",p(-12,-18)),(B,"B",p(-12,20)),(C,"C",p(15,20)),(D,"D",p(15,-18)),(E,"E",p(-18,0)),(F,"F",p(0,-18))] {let at=q(point);label(s,p(at.x+offset.x,at.y+offset.y))}
  segmentLabel(c,q(A),q(B),"AB = 3",blue,50,true);segmentLabel(c,q(B),q(C),"BC = 5",gold,38,true)
  if turn==1 {segmentLabel(c,q(F),q(C),"CF = 5",pink,-22)}
  if cue=="fold_df" {trace(c,q(D),q(F),gold,u);segmentLabel(c,q(F),q(D),"DF = 4",gold,-25);segmentLabel(c,q(A),q(F),"1",blue,-25)}
  if ["fold_x","fold_equation","fold_solve","fold_summary"].contains(cue){segmentLabel(c,q(A),q(F),"1",blue,-25);segmentLabel(c,q(E),q(F),cue=="fold_solve" || cue=="fold_summary" ? "5/3":"x",pink,24);segmentLabel(c,q(E),q(B),"x",blue,-24);segmentLabel(c,q(A),q(E),"3−x",blue,-28);rightMark(c,q(A),p(1,0),p(0,1))}
 case 10:
  let unfold=cue=="surface_closed" || cue=="surface_preview" ? 0:(cue=="surface_unfold" ? ease:1),k=(1-unfold)*2*Double.pi/12,yaw = -0.3
  func q(_ s:Double,_ h:Double)->P {let v=s-6,x=abs(k)<1e-8 ? v:sin(k*v)/k,z=abs(k)<1e-8 ? 0:(1-cos(k*v))/k;return p(275+31*(x*cos(yaw)+z*sin(yaw)),290-40*h+12*(-x*sin(yaw)+z*cos(yaw)))}
  for j in 0...24{line(c,[q(Double(j)/2,0),q(Double(j)/2,5)],blue.withAlphaComponent(0.6))};for h in 0...5{line(c,(0...96).map{q(Double($0)/8,Double(h))},gray)}
  let route=(0...120).map{q(Double($0)/10,5*Double($0)/120)}
  if cue=="surface_line" {line(c,Array(route.prefix(max(2,Int(u*120)+1))),pink)}else{line(c,route,pink)}
  label("A",p(q(0,0).x-15,q(0,0).y+22));label(unfold==0 ? "B":"B′",p(q(12,5).x+15,q(12,5).y-20))
  if unfold==1{segmentLabel(c,q(0,0),q(12,0),"12 m",blue,30,true);segmentLabel(c,q(12,0),q(12,5),"5 m",gold,30,true)}
  if cue=="surface_calculate" {segmentLabel(c,q(0,0),q(12,5),"13 m",pink,-24)}
  if cue=="surface_vertical" {trace(c,q(0,0),q(0,5),gold,u);segmentLabel(c,q(0,0),q(0,5),"5 m",gold,-30,true)}
 case 11:
  if cue.hasPrefix("ships") {
   let o=p(240,310),a=p(240+180*sin(40*Double.pi/180),310-180*cos(40*Double.pi/180)),b=p(240-135*cos(40*Double.pi/180),310-135*sin(40*Double.pi/180))
   line(c,[o,p(240,50)],gray,true);label("北",p(240,35));trace(c,o,a,blue,cue=="ships_setup" ? u:1);trace(c,o,b,gold,cue=="ships_setup" ? u:1);line(c,[a,b],pink)
   label("O",p(o.x,o.y+23));label("A",p(a.x+14,a.y-15));label("B",p(b.x-14,b.y-15));segmentLabel(c,o,a,"24",blue,24);segmentLabel(c,o,b,"18",gold,-24);segmentLabel(c,b,a,"30",pink,-25)
   if cue=="ships_right" {label("40°",p(264,246),blue);label("50°",p(206,246),gold);rightMark(c,o,p(sin(40*Double.pi/180),-cos(40*Double.pi/180)),p(-cos(40*Double.pi/180),-sin(40*Double.pi/180)))}
  }else{
   let a=p(120,55),b=p(245,355),cc=p(245,55),d=p(200,115)
   poly(c,[a,b,cc,d],blue);rightMark(c,d,p(-0.8,-0.6),p(0.6,-0.8))
   for (pt,s) in [(a,"A"),(b,"B"),(cc,"C"),(d,"D")]{label(s,p(pt.x-6,pt.y-18))}
   segmentLabel(c,a,d,"4",blue,-12);segmentLabel(c,d,cc,"3",gold,-12);segmentLabel(c,cc,b,"BC = 12",gold,-46);segmentLabel(c,a,b,"AB = 13",white,36)
   if !["synthesis_given","synthesis_question"].contains(cue){trace(c,a,cc,pink,cue=="synthesis_aux" ? u:1);if cue != "synthesis_aux" || u>0.8 {segmentLabel(c,a,cc,"AC = 5",pink,-28)}}
   if ["synthesis_right","synthesis_area","synthesis_summary"].contains(cue){rightMark(c,cc,p(-1,0),p(0,1))}
   if cue=="synthesis_area" {poly(c,[a,cc,d],pink);text(u<0.5 ? "大三角形：30":"阴影：30 − 6 = 24",95,375,440,40,24,gold)}
  }
 default:
  let entries=["面积与角 → 拼图证明","直角 → 定理 → 求边","三边关系 → 逆定理 → 判角","折叠 / 展开 / 对称 → 建模","独立练习 → 验证是否掌握"]
  for (i,s) in entries.enumerated(){let y=25+Double(i)*68,active=cue=="map_start" ? Double(i)<=u*4:true;c.setFillColor((active ? blue:gray).withAlphaComponent(0.12).cgColor);c.fill(CGRect(x:30,y:y,width:510,height:48));text(s,45,y+8,490,40,23,active ? (i%2==0 ? blue:gold):gray)}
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
  guard job.timings.count==job.sentences.count && job.cues.count==job.sentences.count && job.formulas.count==job.sentences.count else{fatalError("Incomplete beat timeline")}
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
    text(String(format:"%02d / 12",job.scene)+"  ·  "+job.title,32,22,880,60,29,white)
    line(ctx,[p(30,80),p(930,80)],gray)

    geom(ctx,job,t,index)
    text(job.phase=="intro" ? "观察 · 预测":"推理 · 核对",640,125,280,50,25,gold)
    let fi=min(job.formulas.count-1,index)
    text(job.formulas[fi],640,185,285,230,24,blue)
    text("步骤 \(index+1) / \(job.sentences.count)",640,385,280,35,18,gray)
    ctx.setFillColor(NSColor(calibratedWhite:0.08,alpha:1).cgColor);ctx.fill(CGRect(x:18,y:443,width:924,height:80))
    text(job.sentences[index],35,451,890,75,20,white)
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
