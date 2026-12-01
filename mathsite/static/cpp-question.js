/* Render the small Markdown subset used by course questions without HTML parsing. */
(()=>{'use strict';
function formatCode(source){
  const code=source.replace(/^\n|\n$/g,'');
  // Existing indentation can be the subject of a question. Never rewrite it.
  // Preprocessor lines, comments and raw strings also carry significant newlines.
  if(code.includes('\n')||/#|\/\/|\/\*|R"/.test(code))return code;
  let result='',line='',depth=0,parens=0,quote='',escape=false;
  const flush=()=>{if(line.trim()){result+='    '.repeat(depth)+line.trim()+'\n';line='';}};
  for(let i=0;i<code.length;i++){
    const c=code[i];
    if(quote){line+=c;if(escape)escape=false;else if(c==='\\')escape=true;else if(c===quote)quote='';continue;}
    if(c==='"'||c==="'"){quote=c;line+=c;continue;}
    if(c==='('||c==='[')parens++;
    if(c===')'||c===']')parens--;
    if(c==='{'&&parens===0){line+=c;flush();depth++;}
    else if(c==='}'&&parens===0){flush();depth=Math.max(0,depth-1);line='}';if(!/^\s*(?:;|,|\)|else\b)/.test(code.slice(i+1)))flush();}
    else {line+=c;if(c===';'&&parens===0)flush();}
  }
  flush();return result.trimEnd();
}
function isBlock(code){return code.length>24&&/[;{}]/.test(code)||formatCode(code).includes('\n');}
function codeLine(line){
  const trimmed=line.trim();
  // Quoted Chinese output is code; Chinese prose surrounding it is not.
  const bare=trimmed.replace(/"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/g,'');
  return !!trimmed&&!/[\u3400-\u9fff]/.test(bare)&&
    (/^(?:#|[{}]|(?:int|float|double|char|bool|long|short|unsigned|const|auto|if|else|for|while|do|return|cout|cin|std::)\b)/.test(trimmed)||/[;{}]$/.test(trimmed)||/^[\w\s()[\].+*/%<>=!&|?:,\-]+$/.test(trimmed)&&/[=<>+*/%&|()[\]]/.test(trimmed));
}
function render(target,source){
  target.replaceChildren();target.classList.add('cpp-question-content');
  const pre=code=>{const box=document.createElement('pre'),content=document.createElement('code');box.className='cpp-question-code';box.tabIndex=0;box.setAttribute('aria-label','代码或演算内容，可横向滚动');content.textContent=formatCode(code);box.append(content);target.append(box);};
  const inline=code=>{const node=document.createElement('code');node.className='cpp-question-inline';node.textContent=code;target.append(node);};
  const prose=text=>{
    // Older questions embed a complete statement directly in Chinese prose.
    const start=/\b(?:using|const|unsigned|long|int|float|double|char|bool|string|auto|for|while|if|cout|cin|printf|scanf|std::\w+)\b|\b[A-Za-z_]\w*(?:\[[^\]\n]+\])?\s*(?:=(?!=)|\()/g;
    let from=0,match;
    while((match=start.exec(text))){
      let end=match.index,quote='',escape=false;
      for(;end<text.length;end++){
        const c=text[end];
        if(quote){if(escape)escape=false;else if(c==='\\')escape=true;else if(c===quote)quote='';}
        else if(c==='"'||c==="'")quote=c;
        else if(/[\u3400-\u9fff，。；：！？“”\n]/.test(c))break;
      }
      const code=text.slice(match.index,end).trimEnd();
      if(quote||!/[;}]$/.test(code))continue;
      target.append(document.createTextNode(text.slice(from,match.index)));
      if(isBlock(code))pre(code);else inline(code);
      from=match.index+code.length;start.lastIndex=from;
    }
    target.append(document.createTextNode(text.slice(from)));
  };
  const plain=text=>{
    const lines=text.split('\n');let pending=[];
    const flush=()=>{if(pending.length){pre(pending.join('\n'));pending=[];}};
    lines.forEach((line,i)=>{if(codeLine(line)){pending.push(line);}else{flush();prose(line+(i<lines.length-1?'\n':''));}});flush();
  };
  const pattern=/```(?:cpp|c\+\+|c|text)?[^\S\n]*\n?([\s\S]*?)```|`([^`\n]+)`/g;
  let from=0;
  for(const match of source.matchAll(pattern)){
    plain(source.slice(from,match.index));
    if(match[1]!==undefined)pre(match[1]);
    else if(isBlock(match[2]))pre(match[2]);
    else inline(match[2]);
    from=match.index+match[0].length;
  }
  plain(source.slice(from));
}
window.CppQuestion={render,formatCode};
})();
