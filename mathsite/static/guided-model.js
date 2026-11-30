(function(global){
'use strict';
class GuidedGateState{
 constructor(config){this.update(config);}
 update(data){this.gates=data.gates||this.gates||[];this.answers=data.answers||this.answers||{};this.complete=!!data.complete;}
 next(){return this.gates.find(g=>!this.answers[g.id]?.acknowledged)||null;}
 pending(){const gate=this.next();return gate&&this.answers[gate.id]?{gate,answer:this.answers[gate.id]}:null;}
 clamp(phase,time){const gate=this.next();if(!Number.isFinite(time)||time<0)return 0;if(gate?.phase==='intro'&&phase==='explanation')return 0;return gate?.phase===phase?Math.min(time,gate.at):time;}
 reached(phase,time){const gate=this.next();return !!gate&&gate.phase===phase&&time>=gate.at-.04;}
 start(){const pending=this.pending();if(pending)return {phase:pending.gate.phase,time:pending.gate.at};const passed=this.gates.filter(g=>this.answers[g.id]?.acknowledged);const last=passed[passed.length-1];return !last?{phase:'intro',time:0}:last.phase==='intro'?{phase:'explanation',time:0}:{phase:'explanation',time:last.at+.06};}
}
global.GuidedGateState=GuidedGateState;
})(typeof window==='undefined'?globalThis:window);
