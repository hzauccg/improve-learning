// Run from the repository root with macOS JavaScriptCore (jsc).
// Executes the HTML's real inline script and checks calculations and controls.
function assert(ok, message) { if (!ok) throw Error(message); }
function near(a,b,message) { assert(Math.abs(a-b)<1e-9,message+': '+a+' vs '+b); }
const elements = new Map();
let selection = null;
function element(id) {
  if (!elements.has(id)) elements.set(id, {value:id==='initial-values'?'zero':'',textContent:'',innerHTML:'',disabled:false,listeners:{},addEventListener(name,fn){this.listeners[name]=fn;},setAttribute(){}});
  return elements.get(id);
}
globalThis.document = {getElementById:element, querySelector:()=>selection, body:{classList:{toggle:()=>true}}};
globalThis.window = {print(){}};
const source = readFile('docs/reading/rl-finance-ch05.html');
const script = source.match(/<script>([\s\S]*?)<\/script>/)[1];
const checks = `
near(RLFinance.backup([18,20])[0],18,'A fixed point');
near(RLFinance.backup([18,20])[1],20,'B fixed point');
// Hand-derived values catch accidental in-place/asynchronous updates.
element('step-lab').listeners.click();
near(history[1].v[0],1,'first A'); near(history[1].v[1],2,'first B');
element('step-lab').listeners.click();
near(history[2].v[0],1.9,'second A'); near(history[2].v[1],3.8,'second B');
element('step-lab').listeners.click();
near(history[3].v[0],3.42,'third A'); near(history[3].v[1],5.42,'third B');
assert(history[1].action==='留下' && history[2].action==='留下' && history[3].action==='去 B','greedy action changes at third backup');
for(const start of ['zero','high','mixed']) {
 element('initial-values').value=start; element('initial-values').listeners.change();
 const original=[...history[0].v];
 element('ten-lab').listeners.click(); assert(history.length===11,'ten steps');
 for(let i=1;i<history.length;i++) {
  const previous=history[i-1].v,current=history[i].v;
  assert(RLFinance.error(current)<=.9*RLFinance.error(previous)+1e-10,'true error contracts');
  assert(RLFinance.error(current)<=RLFinance.bound(current)+1e-10,'residual bounds current error');
 }
 if(start==='mixed') assert(history[1].v[0]<original[0] && history[1].v[1]>original[1],'components can move in opposite directions');
 element('solve-lab').listeners.click();
 const final=history[history.length-1].v;
 assert(RLFinance.bound(final)<=.1+1e-12 && RLFinance.error(final)<=.1+1e-12,'certified stopping');
 assert(history.length<501 && element('solve-lab').disabled,'stops within cap');
 assert(!element('plot-content').innerHTML.includes('NaN'),'finite plot coordinates');
 element('reset-lab').listeners.click(); assert(history.length===1,'reset history');
 near(history[0].v[0],original[0],'reset uses selected initial A');
}
// General contraction checks over table pairs, with maxima often at different actions.
const tables=[[-100,100],[100,-100],[0,0],[18,20],[30,0],[-7,-4]];
for(const v of tables) for(const w of tables){
 const tv=RLFinance.backup(v),tw=RLFinance.backup(w);
 const before=Math.max(...v.map((x,i)=>Math.abs(x-w[i])));
 const after=Math.max(...tv.map((x,i)=>Math.abs(x-tw[i])));
 assert(after<=.9*before+1e-12,'pairwise contraction');
}
// Feedback responds to the submitted choice, including missing answers and retries.
const clickQuestion=i=>element('quiz').listeners.click({target:{closest:()=>({dataset:{check:String(i)}})}});
selection=null; clickQuestion(0); assert(element('feedback-0').textContent.includes('请先选'),'unanswered quiz');
for(let i=0;i<quizData.length;i++) for(let j=0;j<quizData[i].options.length;j++) {
 selection={value:String(j)}; clickQuestion(i);
 assert(element('feedback-'+i).textContent===quizData[i].feedback[j],'answer-specific explanation');
 assert(element('feedback-'+i).className.includes('correct')===(j===quizData[i].answer),'grading');
}
element('quiz').listeners.change({target:{name:'q0'}});
assert(element('feedback-0').textContent==='','editing clears stale feedback');
assert(quizData.length===8,'eight concept checks plus four written proof questions');
print('PASS: synchronous values, action switch, three initializations, contraction, residual bounds, stopping, reset, chart and all quiz feedback');
`;
eval(script+'\n'+checks);
