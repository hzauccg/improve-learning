# Rebuild the standalone, file://-compatible atlas. Standard-library Ruby only.
require 'json'
require 'cgi'
require 'set'
ROOT = File.expand_path('..', __dir__)
def esc(s); CGI.escapeHTML(s.to_s); end
def dom_id(s); "k-#{s.tr('.', '-')}"; end
def grade(ch)
  return '学习准备' if ch == 0
  %w[七上 七下 八上 八下 九上 九下][[6,12,18,24,30,34].index { |v| ch <= v }]
end
chapters = File.readlines(File.join(ROOT, 'data/chapters.tsv'), encoding: 'utf-8').reject { |l| l.start_with?('#') || l.strip.empty? }.map do |line|
  fields = line.strip.split('|', -1)
  raise "Malformed chapter row: #{line}" unless fields.length == 6
  id, title, question, idea, check, formula = fields
  {id: id.to_i, title: title, question: question, idea: idea, check: check, formula: formula}
end
images = Dir.glob(File.join(ROOT, 'sources', '*.jpg')).sort.map { |p| File.basename(p) }
raise 'Expected 17 original source photos' unless images.length == 17
nodes = []
File.readlines(File.join(ROOT, 'data/catalog.tsv'), encoding: 'utf-8').each do |line|
  next if line.start_with?('#') || line.strip.empty?
  section, topic, domain, photos, requires, entries = line.strip.split('|', -1)
  raise "Malformed row: #{section}" unless entries
  chapter = section[/\d+/].to_i
  chapter = 0 if section.start_with?('S')
  source_numbers = photos.split(',').map(&:to_i)
  entries.split(';').each_with_index do |entry, i|
    match = entry.match(/\A(.+)@(\d+)(?:\^([\d,]+))?\z/)
    raise "Malformed entry: #{entry}" unless match
    title, page, local = match.captures
    kind = photos == '0' ? '补充基础' : (section.start_with?('M') ? '核心模型' : '知识清单')
    source = source_numbers.first
    source = (i == 2 ? 7 : 6) if section == '13.3'
    source = (i < 2 ? 7 : 8) if section == '15.1'
    source = (i == 0 ? 12 : 13) if section == '24.3'
    source = (i < 2 ? 16 : 17) if section == '32.1'
    nodes << {id: "#{section}.#{i + 1}", title: title, section: section, topic: topic, domain: domain,
      chapter: chapter, grade: grade(chapter), page: page.to_i, source: source, kind: kind,
      requires: (requires.split(',') + (local || '').split(',').map { |v| "#{section}.#{v}" }).uniq,
      sourceOrder: nodes.length, sourceImage: source > 0 ? "sources/#{images[source - 1]}" : nil}
  end
end
by_id = nodes.map { |n| [n[:id], n] }.to_h
# Fine-grained editorial prerequisites supersede broad section foundations where needed.
overrides = {
  '15.1.4' => %w[7.3.1 7.3.2 7.3.3],
  '13.2.1' => %w[13.1.1 6.2.5 6.2.6],
  '13.2.2' => %w[13.1.1],
  '13.2.3' => %w[13.1.1 6.2.7],
  '13.2.4' => %w[13.1.1 6.3.5],
  '13.2.5' => %w[13.1.1 7.1.3],
  '18.1.1' => %w[3.1.2 0.1.1],
  '18.1.2' => %w[18.1.1 0.1.1],
  '18.1.3' => %w[18.1.2 17.2.2],
  '18.1.4' => %w[18.1.2 18.1.3],
  '22.1.3' => %w[22.1.2 11.2.3 18.1.1 19.1.1],
  '16.2.4' => %w[16.1.1 2.2.3],
  '29.1.6' => %w[7.3.2 7.3.3],
  '33.1.1' => %w[6.1.4],
  '33.1.2' => %w[33.1.1 7.2.1],
  '33.1.3' => %w[33.1.1 6.2.2],
  '33.1.4' => %w[33.1.2 7.1.2]
}
overrides.each { |id, deps| by_id.fetch(id)[:requires] = deps }
nodes.each { |n| n[:requires].each { |id| raise "Missing prerequisite #{id} for #{n[:id]}" unless by_id[id] } }
# A stable Kahn topological ordering; book order breaks ties among available nodes.
ordered = []
remaining = nodes.dup
seen = Set.new
until remaining.empty?
  candidates = remaining.select { |n| n[:requires].all? { |id| seen.include?(id) } }
  raise "Dependency cycle: #{remaining.map { |n| n[:id] }.join(', ')}" if candidates.empty?
  node = candidates.min_by { |n| [n[:page] == 0 ? -1 : n[:page], n[:sourceOrder]] }
  node[:order] = ordered.length + 1
  node[:level] = 1 + (node[:requires].map { |id| by_id[id][:level] }.max || 0)
  node[:ancestors] = node[:requires].flat_map { |id| [id] + by_id[id][:ancestors] }.uniq
  ordered << node
  seen << node[:id]
  remaining.delete(node)
end
# Remove transitive edges from the displayed graph, keeping the full authored edges in JSON.
ordered.each do |n|
  n[:direct] = n[:requires].reject { |id| n[:requires].any? { |other| other != id && by_id[other][:ancestors].include?(id) } }
end
ordered.each { |n| n[:next] = ordered.select { |other| other[:direct].include?(n[:id]) }.map { |other| other[:id] } }
counts = ordered.group_by { |n| n[:kind] }.transform_values(&:size)
exam_path = File.join(ROOT, 'exams/data/frequency.json')
exam_data = File.file?(exam_path) ? JSON.parse(File.read(exam_path)) : nil
exam_stats = exam_data ? exam_data.fetch('items').select { |item| item['scope'] == 'knowledge' }.map { |item| [item['id'], item] }.to_h : {}
ordered.each do |node|
  stat = exam_stats[node[:id]]
  node[:exam] = stat.slice('questionCount', 'paperCount', 'primaryScore', 'scoreShare', 'linkedScore', 'linkedScoreShare', 'primaryUnknownCount', 'scoreUnknownCount') if stat
end
raise 'Missing a source chapter' unless ordered.select { |n| n[:kind] == '知识清单' }.map { |n| n[:chapter] }.uniq.sort == (1..34).to_a
raise 'Unreferenced source photo' unless ordered.map { |n| n[:source] }.reject(&:zero?).uniq.sort == (1..17).to_a
payload = {version: 2, examSummary: exam_data && exam_data['summary'], title: '初中数学知识依赖地图', counts: counts, sourceCount: images.length,
  chapters: chapters, nodes: ordered, note: '目录知识点与核心模型来自17张本地照片；先修依赖、学习提示与补充基础为编辑整理。'}
File.write(File.join(ROOT, 'data/knowledge.json'), JSON.pretty_generate(payload) + "\n")
def link_for(id, by_id)
  n = by_id.fetch(id)
  "<a href=\"##{dom_id(id)}\" class=\"node-link\" data-node=\"#{id}\">#{esc(n[:title])}<small>##{n[:order]}</small></a>"
end
cards = ordered.map do |n|
  guide = chapters.find { |c| c[:id] == n[:chapter] }
  prereqs = n[:direct].empty? ? '<span class="muted">从这里开始，无本页前置知识。</span>' : n[:direct].map { |id| link_for(id, by_id) }.join
  nexts = n[:next].empty? ? '<span class="muted">可进入本主题综合练习。</span>' : n[:next].map { |id| link_for(id, by_id) }.join
  src = n[:sourceImage] ? "<a href=\"#{esc(n[:sourceImage])}\" target=\"_blank\" rel=\"noopener\">目录照片 #{n[:source]} · 原书 p.#{n[:page]} ↗</a>" : '<span>编辑补充 · 无原书独立目录条目</span>'
  section_label = n[:section].start_with?('M', 'S') || n[:section] == '0.1' || n[:section] == '15.4' ? n[:topic] : "#{n[:section]} #{n[:topic]}"
  exam_stat = exam_stats[n[:id]]
  exam_html = if exam_stat
"<div class=\"exam-frequency #{exam_stat['primaryScore'].zero? ? 'zero' : ''}\"><span>主考点已核归属 <b>#{format('%g', exam_stat['primaryScore'])}</b> 分</span><span>占总卷面 #{format('%g', exam_data['summary']['totalScore'])} 分的 <b>#{format('%.2f', exam_stat['scoreShare'])}%</b> <small>当前下限</small></span><span>主考点题中 #{exam_stat['primaryUnknownCount']} 题分值待核</span><a href=\"exams/index.html#item=#{n[:id]}\">查看对应题目 →</a>#{exam_stat['primaryScore'].zero? ? '<small>0 为当前已核归属分值，不代表不会考查。</small>' : ''}</div>"
  else
    ''
  end
  <<~HTML
  <article class="knowledge" id="#{dom_id(n[:id])}" data-id="#{n[:id]}">
    <details>
      <summary><span class="order">#{format('%03d', n[:order])}</span><span class="point-title">#{esc(n[:title])}<span class="point-meta">#{esc(n[:domain])} · #{n[:grade]} · #{esc(section_label)}</span></span><span class="kind #{n[:kind] == '知识清单' ? '' : 'accent'}">#{n[:kind]}</span><span class="done-mark" aria-label="已掌握" hidden>✓</span></summary>
      <div class="point-body">
        <div class="point-actions"><label><input type="checkbox" class="mastered" data-id="#{n[:id]}"> 已掌握</label><button type="button" data-goal="#{n[:id]}">查看先修路径</button>#{src}</div>
        #{exam_html}
        <h3>先学这些 <small>已省略可沿其他先修项追溯的重复连线</small></h3><div class="links">#{prereqs}</div>
        <h3>接着可以学</h3><div class="links">#{nexts}</div>
        #{guide ? "<p class=\"guide-link\">本章理解线索：#{esc(guide[:question])} <a href=\"#chapter-#{n[:chapter]}\">查看第 #{n[:chapter]} 章导学 ↓</a></p>" : '<p class="guide-link">补齐这项基础后，沿上方后续知识继续学习；补充条目不计入原书知识清单。</p>'}
      </div>
    </details>
  </article>
  HTML
end.join
chapter_exam_stats = exam_data ? exam_data.fetch('chapters', []).select{|c|c['chapter']}.map{|c|[c['chapter'],c]}.to_h : {}
chapter_cards = chapters.map do |c|
stat=chapter_exam_stats[c[:id]]
exam_chapter=stat ? "<div class=\"exam-frequency\"><span>本章归属 #{stat['questionCount']} 题 · 已核 <b>#{format('%g',stat['primaryScore'])}</b> 分 · 总卷面占比 <b>#{format('%.2f',stat['scoreShare'])}%</b>（当前下限）</span><span>#{stat['primaryUnknownCount']} 题分值待核</span><a href=\"exams/index.html#item=#{stat['id']}\">本章真题与分数占比 →</a></div>" : ''
points = ordered.select { |n| n[:chapter] == c[:id] }
  formula = c[:formula].empty? ? '' : "<div class=\"math-display\" data-tex=\"#{esc(c[:formula])}\">#{esc(c[:formula])}</div>"
  <<~HTML
  <details class="chapter-guide" id="chapter-#{c[:id]}"><summary><small>#{grade(c[:id])} · 第 #{c[:id]} 章</small><strong>#{esc(c[:title])}</strong><span>#{esc(c[:question])}</span></summary><div class="chapter-body">#{c[:id]==20 ? '<p><a class="button primary" href="lessons/pythagorean/index.html">勾股定理交互讲义 · 从图形推导知识 →</a></p><p><a class="button primary" href="diagnostics/pythagorean/index.html">勾股定理诊断试卷 · 作答并导出 →</a></p>' : ''}#{exam_chapter}<p>#{esc(c[:idea])}</p>#{formula}<p class="check"><b>检查理解</b> #{esc(c[:check])}</p><a href="##{dom_id(points.first[:id])}" class="node-link" data-node="#{points.first[:id]}">从本章最早可学的知识点开始 →</a></div></details>
  HTML
end.join
sources = images.each_with_index.map do |file, i|
  points = ordered.select { |n| n[:source] == i + 1 }
  "<a class=\"source-photo\" href=\"sources/#{esc(file)}\" target=\"_blank\" rel=\"noopener\"><img src=\"sources/#{esc(file)}\" loading=\"lazy\" width=\"128\" height=\"171\" alt=\"原始目录照片 #{i+1}\"><span>目录 #{format('%02d', i+1)}<small>原书 p.#{points.map { |n| n[:page] }.min}–#{points.map { |n| n[:page] }.max} · #{points.size} 条</small></span></a>"
end.join
options = ->(values) { values.map { |v| "<option>#{esc(v)}</option>" }.join }
html = <<~HTML
<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="根据17张目录照片整理的初中数学全知识清单。按前置依赖排序，覆盖七至九年级34章，支持学习路径、搜索、原书页码核对和学习进度。"><title>初中数学 · 知识依赖地图</title><link rel="stylesheet" href="atlas.css"><link rel="stylesheet" href="exams/exam.css"><link rel="stylesheet" href="../../线性代数/vendor/katex/katex.min.css"><script defer src="../../线性代数/vendor/katex/katex.min.js"></script><script defer src="../../线性代数/math-render.js"></script><script defer src="atlas.js"></script></head>
<body><a class="skip" href="#knowledge-list">跳转到知识清单</a>
<header class="topbar"><a class="brand" href="#"><span class="brand-mark">∴</span>学习地图 <span>/ 初中数学</span></a><nav aria-label="页面导航"><a href="exams/index.html">真题与考频</a><a href="#chapter-guides">34 章导学</a><a href="#sources">资料出处</a></nav></header>
<main>
<section class="hero"><div><div class="eyebrow">JUNIOR MATHEMATICS · A MAP OF CONNECTIONS</div><h1>每一步，都有来处。</h1><p class="hero-subtitle">初中数学知识依赖地图</p><p class="intro">从有理数走到函数、几何与概率。把知识点连成一条走得通的学习路线：先理解基础，再进入需要它的下一步。</p><a class="primary button" href="#knowledge-list">开始浏览全部知识点 ↓</a></div><div class="hero-map" aria-label="代数学习路径示例"><span class="map-start">有理数运算</span><i>↓</i><span>代数式与整式</span><div class="map-fork"><div><i>↙</i><span>方程与不等式</span></div><div><i>↘</i><span>坐标与图象</span></div></div><i>↓</i><span class="map-end">函数与实际问题</span><small>一条主线示意 · 完整先修关系见知识点</small></div></section>
<section class="stats" aria-label="收录统计"><div><b>#{counts['知识清单']}</b><span>原书知识清单条目</span></div><div><b>#{counts['核心模型']}</b><span>核心模型</span></div><div><b>#{counts['补充基础']}</b><span>补充基础</span></div><div><b>34 <em>/ 17</em></b><span>章节 / 目录照片</span></div></section>
<div class="scope-note"><b>如何使用</b><p>默认顺序保证每项前置知识排在它之前；相互独立的分支可以并行学习，这不是唯一顺序。先修关系和导学提示为编辑整理，原书知识清单与核心模型保留出处。目录中的“考试清单／考法／考向”不作为新的独立知识点重复计数。</p></div>
<section class="wide-section exam-bridge"><div><h2>按原书 34 章，整理中考真题</h2><p>32 份精选卷共 #{format('%g', exam_data['summary']['totalScore'])} 分，按主考点归入原书 34 章，按各章分数占比排序；展开下方章节导学可进入本章题目。当前已归属 #{format('%g', exam_data['summary']['assignedScore'])} 分（#{format('%.2f', exam_data['summary']['scoreCoverage'])}%）；待归属 #{format('%g', exam_data['summary']['unallocatedScore'])} 分保留在分母，占比为已核下限。</p></div><a class="button primary" href="exams/index.html">查看真题与出题频率 →</a></section><div class="workspace">
<aside class="sidebar" aria-label="筛选与学习进度"><h2>找到你的下一步</h2><label class="field">搜索知识点<input id="search" type="search" placeholder="例如：配方法、箱线图…" autocomplete="off"></label><div class="filter-grid"><label class="field">知识领域<select id="domain"><option value="">全部领域</option>#{options.call(ordered.map { |n| n[:domain] }.uniq)}</select></label><label class="field">原书年级<select id="grade"><option value="">全部年级</option>#{options.call(%w[学习准备 七上 七下 八上 八下 九上 九下])}</select></label><label class="field">条目类型<select id="kind"><option value="">全部类型</option>#{options.call(%w[知识清单 核心模型 补充基础])}</select></label><label class="field">学习状态<select id="status"><option value="">全部状态</option><option value="ready">现在可学</option><option value="pending">尚未掌握</option><option value="done">已掌握</option></select></label></div><button id="reset-filters" type="button">清除筛选</button><div class="progress-panel"><div><b id="progress-text">0 / #{nodes.length}</b><span>已掌握</span></div><progress id="progress" max="#{nodes.length}" value="0">0</progress><small>进度保存在当前浏览器。<span id="storage-notice"></span></small></div><p class="sidebar-note">“现在可学”表示尚未掌握，且它的直接先修项均已标记掌握。筛选后若缺少前置项，点击先修链接会自动显示它。</p><button id="print" type="button">打印当前清单</button><p class="sidebar-note">默认打印显示出的知识点、先修关系及出处；导学按展开状态打印。</p></aside>
<div class="content">
<section id="route-panel" class="route-panel" hidden tabindex="-1" aria-labelledby="route-title"><div class="section-heading"><div><div class="eyebrow">YOUR LEARNING PATH</div><h2 id="route-title">目标学习路径</h2></div><button id="close-route" type="button">关闭路径</button></div><p id="route-summary"></p><div class="route-actions"><button id="route-only" class="primary" type="button">只看这条路径</button><button id="route-all" type="button">返回全部知识点</button></div><ol id="route-list"></ol></section>
<section id="knowledge-list" aria-labelledby="list-title"><div class="section-heading list-heading"><div><div class="eyebrow">THE COMPLETE KNOWLEDGE LIST</div><h2 id="list-title">全部 #{nodes.length} 个知识点</h2><p id="list-count" role="status">#{nodes.length} / #{nodes.length} 项 · 按依赖顺序</p></div><label class="sort-field">排列方式<select id="sort"><option value="dependency">先修依赖顺序</option><option value="book">原书章节顺序</option><option value="frequency">分值占比顺序</option></select></label></div><p class="list-tip">展开知识点，查看前置关系与出处。左侧编号始终代表依赖顺序。</p><div id="cards">#{cards}</div><div id="empty" class="empty" hidden>没有匹配的知识点。试试更短的关键词，或清除筛选。</div></section>
</div></div>
<section id="chapter-guides" class="wide-section"><div class="section-heading"><div><div class="eyebrow">UNDERSTAND BEFORE YOU MEMORIZE</div><h2>34 章导学 · 把规则想明白</h2></div><button id="expand-guides" type="button">展开全部导学</button></div><p class="muted">这部分按原书章节排列，用于理解每章的核心问题、知识联系和适用条件；学习依赖顺序以上方清单为准。</p><div class="chapter-grid">#{chapter_cards}</div></section>
<section id="sources" class="wide-section sources"><div class="eyebrow">TRACEABLE TO THE SOURCE</div><h2>每一个条目，都能回到原始目录</h2><p>来源：本地 <code>~/Downloads/mids</code> 中的 17 张目录照片，覆盖七上至九下。页码是目录标注的原书页码，照片只包含目录，不是正文。点击照片可查看原图。</p><details><summary>查看 17 张原始目录照片</summary><div class="source-grid">#{sources}</div></details><div class="source-links"><a href="data/catalog.tsv" download>下载原始条目表</a><a href="data/knowledge.json" download>下载知识点与依赖数据</a></div><p class="muted">“小学前置”和“补充”共 #{counts['补充基础']} 项为衔接说明；模型归入相关章节。目录中的“综合与实践：最短路径问题”保留为专题，未声称它有原书节号。导学是独立整理的简要说明，不替代教材正文。</p></section>
</main><footer>初中数学知识依赖地图 · 资料整理于 2026 年 11 月 · 本地可打开，无需联网</footer><div id="notice" role="status" class="notice"></div><noscript><p>已显示完整依赖排序清单。搜索、路径筛选和进度记录需要启用 JavaScript；知识点、先修链接和照片仍可阅读。</p></noscript><script id="knowledgeData" type="application/json">#{JSON.generate(payload).gsub('<', '\\u003c')}</script></body></html>
HTML
File.write(File.join(ROOT, 'index.html'), html)
puts "Built #{nodes.length} nodes: #{counts.inspect}; #{chapters.length} chapters; #{images.length} photos."
