load('mathsite/static/guided-model.js');
function assert(ok,message){if(!ok)throw Error(message);}
const gates=[{id:'k1',phase:'intro',at:10},{id:'k2',phase:'explanation',at:20}];
let model=new GuidedGateState({gates,answers:{}});
assert(model.clamp('intro',90)===10,'seek cannot bypass prediction');
assert(model.clamp('explanation',90)===0,'explanation locked before initial feedback');
assert(model.reached('intro',10)&&!model.reached('intro',9),'exact stop');
model.update({answers:{k1:{id:1,acknowledged:false}}});assert(model.pending().answer.id===1&&model.start().time===10,'restore pending feedback');
assert(model.clamp('explanation',90)===0,'answer alone does not unlock');
model.update({answers:{k1:{acknowledged:true}}});assert(model.start().phase==='explanation'&&model.start().time===0,'feedback unlocks explanation');
assert(model.clamp('explanation',90)===20,'next key step stays locked');
model.update({answers:{k1:{acknowledged:true},k2:{acknowledged:true}}});assert(model.next()===null&&!model.complete,'answers do not mean video is complete');
assert(model.start().time>20,'resume after last acknowledged gate');
model.update({complete:true});assert(model.complete,'explicit completion');
print('PASS: ordered checkpoint stops, seeking clamp, pending feedback restore, acknowledgement and completion');
