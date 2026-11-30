(() => {
  'use strict';
  const data=JSON.parse(document.getElementById('examData').textContent);
  const $=id=>document.getElementById(id);
  const items=new Map(data.items.map(item=>[item.id,item]));
  const cards=new Map([...document.querySelectorAll('[data-question]')].map(card=>[card.dataset.question,card]));
  const normalize=text=>String(text).normalize('NFKC').toLowerCase();
  let rankLimit=40,questionLimit=24,focusedQuestion=null;
  function element(tag,text,className) {const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(className)node.className=className;return node;}
  function knowledgeLink(item) {const link=element('a',item.title);link.href=item.scope==='chapter' ? `../index.html#chapter-${item.chapter}` : `../index.html#k-${item.id.replace(/\./g,'-')}`;return link;}
  function metric(item) {return item.scope!=='chapter' && $('score-mode').value==='linked' ? {score:item.linkedScore,share:item.linkedScoreShare,pending:item.scoreUnknownCount} : {score:item.primaryScore,share:item.scoreShare,pending:item.primaryUnknownCount};}
  function renderRanking() {
    const byChapter=$('rank-scope').value==='chapter';
    $('score-mode').disabled=byChapter;
    if(byChapter)$('score-mode').value='primary';
    $('include-zero').disabled=byChapter;
    const query=normalize($('rank-query').value.trim());
    const list=data.items.filter(item=>item.scope===$('rank-scope').value && (byChapter || $('include-zero').checked || metric(item).score>0 || metric(item).pending>0) && normalize(item.title).includes(query));
    list.sort((a,b)=>Number(a.id==='c:unclassified')-Number(b.id==='c:unclassified') || ($('rank-order').value==='learning' ? (a.order||999)-(b.order||999) || a.title.localeCompare(b.title,'zh') : metric(b).score-metric(a).score || (a.order||999)-(b.order||999) || a.title.localeCompare(b.title,'zh')));
    $('score-heading').textContent=byChapter ? '已核主章节归属分值' : $('score-mode').value==='linked' ? '已核关联分值（允许重叠）' : '已核主考点归属分值';
    const fragment=document.createDocumentFragment();
    list.slice(0,rankLimit).forEach((item,index)=>{
      const row=element('tr');
      row.append(element('td',String(index+1),'rank-number'));
      const title=element('td');
      if(item.scope==='knowledge'||item.chapter)title.append(knowledgeLink(item));else title.append(element('strong',item.title));
      title.append(element('small',item.domain));row.append(title);
      const value=metric(item);
      const count=element('td',`${value.score} 分`);count.append(element('small',`${value.pending} 题分值待核`));row.append(count);
      const rate=element('td');rate.append(element('b',`${value.share.toFixed(2)}%`));const track=element('div',undefined,'rate-track');const fill=element('span');fill.style.width=`${value.share}%`;track.append(fill);rate.append(track,element('small',`固定分母 ${data.summary.totalScore} 分`));row.append(rate);
      const action=element('td');const link=element('a','查看题目 →','show-item');link.href=`#item=${encodeURIComponent(item.id)}`;link.dataset.item=item.id;action.append(link,element('small',`${byChapter ? '归属' : '关联'} ${item.questionCount} 题 / ${item.paperCount} 份卷`));row.append(action);fragment.append(row);
    });
    $('ranking-body').replaceChildren(fragment);
    $('rank-status').textContent=`${byChapter ? '34 个原书章节 + 章节待归属记录。' : ''}匹配 ${list.length} 项，显示 ${Math.min(rankLimit,list.length)} 项。固定分母 ${data.summary.totalScore} 分；已归属覆盖 ${data.summary.scoreCoverage.toFixed(2)}%，当前占比为已核分值下限。${$('score-mode').value==='linked' ? '关联分值允许重叠，各项不可相加。' : '按主考点整题归属，每题只计一次。'}`;
    $('more-ranks').hidden=rankLimit>=list.length;
  }
  function selectedItem() {
    const item=items.get($('item-filter').value);
    const panel=$('selected-item');panel.replaceChildren();panel.hidden=!item;
    if(!item)return;
    if(item.scope==='chapter'){
      panel.append(element('strong',item.title),element('p',`本组 ${item.questionCount} 题，已核 ${item.primaryScore} 分，占全部卷面 ${data.summary.totalScore} 分的 ${item.scoreShare.toFixed(2)}%；${item.primaryUnknownCount} 题分值待核。每题只归入一个主章节，其他考点不重复分配分数。`));
      if(item.chapter){const link=knowledgeLink(item);link.textContent='返回本章导学 →';panel.append(link);}else panel.append(element('p','这组题没有足够内容判断章节；已知分值单列，不计入34章归属合计。'));
      return;
    }
    panel.append(element('strong',item.title),element('p',`主考点已核归属 ${item.primaryScore} 分，占总卷面 ${data.summary.totalScore} 分的 ${item.scoreShare.toFixed(2)}%；主考点题中 ${item.primaryUnknownCount} 题分值待核。`),element('p',`以下显示全部直接关联题目（包括非主考点）：${item.questionCount} 题 / ${item.paperCount} 份卷。关联已核满分 ${item.linkedScore} 分（${item.linkedScoreShare.toFixed(2)}%，允许重叠），其中 ${item.scoreUnknownCount} 题分值待核。`));
    if(item.scope==='knowledge'){const link=knowledgeLink(item);link.textContent='返回知识点与先修路径 →';panel.append(link);}else{
      panel.append(element('p','这是独立统计的综合专题；以下为相关学习项，不将本专题分值重复计入这些项。'));
      const links=element('div',undefined,'links');item.related.forEach(id=>{const target=items.get(id);if(target){const link=knowledgeLink(target);link.className='node-link';links.append(link);}});panel.append(links);
    }
  }
  function renderQuestions() {
    const terms=normalize($('question-query').value.trim()).split(/\s+/).filter(Boolean);
    const item=$('item-filter').value,paper=$('paper-filter').value,type=$('type-filter').value;
    const matched=data.questions.filter(q=>(!paper || q.paperId===paper) && (!item || (item.startsWith('c:') ? q.chapterId===item : [...q.knowledgeIds,...q.topicIds].includes(item))) && (!type || q.type===type) && (!focusedQuestion || focusedQuestion===q.id) && terms.every(term=>normalize(`${q.paperName} ${q.sourceTags} ${q.stemText}`).includes(term)));
    const shown=new Set(matched.slice(0,questionLimit).map(q=>q.id));cards.forEach((card,id)=>{card.hidden=!shown.has(id);});
    $('question-status').textContent=`匹配 ${matched.length} 个题号，显示 ${shown.size} 个${matched.some(q=>q.missing) ? '（包含原文题干缺失记录）' : ''}。此处筛选不会改变上方考频分母。`;
    $('question-empty').hidden=matched.length!==0;$('more-questions').hidden=questionLimit>=matched.length;selectedItem();
  }
  function resetQuestions() {['paper-filter','item-filter','type-filter','question-query'].forEach(id=>{$(id).value='';});focusedQuestion=null;questionLimit=24;}
  function applyHash() {
    const params=new URLSearchParams(location.hash.slice(1));
    if(params.has('item')){
      const id=params.get('item');if(!items.has(id))return;resetQuestions();$('item-filter').value=id;renderQuestions();$('question-bank').scrollIntoView({block:'start'});
    }else if(params.has('paper')){
      const id=params.get('paper');if(!data.papers.some(p=>p.id===id))return;resetQuestions();$('paper-filter').value=id;renderQuestions();$('question-bank').scrollIntoView({block:'start'});
    }else if(params.has('question')){
      const id=params.get('question');if(!cards.has(id))return;resetQuestions();focusedQuestion=id;renderQuestions();$('question-bank').scrollIntoView({block:'start'});
    }
  }
  ['rank-scope','rank-order','score-mode','include-zero'].forEach(id=>$(id).addEventListener('change',()=>{rankLimit=$('rank-scope').value==='chapter' ? 40 : 30;renderRanking();}));
  $('rank-query').addEventListener('input',()=>{rankLimit=$('rank-scope').value==='chapter' ? 40 : 30;renderRanking();});
  $('more-ranks').addEventListener('click',()=>{rankLimit+=50;renderRanking();});
  ['paper-filter','item-filter','type-filter'].forEach(id=>$(id).addEventListener('change',()=>{focusedQuestion=null;questionLimit=24;renderQuestions();}));
  $('question-query').addEventListener('input',()=>{focusedQuestion=null;questionLimit=24;renderQuestions();});
  $('more-questions').addEventListener('click',()=>{questionLimit+=24;renderQuestions();});
  $('reset-questions').addEventListener('click',()=>{resetQuestions();renderQuestions();});
  document.addEventListener('click',event=>{const link=event.target.closest('.show-item');if(!link || event.metaKey || event.ctrlKey || event.shiftKey)return;const next=`#item=${encodeURIComponent(link.dataset.item)}`;if(location.hash===next){event.preventDefault();applyHash();}});
  window.addEventListener('hashchange',applyHash);
  renderRanking();renderQuestions();applyHash();
})();
