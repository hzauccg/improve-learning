/* Learning checkpoint state: submission unlocks explanations, not a correctness score. */
(function(global){
'use strict';
class VideoCourseModel {
 constructor(course,fingerprint,saved){
  this.course=course;this.fingerprint=fingerprint;
  this.state={schemaVersion:1,kind:'guided-video-learning',courseId:course.id,fingerprint,attemptId:Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,9),index:0,phase:'intro',answers:{},history:[],finished:[],drafts:{},positions:{},createdAt:new Date().toISOString()};
  if(saved)this.restore(saved);
 }
 unit(){return this.course.units[this.state.index];}
 answered(id){return !!this.state.answers[id];}
 unlocked(){let n=0;while(n<this.course.units.length-1&&this.state.finished.includes(this.course.units[n].id))n++;return n;}
 restore(s){
  if(!s||s.schemaVersion!==1||s.kind!=='guided-video-learning'||s.courseId!==this.course.id||s.fingerprint!==this.fingerprint)throw Error('学习记录版本不匹配');
  if(!Number.isInteger(s.index)||s.index<0||s.index>=this.course.units.length||!['intro','question','explanation','done'].includes(s.phase)||!s.answers||typeof s.answers!=='object'||Array.isArray(s.answers)||!Array.isArray(s.finished)||!Array.isArray(s.history))throw Error('学习记录格式无效');
  const ids=this.course.units.map(u=>u.id);
  Object.entries(s.answers).forEach(([id,a])=>{if(!ids.includes(id)||!a||typeof a.text!=='string'||a.text.length>10000||typeof a.uncertain!=='boolean'||(!a.text.trim()&&!a.uncertain)||typeof a.hintUsed!=='boolean')throw Error('答案格式无效');});
  if(s.finished.some(id=>!ids.includes(id)||!s.answers[id]))throw Error('完成记录缺少答案');
  let previousIncomplete=false;ids.forEach(id=>{if(!s.finished.includes(id))previousIncomplete=true;else if(previousIncomplete)throw Error('完成记录顺序无效');});
  if((s.phase==='explanation'||s.phase==='done')&&!s.answers[ids[s.index]])throw Error('尚未提交，不能进入讲解');
  if(s.phase==='done'&&(s.index!==ids.length-1||s.finished.length!==ids.length))throw Error('课程尚未完成');
  let max=0;while(max<ids.length-1&&s.finished.includes(ids[max]))max++;if(s.index>max)throw Error('不能跳过前面的思考题');
  const drafts={};Object.entries(s.drafts||{}).forEach(([id,d])=>{if(ids.includes(id)&&d&&typeof d.text==='string'&&d.text.length<=10000)drafts[id]={text:d.text,uncertain:d.uncertain===true,hintUsed:d.hintUsed===true};});
  const positions={};Object.entries(s.positions||{}).forEach(([id,n])=>{if(/^(s\d{2})-(intro|explanation)$/.test(id)&&typeof n==='number'&&Number.isFinite(n)&&n>=0)positions[id]=n;});
  this.state={...this.state,index:s.index,phase:s.phase,answers:JSON.parse(JSON.stringify(s.answers)),finished:[...new Set(s.finished)],history:s.history.slice(-300),drafts,positions,attemptId:typeof s.attemptId==='string'?s.attemptId:this.state.attemptId,createdAt:typeof s.createdAt==='string'?s.createdAt:this.state.createdAt};
 }
 draft(text,uncertain){const old=this.state.drafts[this.unit().id]||{};this.state.drafts[this.unit().id]={text:text.slice(0,10000),uncertain:!!uncertain,hintUsed:old.hintUsed===true};}
 hint(){const u=this.unit();if(!this.state.drafts[u.id])this.draft('',false);this.state.drafts[u.id].hintUsed=true;}
 end(){
  if(this.state.phase==='intro'){this.state.phase='question';return 'question';}
  if(this.state.phase!=='explanation'||!this.answered(this.unit().id))return this.state.phase;
  if(!this.state.finished.includes(this.unit().id))this.state.finished.push(this.unit().id);
  if(this.state.index===this.course.units.length-1)this.state.phase='done';else{this.state.index++;this.state.phase='intro';}
  return this.state.phase;
 }
 submit(text,uncertain){
  if(this.state.phase!=='question')throw Error('请在思考题暂停处提交');
  text=text.trim();if(text.length>10000)throw Error('答案最多 10000 字');if(!text&&!uncertain)throw Error('请写下你的想法，或勾选“暂时不会”后提交。');
  const id=this.unit().id,a={text,uncertain:!!uncertain,hintUsed:this.state.drafts[id]?.hintUsed===true,submittedAt:new Date().toISOString()};
  this.state.answers[id]=a;this.state.history.push({unitId:id,...a});this.state.phase='explanation';this.state.positions[id+'-explanation']=0;return a;
 }
 choose(index){if(!Number.isInteger(index)||index<0||index>this.unlocked())throw Error('先完成前面的思考题和讲解');this.state.index=index;this.state.phase='intro';this.state.positions[this.unit().id+'-intro']=0;}
 export(){return {...JSON.parse(JSON.stringify(this.state)),exportedAt:new Date().toISOString(),notice:'这是有讲解与提示的学习记录，不等同于独立测评；空白、暂时不会或提示后作答需结合实际过程分析。',questionSnapshot:this.course.units.map(u=>({id:u.id,title:u.title,question:u.question,hint:u.hint}))};}
}
 global.PythagoreanVideoModel=VideoCourseModel;
})(typeof window==='undefined'?globalThis:window);
