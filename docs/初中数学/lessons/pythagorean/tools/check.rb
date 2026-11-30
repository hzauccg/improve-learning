require 'json'
require 'open3'
require 'tmpdir'
require 'rexml/document'
root=File.expand_path('..',__dir__)
template=File.read(File.join(root,'lesson.html'))
html=File.read(File.join(root,'index.html'))
def assert(ok, message); raise message unless ok; end
ids=template.scan(/\bid="([^"]+)"/).flatten
assert(ids.uniq.size==ids.size,'Duplicate IDs')
assert(ids.grep(/^s\d\d$/).size==12,'Expected 12 scenes')
%w[section div details svg article button].each do |tag|
  assert(template.scan(/<#{tag}(?:\s|>)/).size==template.scan(/<\/#{tag}>/).size,"Unbalanced #{tag}")
end
assert(!html.match?(/<script[^>]+src=|<link[^>]+href=|url\(["']?fonts\//),'External runtime asset')
assert(html.include?('class="katex"')&&html.include?('data:font/woff2;base64,'),'Missing math/fonts')
assert(!html.match?(/\\\(|\\\[/),'Unrendered formula')
template.scan(/href="([^"]+)"/).flatten.each do |href|
  file, anchor=href.split('#',2)
  assert(ids.include?(anchor),"Missing anchor #{anchor}") if file.empty?
  assert(File.exist?(File.expand_path(file,root)),"Missing local link #{file}") unless file.empty?
end
values=template.scan(/<input\b[^>]*>/).to_h do |tag|
  attrs=tag.scan(/([\w-]+)="([^"]*)"/).to_h
  [attrs['id'],attrs]
end
prelude=<<~JS
  var elements={};
  function element(id){return elements[id]||(elements[id]={id:id,value:'',innerHTML:'',textContent:'',open:false,handlers:{},attrs:{},disabled:false,classList:{toggle:function(){}},addEventListener:function(k,f){this.handlers[k]=f;},setAttribute:function(k,v){this.attrs[k]=v;},removeAttribute:function(k){delete this.attrs[k];}});}
  #{ids.to_json}.forEach(element);
  Object.entries(#{values.to_json}).forEach(([id,attrs])=>Object.assign(element(id),attrs));
  var detailEls=[element('detail-test1'),element('detail-test2')];detailEls[0].open=true;
  var feed=element('test-feedback');var choiceButtons=['yes','no'].map(v=>({dataset:{answer:v},addEventListener:function(k,f){this.handler=f;},closest:()=>({querySelector:()=>feed})}));
  var document={getElementById:element,body:{classList:{toggle:function(){}}},querySelectorAll:function(s){if(s==='details')return detailEls;if(s==='[data-check="condition"] button')return choiceButtons;return [];}};
  var wh={};var window={matchMedia:()=>({matches:true}),addEventListener:(k,f)=>wh[k]=f,print:()=>{}};
  var performance={now:()=>0},raf={},rid=0;
  function requestAnimationFrame(f){raf[++rid]=f;return rid;}function cancelAnimationFrame(id){delete raf[id];}
  function assert(ok,msg){if(!ok)throw new Error(msg);}function close(a,b,msg,tol=1e-8){assert(Math.abs(a-b)<tol,msg+': '+a+' != '+b);}
JS
checks=<<~'JS'
  const svgIds=['area-svg','proof-svg','zhao-svg','angle-svg','inverse-svg','triple-svg','root-svg','ladder-svg','reflect-svg','fold-svg','surface-svg','synthesis-svg'];
  const snapshots=[];
  function capture(){svgIds.forEach(id=>{assert(elements[id].innerHTML.length>50,'empty '+id);assert(!/NaN|undefined|Infinity/.test(elements[id].innerHTML),'bad coordinate '+id);snapshots.push('<svg xmlns="http://www.w3.org/2000/svg">'+elements[id].innerHTML+'</svg>');});}
  function segments(id){return [...$(id).innerHTML.matchAll(/data-segment="([^"]+)" data-label-center="([^"]+)"[\s\S]*?<text[^>]*>([^<]+)<\/text>/g)].map(m=>({ends:m[1].split(' ').map(p=>p.split(',').map(Number)),center:m[2].split(',').map(Number),text:m[3]}));}
  function segment(id,text,a,b){const item=segments(id).find(s=>s.text===String(text));assert(item,'missing length '+id+' '+text);item.ends.flat().forEach((v,i)=>close(v,[...a,...b][i],id+' '+text+' endpoint',.02));return item;}
  capture();
  // Boundary sweeps use the real render functions, not replicas of their output.
  for(const a of [2,3,5])for(const b of [2,4,5])for(let step=0;step<3;step++){
    $('area-a').value=a;$('area-b').value=b;areaSet(step);capture();
    if(step>0){assert($('area-svg').innerHTML.includes('c² cm²'),'unknown hypotenuse square has an area unit');assert(!/c² =|c ≈/.test($('area-svg').innerHTML+$('area-readout').textContent),'do not calculate the unproved hypotenuse');}
  }
  for(const theta of [35,60,90,120,140]){$('angle').value=theta;angle();capture();}
  $('angle').value=90;angle();assert($('angle-readout').textContent.includes('此时才相等'),'angle equality');
  for(let m=2;m<=8;m++)for(let n=1;n<m;n++){$('triple-m').value=m;$('triple-n').value=n;triples();let a=m*m-n*n,b=2*m*n,c=m*m+n*n;assert(a>0&&b>0&&a+b>c&&a*a+b*b===c*c,'triple invariant');capture();}
  $('triple-m').value=2;$('triple-n').value=7;triples();assert(+$('triple-n').value===1,'clamp n');
  for(let i=0;i<4;i++){proofSet(i);assert($('proof-step').textContent===`${i+1} / 4`,'proof step');capture();}
  assert($('proof-next').disabled,'proof last step');
  // Labels must follow the actual moving pieces, not the stationary packing frame.
  for(const t of [0,.25,.5,.75,1]){
    packed=t;proofDraw();segment('proof-svg','a',[140-45*(1-t),75-35*(1-t)],[260-45*(1-t),75-35*(1-t)]);
    $('root-turn').value=t*100;root();const angle=Math.atan2(1,2)*(1-t),r=Math.sqrt(5)*130;
    segment('root-svg','√5',[70,290],[70+r*Math.cos(angle),290-r*Math.sin(angle)]);capture();
  }
  for(const yaw of [-55,0,55]){
    $('surface-t').value=100;$('surface-yaw').value=yaw;surface();const a=yaw*Math.PI/180;
    segment('surface-svg','5 m',[280+180*Math.cos(a),285-72*Math.sin(a)],[280+180*Math.cos(a),95-72*Math.sin(a)]);capture();
  }
  // Central square sides/angles and exact decomposition areas for two general constructions.
  const areaOf=ps=>Math.abs(ps.reduce((s,p,i)=>{const q=ps[(i+1)%ps.length];return s+p[0]*q[1]-p[1]*q[0];},0))/2;
  for(const [a,b] of [[3,4],[2,7],[4,4]]){
    let L=a+b,central=[[a,0],[L,a],[b,L],[0,b]];
    close(areaOf(central),a*a+b*b,'central area');close(L*L,4*a*b/2+areaOf(central),'large square area');
    central.forEach((p,i)=>{let q=central[(i+1)%4],r=central[(i+2)%4];close((q[0]-p[0])*(r[0]-q[0])+(q[1]-p[1])*(r[1]-q[1]),0,'central right angle');close(Math.hypot(q[0]-p[0],q[1]-p[1]),Math.hypot(a,b),'central side');});
    let outer=[[0,0],[b,a],[b-a,a+b],[-a,b]],inner=[[0,a],[b-a,a],[b-a,b],[0,b]];
    close(areaOf(outer),a*a+b*b,'Zhao outer');close(areaOf(inner),(b-a)**2,'Zhao inner');outer.forEach((p,i)=>{const q=outer[(i+1)%4],r=inner[i];close(areaOf([p,q,r]),a*b/2,'Zhao triangle');close((p[0]-r[0])*(q[0]-r[0])+(p[1]-r[1])*(q[1]-r[1]),0,'Zhao right angle');});
  }
  for(const percent of [0,25,50,75,100]){
    $('fold-t').value=percent;fold();$('surface-t').value=percent;surface();$('root-turn').value=percent;root();capture();
    const q=foldPoint([0,3,0],percent/100);close(Math.hypot(q[0]-5,q[1]-3,q[2]),5,'fold CB length');close(Math.hypot(q[0],q[1]-4/3,q[2]),5/3,'fold EB length');
    let length=0,prev=surfacePoint(0,0,percent/100);for(let i=1;i<=2000;i++){const p=surfacePoint(12*i/2000,5*i/2000,percent/100);length+=Math.hypot(...p.map((v,j)=>v-prev[j]));prev=p;}close(length,13,'surface route length',.00002);
  }
  const F=foldPoint([0,3,0],1);close(F[0],1,'fold endpoint x');close(F[1],0,'fold endpoint y');close(F[2],0,'fold endpoint z');
  const flatA=surfacePoint(0,0,1),flatB=surfacePoint(12,5,1);close(flatB[0]-flatA[0],12,'unfold width');close(flatB[1]-flatA[1],5,'unfold height');
  $('reflect-x').value=1.5;reflect();assert($('reflect-readout').textContent.includes('取到最小值'),'reflection minimum');
  for(const x of [1,3,4.5]){$('ladder-x').value=x;ladder();capture();}
  for(let step=0;step<=3;step++){synthesisStep=step;synthesis();capture();}assert($('synthesis-next').disabled,'synthesis end');
  segment('synthesis-svg','4',[85,75],[171.4,139.8]);segment('synthesis-svg','3',[171.4,139.8],[220,75]);
  // All screen labels stay normal to their segment midpoint through the sweeps.
  for(const svg of snapshots){for(const m of svg.matchAll(/data-segment="([^"]+)" data-label-center="([^"]+)"/g)){
    const [p,q]=m[1].split(' ').map(p=>p.split(',').map(Number)),at=m[2].split(',').map(Number),dx=q[0]-p[0],dy=q[1]-p[1];
    close(((at[0]-(p[0]+q[0])/2)*dx+(at[1]-(p[1]+q[1])/2)*dy)/Math.hypot(dx,dy),0,'label follows segment midpoint',.02);
  }}
  choiceButtons[0].handler();assert(feed.textContent.includes('先检查条件'),'wrong-answer feedback');choiceButtons[1].handler();assert(feed.textContent.includes('这一步判断正确'),'right-answer feedback');
  wh.beforeprint();assert(detailEls.every(d=>d.open),'print expansion');wh.afterprint();assert(detailEls[0].open&&!detailEls[1].open,'print restore');
  // Real animation scheduling can be finished immediately by reduced-motion toggle.
  reduced=false;animate('test',0,1,100,v=>elements['test-tween'].value=v);element('test-tween');$('motion-toggle').handlers.click();close(elements['test-tween'].value,1,'reduced motion finishes state');assert(jobs.size===0,'cancel animation');
  print(JSON.stringify({snapshots:snapshots,count:snapshots.length}));
JS
Dir.mktmpdir('pythagorean-lesson-check-') do |dir|
  path=File.join(dir,'check.js')
  File.write(path,prelude+File.read(File.join(root,'lesson.js'))+checks)
  jsc='/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc'
  output,status=Open3.capture2e(jsc,path)
  raise output unless status.success?
  data=JSON.parse(output)
  data['snapshots'].each{|svg|REXML::Document.new(svg)}
  puts "PASS: 12 scenes; offline math/fonts; links; #{data['count']} SVG render states; geometry invariants; interactions and print restoration."
end
