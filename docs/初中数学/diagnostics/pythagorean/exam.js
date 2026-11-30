(() => {
  'use strict';
  const exam=JSON.parse(document.getElementById('exam-data').textContent);
  const $=id=>document.getElementById(id), key=`diagnostic:${exam.examId}:${exam.fingerprint}`;
  const clone=value=>JSON.parse(JSON.stringify(value));
  const now=()=>new Date().toISOString();
  const uid=()=>globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  let state={schemaVersion:1,kind:'student-attempt',status:'draft',examId:exam.examId,examVersion:exam.version,examFingerprint:exam.fingerprint,attemptId:uid(),revision:0,createdAt:now(),updatedAt:now(),student:{alias:'',context:''},responses:{},visibleSeconds:0,timingNote:'可见页面停留时长，含阅读与暂停；不等于解题耗时，不能单独用来诊断。'};
  let lastSubmission=null,storageOK=true,unexported=false,lastTick=Date.now();
  exam.questions.forEach(q=>state.responses[q.id]={fields:Object.fromEntries(q.fields.map(f=>[f.id,''])),reasoning:'',confidence:'',assistance:'',assistanceDetail:'',selfStatus:'',firstEditedAt:null,lastEditedAt:null});
  const controls=[...document.querySelectorAll('[data-response]')];
  function validate(candidate){
    if(!candidate || candidate.schemaVersion!==1 || candidate.kind!=='student-attempt' || candidate.examId!==exam.examId || candidate.examFingerprint!==exam.fingerprint)throw Error('文件与当前试卷版本不匹配，请使用本试卷导出的作答文件。');
    if(!['draft','submitted'].includes(candidate.status) || !candidate.student || typeof candidate.student.alias!=='string' || typeof candidate.student.context!=='string' || !candidate.responses || typeof candidate.attemptId!=='string' || !Number.isInteger(candidate.revision) || candidate.revision<0)throw Error('作答文件结构不完整。');
    const allowed={confidence:['','sure','unsure','guess'],assistance:['','independent','hint','reference','answer'],selfStatus:['','attempted','stuck','not-learned']};
    exam.questions.forEach(q=>{
      const r=candidate.responses[q.id];if(!r||!r.fields)throw Error(`缺少 ${q.id} 的记录。`);
      [...q.fields.map(f=>r.fields[f.id]),r.reasoning,r.assistanceDetail].forEach(v=>{if(typeof v!=='string'||v.length>20000)throw Error(`${q.id} 内容无效或过长。`);});
      Object.entries(allowed).forEach(([k,values])=>{if(!values.includes(r[k]))throw Error(`${q.id} 元数据无效。`);});
    });
    if(!Number.isFinite(candidate.visibleSeconds)||candidate.visibleSeconds<0)throw Error('时长记录无效。');
    return candidate;
  }
  function serialize(status='draft'){
    const result=clone(state);result.status=status;result.updatedAt=now();result.examSnapshot=exam;return result;
  }
  function persist(){
    state.updatedAt=now();
    try{localStorage.setItem(key,JSON.stringify({draft:state,lastSubmission}));storageOK=true;$('save-status').textContent=`草稿已保存在此浏览器 · ${new Date().toLocaleTimeString('zh-CN')}`;$('save-status').className='';}
    catch(error){storageOK=false;$('save-status').textContent='浏览器本地缓存不可用，请使用“保存草稿文件”或复制备份，避免丢失作答。';$('save-status').className='error';}
  }
  function answered(r){return Object.values(r.fields).some(v=>v.trim())||Boolean(r.reasoning.trim());}
  function progress(){
    const attempted=exam.questions.filter(q=>answered(state.responses[q.id])).length;
    const stuck=exam.questions.filter(q=>['stuck','not-learned'].includes(state.responses[q.id].selfStatus)).length;
    $('progress-text').textContent=`已有作答 ${attempted} / ${exam.questions.length} 题 · 标记卡点 ${stuck} 题`;
    $('progress-fill').style.width=`${attempted/exam.questions.length*100}%`;
  }
  function display(){
    $('student-alias').value=state.student.alias;$('student-context').value=state.student.context;
    controls.forEach(el=>{const r=state.responses[el.dataset.question];el.value=el.dataset.field ? r.fields[el.dataset.field] : r[el.dataset.response];});
    progress();
  }
  function receipt(){
    $('receipt').hidden=!lastSubmission;
    if(lastSubmission){$('receipt-info').textContent=`第 ${lastSubmission.revision} 次提交快照已生成（${new Date(lastSubmission.submittedAt).toLocaleString('zh-CN')}）。请核对浏览器下载目录中的 JSON 文件；下载请求发出不代表浏览器一定已保存。再次修改答案后，请重新提交。`;$('redownload').disabled=false;}
  }
  function filename(payload){const alias=(payload.student.alias||'学生').replace(/[^\p{L}\p{N}_-]/gu,'_').slice(0,24)||'学生';return `勾股定理_${alias}_${payload.status==='submitted'?'提交':'草稿'}_${payload.attemptId.slice(0,8)}_r${payload.revision}_${new Date().toISOString().replace(/[:.]/g,'-')}.json`;}
  function download(payload){
    const text=JSON.stringify(payload,null,2);$('backup-text').value=text;
    try{const url=URL.createObjectURL(new Blob([text],{type:'application/json;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=filename(payload);document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);unexported=false;}
    catch(error){$('backup-panel').hidden=false;$('export-status').textContent='下载请求失败，请复制下方完整 JSON 备份并保存为 .json 文件。';$('export-status').className='error';}
  }
  try{
    const saved=localStorage.getItem(key);
    if(saved){const envelope=JSON.parse(saved);validate(envelope.draft);if(envelope.lastSubmission)validate(envelope.lastSubmission);state=envelope.draft;lastSubmission=envelope.lastSubmission||null;$('restore-note').textContent='已恢复此浏览器中的上次草稿。';}
  }catch(error){$('restore-note').textContent='未能读取已有缓存，原缓存未覆盖。可导入之前保存的作答文件。';}
  display();receipt();
  function tick(){const current=Date.now();if(document.visibilityState==='visible')state.visibleSeconds+=Math.min(10,Math.max(0,(current-lastTick)/1000));lastTick=current;}
  setInterval(tick,5000);document.addEventListener('visibilitychange',()=>{lastTick=Date.now();if(document.visibilityState==='hidden')persist();});
  controls.forEach(el=>el.addEventListener('input',()=>{
    const r=state.responses[el.dataset.question];if(el.dataset.field)r.fields[el.dataset.field]=el.value;else r[el.dataset.response]=el.value;
    r.firstEditedAt ||= now();r.lastEditedAt=now();state.status='draft';unexported=true;progress();persist();
  }));
  ['student-alias','student-context'].forEach(id=>$(id).addEventListener('input',()=>{state.student[id==='student-alias'?'alias':'context']=$(id).value;unexported=true;persist();}));
  $('save-draft').addEventListener('click',()=>{tick();persist();download(serialize());$('export-status').textContent='已请求下载草稿文件。它可用于导入恢复；完成后仍需提交。';});
  $('show-backup').addEventListener('click',()=>{$('backup-panel').hidden=false;$('backup-text').value=JSON.stringify(lastSubmission||serialize(),null,2);$('backup-text').focus();$('backup-text').select();});
  $('redownload').addEventListener('click',()=>{if(lastSubmission)download(lastSubmission);});
  $('print-paper').addEventListener('click',()=>window.print());
  $('exam-form').addEventListener('submit',event=>{
    event.preventDefault();
    const blank=exam.questions.filter(q=>!answered(state.responses[q.id])).map(q=>q.id.replace('Q',''));
    const incomplete=exam.questions.filter(q=>!state.responses[q.id].assistance||!state.responses[q.id].confidence).length;
    $('submit-summary').textContent=`${blank.length ? `尚无答案的题号：${blank.join('、')}。可以提交未完成试卷；未作答只作为“证据不足”，不直接判定不会。` : '14 题均已有作答记录。'} ${incomplete} 题的信心或帮助情况未填写，将原样保留为“未记录”。提交不显示标准答案，稍后由老师分析。`;
    $('submit-dialog').showModal();
  });
  $('cancel-submit').addEventListener('click',()=>$('submit-dialog').close());
  $('confirm-submit').addEventListener('click',()=>{
    tick();state.revision+=1;const snapshot=serialize('submitted');snapshot.submittedAt=now();snapshot.submissionId=uid();lastSubmission=snapshot;persist();download(snapshot);receipt();$('submit-dialog').close();$('receipt').scrollIntoView({block:'center'});$('export-status').textContent='已请求下载提交文件。请把该 JSON 文件发给老师，生成逐题诊断、知识盲点与改进建议的 HTML 报告。';
  });
  $('import-file').addEventListener('change',async event=>{
    const file=event.target.files[0];if(!file)return;
    try{
      if(file.size>2000000)throw Error('文件过大，请选择本试卷导出的 JSON 文件。');
      const imported=validate(JSON.parse(await file.text()));
      if(!window.confirm('导入会替换页面当前草稿。若需保留当前作答，请先取消并保存草稿文件。是否继续导入？'))return;
      state=clone(imported);delete state.examSnapshot;if(imported.status==='submitted')lastSubmission=clone(imported);else lastSubmission=null;state.status='draft';display();persist();receipt();unexported=false;$('restore-note').textContent='作答文件已导入，可以继续作答。';
    }catch(error){$('restore-note').textContent=`导入失败：${error.message}`;}
    finally{event.target.value='';}
  });
  window.addEventListener('beforeunload',event=>{if(unexported&&!storageOK){event.preventDefault();event.returnValue='';}});
})();
