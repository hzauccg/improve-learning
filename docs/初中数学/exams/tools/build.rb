require 'json';require 'cgi';require 'csv';require 'open3'
ROOT=File.expand_path('..',__dir__)
def h(s);CGI.escapeHTML(s.to_s);end
def points(n);format('%g',n);end
def pct(n);format('%.2f',n);end
def kid(id);'k-'+id.tr('.','-');end
def json_script(x);JSON.generate(x).gsub('<','\\u003c');end
data=JSON.parse(File.read(File.join(ROOT,'data/exams.json')))
items=data['items'].map{|i|[i['id'],i]}.to_h
papers=data['papers']; summary=data['summary']
chapters=data.fetch('chapters'); chapter_by_id=chapters.map{|c|[c['id'],c]}.to_h
jsc='/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc'
katex=File.expand_path('../../../线性代数/vendor/katex/katex.min.js',ROOT)
formulas=File.join(ROOT,'data/formulas.json')
code="load(#{katex.to_json}); var out={}; JSON.parse(readFile(#{formulas.to_json})).forEach(t=>{out[t]=katex.renderToString(t,{throwOnError:true,strict:'ignore',output:'htmlAndMathml'});}); print(JSON.stringify(out));"
math_json,status=Open3.capture2(jsc,'-e',code);raise 'Formula rendering failed' unless status.success?
MATH_HTML=JSON.parse(math_json)
def render_math(html)
  html.gsub(/<span class="formula" data-tex="([^"]*)">.*?<\/span>/m) do
    latex=CGI.unescapeHTML($1)
    "<span class=\"formula\" data-tex=\"#{h(latex)}\">#{MATH_HTML.fetch(latex)}</span>"
  end
end
def frame(title,body,script='')
  <<~HTML
  <!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>#{h(title)} · 初中数学</title><link rel="stylesheet" href="../atlas.css"><link rel="stylesheet" href="exam.css"><link rel="stylesheet" href="../../../线性代数/vendor/katex/katex.min.css">#{script}</head><body><a class="skip" href="#main">跳转到内容</a><header class="topbar"><a class="brand" href="../index.html"><span class="brand-mark">∴</span>初中数学 <span>/ 真题与考频</span></a><nav aria-label="页面导航"><a href="../index.html">知识地图</a><a href="index.html#frequency">章节占比</a><a href="index.html#chapter-questions">按章练习</a></nav></header><main id="main">#{body}</main><footer>仅统计所提供的 32 份精选资料 · 关联可追溯至原卷考点与解析 · 本地离线可阅读</footer></body></html>
  HTML
end
papers.each do |paper|
  qs=paper['questions'].map do |q|
    targets=(q['knowledgeIds']+q['topicIds']).map{|id|i=items.fetch(id);href=i['scope']=='knowledge' ? "../index.html##{kid(id)}" : "index.html#item=#{id}";"<a class=\"node-link\" href=\"#{h(href)}\">#{h(i['title'])}<small>#{i['scope']=='knowledge' ? '知识点' : '专题'}</small></a>"}.join
    evidence=q['mapping'].map{|m|"<li><b>#{h(items.fetch(m['target'])['title'])}</b> ← #{h(m['basis'])}「#{h(m['evidence'])}」</li>"}.join
    missing=q['missing'] ? '<p class="missing">原文件题干为“略”，没有可恢复的题目内容。本题保留题号，卷面分值仍保留在总分分母中，不归属到知识点。</p>' : ''
score_label=q['score'] ? "#{points(q['score'])} 分" : '分值待核'
primary=q['primaryId'] ? h(items.fetch(q['primaryId'])['title']) : '无法归属（题干缺失）'
score_source=if q['scoreEvidence']
  ev=q['scoreEvidence'];"<p>#{h(ev['method'])}：#{h(ev['text'])}</p><a href=\"#{h(ev['source'])}\">核对分值来源 ↗</a>"
else
  '<p>原卷仅列大题合计，未列本题分值；保留空缺，不平均分配。</p>'
end
score_note="<details class=\"evidence score-evidence\"><summary>#{score_label} · 主考点：#{primary}</summary>#{score_source}<p>#{h(q['allocationBasis'])}</p><p>#{q['score'].nil? ? '分值核实后再计入归属分值。' : q['missing'] ? '题干缺失，本题分数列入待归属部分。' : "本题 #{points(q['score'])} 分全部归属上述主考点，其他关联仅作学习参考。"}</p></details>"
<<~HTML
<article class="exam-question" id="q-#{q['number']}"><header><h2>第 #{q['number']} 题 <span>#{h(q['type'])} · #{score_label}</span></h2><a href="index.html#question=#{q['id']}">在题库中查看关联</a></header>#{missing}<p class="chapter-assignment"><a href="index.html#item=#{h(q['chapterId'])}">#{h(chapter_by_id.fetch(q['chapterId'])['title'])} · 查看本章题目 →</a><small>#{h(q['chapterBasis'])}</small></p>#{score_note}<div class="question-text">#{render_math(q['stemHtml'])}</div><div class="question-associations"><p><b>原卷考点</b> #{h(q['sourceTags'].empty? ? '未提供' : q['sourceTags'])}</p><div class="links">#{targets}</div></div>#{evidence.empty? ? '' : "<details class=\"evidence\"><summary>查看关联依据</summary><ul>#{evidence}</ul><p>专题不自动累计到子知识点；也不把先修知识算作本题直接考点。</p></details>"}<details class="answer"><summary>展开原卷答案与解析</summary><div class="answer-body question-text">#{render_math(q['answerHtml'])}</div></details></article>
    HTML
  end.join
  nav=paper['questions'].map{|q|"<a href=\"#q-#{q['number']}\"#{q['missing'] ? ' class="omitted"' : ''}>#{q['number']}</a>"}.join
  body="<section class=\"paper-heading\"><div class=\"eyebrow\">ORIGINAL PAPER · #{paper['id'].upcase}</div><h1>#{h(paper['name'])}</h1><p>卷面总分 #{points(paper['totalScore'])} 分；已核实到单题 #{points(paper['knownQuestionScore'])} 分，尚待核实 #{points(paper['totalScore']-paper['knownQuestionScore'])} 分。题干、配图与折叠解析由原始 Word 整理。</p><a class=\"button\" href=\"#{h(paper['sourceFile'])}\" download>下载原始 Word 试卷</a><a class=\"button\" href=\"index.html#paper=#{paper['id']}\">按本卷筛选题库</a><nav class=\"question-jump\" aria-label=\"题号跳转\">#{nav}</nav></section><div class=\"paper-questions\">#{qs}</div>"
  File.write(File.join(ROOT,paper['id']+'.html'),frame(paper['name'],body))
end
ranked=chapters.sort_by{|i|[i['chapter'] ? 0 : 1,-i['primaryScore'],i['order']]}
rankrows=ranked.map.with_index do |i,n|
  "<tr data-item=\"#{h(i['id'])}\"><td class=\"rank-number\">#{n+1}</td><td><a href=\"#item=#{h(i['id'])}\" class=\"show-item\" data-item=\"#{h(i['id'])}\">#{h(i['title'])}</a><small>#{h(i['domain'])}</small></td><td>#{points(i['primaryScore'])} 分<small>本组 #{i['primaryUnknownCount']} 题分值待核</small></td><td><b>#{pct(i['scoreShare'])}%</b><small>固定分母 #{points(summary['totalScore'])} 分</small></td><td><a href=\"#item=#{h(i['id'])}\" class=\"show-item\" data-item=\"#{h(i['id'])}\">查看题目 →</a><small>关联 #{i['questionCount']} 题 / #{i['paperCount']} 份卷</small></td></tr>"
end.join
paper_options=papers.map{|p|"<option value=\"#{p['id']}\">#{h(p['name'])}</option>"}.join
item_options=(chapters+data['items']).map{|i|"<option value=\"#{h(i['id'])}\">#{h(i['title'])}#{i['scope']=='topic' ? '〔综合专题〕' : ''}</option>"}.join
paper_cards=papers.map{|p|"<a class=\"paper-link\" href=\"#{p['id']}.html\"><small>#{p['id'].upcase} · #{p['questionCount']} 个题号</small><strong>#{h(p['name'].sub('2026年','').sub('中考数学试卷',''))}</strong><span>#{points(p['totalScore'])} 分 · 已核 #{points(p['knownQuestionScore'])} 分 ↗</span></a>"}.join
questions=papers.flat_map{|p|p['questions'].map{|q|q.merge('paperName'=>p['name'])}}
question_cards=questions.map{|q|"<article class=\"question-index-card\" data-question=\"#{q['id']}\"><div><span class=\"tag\">#{h(q['type'])}</span><span class=\"tag\">#{q['score'] ? points(q['score'])+' 分' : '分值待核'}</span>#{q['missing'] ? '<span class="missing-tag">题干缺失 · 不归属</span>' : ''}<h3><a href=\"#{q['paperId']}.html#q-#{q['number']}\">#{h(q['paperName'].sub('2026年','').sub('中考数学试卷',''))} · 第 #{q['number']} 题 ↗</a></h3><p class=\"question-chapter\">#{h(chapter_by_id.fetch(q['chapterId'])['title'])}</p><p>#{h(q['sourceTags'].empty? ? '原文未提供考点' : q['sourceTags'])}</p></div><a class=\"button\" href=\"#{q['paperId']}.html#q-#{q['number']}\">题干 / 配图 / 解析</a></article>"}.join
csv=CSV.generate do |out|
  out<<%w[ID 统计层级 知识点或专题 主考点归属分值 总卷面分值 分值占比百分比 主考点待核题数 关联分值_允许重叠 关联分值占比百分比 关联待核题数 关联题数_辅助 覆盖卷数_辅助 归属题号 关联题号]
  data['items'].each{|i|out<<[i['id'],i['scope']=='knowledge' ? '知识点' : '综合专题',i['title'],i['primaryScore'],summary['totalScore'],i['scoreShare'],i['primaryUnknownCount'],i['linkedScore'],i['linkedScoreShare'],i['scoreUnknownCount'],i['questionCount'],i['paperCount'],i['primaryQuestionIds'].join(';'),i['questionIds'].join(';')]}
end
File.write(File.join(ROOT,'data/frequency.csv'),"\uFEFF"+csv)
audit_csv=CSV.generate do |out|
  out<<%w[题号 试卷 卷面总分 单题分值 状态 主考点ID 主考点 归属分值 分值来源 分值证据 归属规则 章节ID 章节 章节归属依据]
  questions.each do |q|
    paper=papers.find{|p|p['id']==q['paperId']};ev=q['scoreEvidence']||{}
    out<<[q['id'],q['paperName'],paper['totalScore'],q['score'],q['scoreStatus'],q['primaryId'],items[q['primaryId']]&.fetch('title'),q['scoreAllocation'].sum{|a|a['score']},ev['source'],ev['text'],q['allocationBasis'],q['chapterId'],chapter_by_id.fetch(q['chapterId'])['title'],q['chapterBasis']]
  end
end
File.write(File.join(ROOT,'data/score-audit.csv'),"\uFEFF"+audit_csv)
audit_rows=papers.map do |p|
  flags=p['scoreSections'].select{|sec|sec['countMismatch']}.map{|sec|"原文题数与实际不符：#{h(sec['heading'])}；保留原文总分"}.join('；')
  "<tr><td><a href=\"#{p['id']}.html\">#{h(p['name'])}</a>#{flags.empty? ? '' : "<small class=\"missing\">#{flags}</small>"}</td><td>#{points(p['totalScore'])}</td><td>#{points(p['knownQuestionScore'])}</td><td>#{points(p['totalScore']-p['knownQuestionScore'])}</td><td>#{p['questions'].count{|q|q['score'].nil?}} 题</td></tr>"
end.join
chapter_csv=CSV.generate do |out|
  out<<%w[章节ID 章号 章节 册次 归属题数 已核分值 总卷面分值 分数占比百分比 分值待核题数 归属题号]
  chapters.each{|c|out<<[c['id'],c['chapter'],c['title'],c['domain'],c['questionCount'],c['primaryScore'],summary['totalScore'],c['scoreShare'],c['primaryUnknownCount'],c['questionIds'].join(';')]}
end
File.write(File.join(ROOT,'data/chapter-frequency.csv'),"\uFEFF"+chapter_csv)
chapter_questions=chapters.map do |c|
  qs=questions.select{|q|q['chapterId']==c['id']}
  links=qs.map{|q|"<li data-chapter-question=\"#{q['id']}\"><a href=\"#{q['paperId']}.html#q-#{q['number']}\">#{h(q['paperName'].sub('2026年','').sub('中考数学试卷',''))} · 第 #{q['number']} 题</a><span>#{h(q['type'])} · #{q['score'] ? points(q['score'])+' 分' : '分值待核'}</span><small>#{h(q['sourceTags'])}</small></li>"}.join
  "<details class=\"chapter-exams\" id=\"chapter-set-#{c['chapter']||'unclassified'}\"><summary><strong>#{h(c['title'])}</strong><span>#{c['questionCount']} 题 · 已核 #{points(c['primaryScore'])} 分 · 占 #{pct(c['scoreShare'])}%</span></summary><div class=\"chapter-exams-body\"><p>#{c['primaryUnknownCount']} 题分值待核；总卷面分母 #{points(summary['totalScore'])} 分。每题只列入一个主章节。</p><a class=\"button\" href=\"#item=#{h(c['id'])}\">筛选本章题目 →</a>#{c['chapter'] ? "<a class=\"button\" href=\"../index.html#chapter-#{c['chapter']}\">本章导学 →</a>" : ''}#{qs.empty? ? '<p>本批资料暂无题目归入本章，不代表不会考查。</p>' : "<ul>#{links}</ul>"}</div></details>"
end.join
body=<<~HTML
<section class="exam-hero"><div><div class="eyebrow">EXAM SCORES × KNOWLEDGE MAP</div><h1>按课本章节，整理真题与分数占比。</h1><p>沿用原目录的 34 章。每道题归入一个主章节，章节分数占比 = 本章已核归属分数 ÷ 全部试卷总分。</p><a class="button primary" href="#frequency">查看分值占比 ↓</a><a class="button" href="#chapter-questions">按章节浏览考题</a></div><div class="exam-hero-note"><b>当前统计尚不完整</b><p>#{summary['paperCount']} 份卷共 #{points(summary['totalScore'])} 分，已核到单题 #{points(summary['knownScore'])} 分；其中 #{points(summary['excludedKnownScore'])} 分题干缺失。已归属覆盖率 #{pct(summary['scoreCoverage'])}%。当前占比是已核分值的下限，排名可能随补充分值变化。</p><a href="#methodology">查看归属规则与缺失说明 →</a></div></section>
<section class="stats"><div><b>#{points(summary['totalScore'])}</b><span>总卷面分 · 固定分母</span></div><div><b>#{points(summary['assignedScore'])}</b><span>已核并归属到主考点的分值</span></div><div><b>#{points(summary['unallocatedScore'])}</b><span>待归属 · 含 #{points(summary['excludedKnownScore'])} 分题干缺失</span></div><div><b>#{pct(summary['scoreCoverage'])}%</b><span>已归属分值覆盖率</span></div></section>
<section class="wide-section methodology" id="methodology"><details open><summary>章节分类与分值统计口径</summary><div><p><b>章节粒度沿用原书目录的 34 章。</b>细知识点直接沿用所在章节；综合专题通过章节对应规则和逐题复核归入一个主章节，绝不将整题分数重复累计到多个章。每题展示归章依据，章节汇总是独立聚合，不把“知识点统计 + 专题统计”简单相加。2 道题干缺失记录列入“章节待归属”。</p><p><b>默认考频 = 已核主考点归属分值 ÷ #{points(summary['totalScore'])} 分。</b>没有分步评分细则的综合题，整题分数归属一个主考点；不按题数等权，也不按试卷等权。分母保留尚未核实的分数，不仅使用已核分值。</p><p>主考点按原卷首列考点确定；同位置取更具体标签，宽泛标签保留综合专题。单一人工细化或解析唯一明确的全等判定可替代宽泛标签。这是可核对的编辑归属规则，并非官方分步评分；每题提供主考点与证据。其他关联只作学习参考。</p><p><b>待核实：#{summary['scoreUnknownQuestionCount']} 题、#{points(summary['unresolvedScore'])} 分。</b>原始资料中很多解答题只给大题合计，未给各题分值，保持空缺，绝不均分。南京第 12 题已知 2 分但题干为“略”，不归属考点；第 21 题题干与单题分值均缺失。#{points(summary['assignedScore'])} 分已归属 + #{points(summary['unallocatedScore'])} 分待归属 = #{points(summary['totalScore'])} 分。</p><p>可切换的“关联分值覆盖”将每题满分计入所有直接关联项，<b>允许重叠，不能相加为 100%</b>。知识点与综合专题分开排名，专题不重复分配给子知识点或先修知识。0 分只表示当前已核归属为 0；结果仅描述本批精选资料，不是全国总体概率。</p></div></details></section>
<section class="wide-section" id="frequency"><div class="section-heading"><div><div class="eyebrow">SCORE SHARE IN THIS COLLECTION</div><h2>各章分数占比</h2></div><a class="button" href="data/chapter-frequency.csv" download>下载章节统计 CSV</a></div><div class="exam-filters rank-filters"><label>统计层级<select id="rank-scope"><option value="chapter">原书 34 章（默认）</option><option value="knowledge">370 个知识点</option><option value="topic">综合专题（单独统计）</option></select></label><label>分值口径<select id="score-mode"><option value="primary">主考点归属（不重复）</option><option value="linked">关联分值覆盖（允许重叠）</option></select></label><label>搜索名称<input id="rank-query" type="search" placeholder="例如：勾股定理"></label><label>排序<select id="rank-order"><option value="score">分值占比优先</option><option value="learning">章节 / 学习顺序</option></select></label><label class="check-filter"><input id="include-zero" type="checkbox">显示全部零分项</label></div><p class="results-note" id="rank-status" role="status">固定分母 #{points(summary['totalScore'])} 分；分值未核全，当前占比为下限。</p><div class="table-scroll ranking"><table><thead><tr><th>序号</th><th>章节 / 知识点 / 专题</th><th id="score-heading">已核主章节归属分值</th><th>占总卷面分</th><th>对应题目（题量仅作参考）</th></tr></thead><tbody id="ranking-body">#{rankrows}</tbody></table></div><button class="load-more" id="more-ranks" type="button" hidden>显示更多统计项</button><p class="results-note">章节模式完整列出 34 章与待归属记录，仅使用不重复的主章节归属。章节已核 #{points(summary['chapterAssignedScore'])} 分 + 章节待归属已知 #{points(summary['chapterUnassignedKnownScore'])} 分 + 单题分值待核 #{points(summary['unresolvedScore'])} 分 = #{points(summary['totalScore'])} 分；占比尚为已核下限。</p></section>
<section class="wide-section" id="chapter-questions"><div class="section-heading"><div><div class="eyebrow">QUESTIONS BY TEXTBOOK CHAPTER</div><h2>按章整理的考题</h2></div><a class="button" href="data/chapter-frequency.json" download>下载章节与题号</a></div><p class="results-note">按原书章序排列，展开查看本章全部题目；点击题号阅读题干、配图与解析。跨章题只在主章节出现一次。</p><div class="chapter-exam-list">#{chapter_questions}</div><div class="source-links"><a href="data/chapter-rules.tsv" download>章节对应规则</a><a href="data/chapter-reviewed.tsv" download>跨章题逐题归属依据</a></div></section>
<section class="wide-section" id="score-audit"><div class="section-heading"><div><div class="eyebrow">SCORING EVIDENCE</div><h2>分值收集与核对</h2></div><a class="button" href="data/score-audit.csv" download>下载逐题分值与来源</a></div><p>#{summary['fullyScoredPaperCount']} / #{summary['paperCount']} 份卷已核全单题分值。已知大题合计不等于已知各题分值；待核部分保留在总分中。</p><details><summary>展开 32 份试卷的分值台账</summary><div class="table-scroll"><table><thead><tr><th>试卷</th><th>卷面总分</th><th>已核单题分值</th><th>单题分值待核</th><th>待核题数</th></tr></thead><tbody>#{audit_rows}</tbody></table></div></details><div class="source-links"><a href="data/score-audit.json" download>完整分值台账 JSON</a><a href="data/score-overrides.tsv" download>补充分值与同题来源</a></div></section>
<section class="wide-section" id="question-bank"><div class="section-heading"><div><div class="eyebrow">FIND A QUESTION, FOLLOW ITS CONNECTIONS</div><h2>真题索引</h2></div><button id="reset-questions" type="button">清除题库筛选</button></div><div class="exam-filters"><label>试卷<select id="paper-filter"><option value="">全部 32 份试卷</option>#{paper_options}</select></label><label>章节 / 知识点 / 专题<select id="item-filter"><option value="">全部章节与考点</option>#{item_options}</select></label><label>题型<select id="type-filter"><option value="">全部题型</option><option>选择题</option><option>填空题</option><option>解答题</option></select></label><label>关键词<input id="question-query" type="search" placeholder="搜索题干、原卷考点"></label></div><div id="selected-item" class="selection-note" hidden></div><p class="results-note" id="question-status" role="status">共 795 个原卷题号，含 2 个题干缺失记录。</p><div id="question-results">#{question_cards}</div><p id="question-empty" class="empty" hidden>没有匹配题目，可调整知识点或试卷筛选。</p><button class="load-more" id="more-questions" type="button" hidden>显示更多题目</button></section>
<section class="wide-section" id="papers"><div class="eyebrow">SOURCE PAPERS</div><h2>原卷目录</h2><p class="results-note">每份卷都提供逐题 HTML 与未经修改的 Word 原文件。</p><div class="paper-grid">#{paper_cards}</div><div class="source-links"><a href="data/frequency.csv" download>细知识点统计 CSV</a><a href="data/frequency.json" download>下载统计与关联题号</a><a href="data/exams.json" download>下载题目与关联依据</a><a href="data/mapping-rules.tsv" download>下载考点对应规则</a><a href="data/reviewed-links.tsv" download>下载逐题复核记录</a></div></section>
HTML
# Small metadata only: full question content is already in per-paper HTML and the JSON download.
client={summary:summary,items:chapters+data['items'],papers:papers.map{|p|p.reject{|k,v|k=='questions'}},questions:questions.map{|q|q.reject{|k,v|%w[stemHtml answerHtml answerText mapping].include?(k)}}}
body+="<script id=\"examData\" type=\"application/json\">#{json_script(client)}</script><noscript><p>已显示全部统计项和题目索引；交互筛选需要 JavaScript。原卷页面、答案折叠与知识点链接可以直接使用。</p></noscript>"
File.write(File.join(ROOT,'index.html'),frame('中考真题与知识点考频',body,'<script defer src="exam.js"></script>'))
puts "Built #{papers.size} paper pages, exam index, and frequency CSV; #{MATH_HTML.size} formulas prerendered."
