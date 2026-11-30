'use strict';
// Render only authored TeX text; answers and reasoning remain escaped plain text.
if(window.katex){
 document.querySelectorAll('.formula[data-tex]').forEach(node=>katex.render(node.dataset.tex,node,{throwOnError:false,trust:false}));
 const walker=document.createTreeWalker(document.querySelector('main'),NodeFilter.SHOW_TEXT);
 const nodes=[];while(walker.nextNode())nodes.push(walker.currentNode);
 for(const node of nodes){
  if(node.parentElement.closest('script,style,textarea,input,blockquote,pre,code'))continue;
  const text=node.textContent,pattern=/\\\(([\s\S]*?)\\\)|\\\[([\s\S]*?)\\\]/g;
  if(!pattern.test(text))continue;pattern.lastIndex=0;
  const fragment=document.createDocumentFragment();let last=0,match;
  while((match=pattern.exec(text))){fragment.append(document.createTextNode(text.slice(last,match.index)));const span=document.createElement('span');katex.render(match[1]||match[2],span,{displayMode:match[2]!==undefined,throwOnError:false,trust:false});fragment.append(span);last=pattern.lastIndex;}
  fragment.append(document.createTextNode(text.slice(last)));node.replaceWith(fragment);
 }
}
const video=document.getElementById('lesson-video'),checkpoint=document.getElementById('checkpoint'),waiting=document.getElementById('question-waiting');
function reveal(){document.querySelector('.learn-grid')?.classList.add('writing-active');if(checkpoint){checkpoint.hidden=false;if(waiting)waiting.hidden=true;checkpoint.scrollIntoView({behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'nearest'});}}
if(video&&waiting)video.addEventListener('ended',reveal);
document.getElementById('show-question')?.addEventListener('click',reveal);
