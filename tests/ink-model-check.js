load('mathsite/static/ink-model.js');
function assert(x,m){if(!x)throw Error(m);}
const M=InkModel,doc={schema:1,width:1000,height:720,grid:true,strokes:[]};
const stroke={id:'one',tool:'line',color:'#18344d',width:3,points:[[200,100,.5],[200,350,.5]]};
assert(M.valid(doc),'blank document valid');
assert(M.sameDraft({document:doc,fields:{response:'written',reasoning:'x'}},{fields:{reasoning:'x',response:'written'},document:{strokes:[],grid:true,height:720,width:1000,schema:1}}),'server JSON key order does not create conflicts');
for(const size of [[1000,720],[700,504],[400,800]])for(const z of [1,2,3]){
 const t=M.transform(...size,z,[-20,15]),p=M.point(200*t.scale+t.x,350*t.scale+t.y,t,.5);
 assert(p[0]===200&&p[1]===350,'rotation/zoom preserves coordinates');
}
const h=new M.History(doc),before=h.doc.strokes;h.doc.strokes=[stroke];h.commit(before);assert(h.undo()&&h.doc.strokes.length===0,'undo draw');assert(h.redo()&&h.doc.strokes.length===1,'redo draw');
const previous=h.doc.strokes;h.doc.strokes=[];h.commit(previous);h.undo();assert(h.doc.strokes.length===1,'clear can be undone');
assert(M.erase([stroke],[200,220],10).length===0,'eraser intersects a line between endpoints');
assert(M.erase([stroke],[300,220],10).length===1,'eraser preserves distant stroke');
assert(!M.valid({...doc,strokes:[{...stroke,points:[[Infinity,1,.5],[2,3,.5]]}]}),'nonfinite rejected');
assert(!M.valid({...doc,strokes:[stroke,stroke]}),'duplicate stroke IDs rejected');
print('PASS: normalized coordinates, resize/zoom, undo/redo/clear, segment eraser and data validation');
