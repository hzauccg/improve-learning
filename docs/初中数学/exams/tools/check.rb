require 'json';require 'cgi';require 'digest';require 'set';require 'csv'
ROOT=File.expand_path('..',__dir__)
def assert(ok,message);raise message unless ok;end
data=JSON.parse(File.read(File.join(ROOT,'data/exams.json')))
papers=data.fetch('papers');questions=papers.flat_map{|p|p['questions']};valid=questions.reject{|q|q['missing']}
items=data.fetch('items').map{|i|[i['id'],i]}.to_h
chapters=data.fetch('chapters');chapter_ids=chapters.map{|c|c['id']}
assert(chapters.map{|c|c['chapter']}.compact==(1..34).to_a,'Must preserve the original 34 chapters')
assert(chapters.flat_map{|c|c['questionIds']}.sort==questions.map{|q|q['id']}.sort,'Every question must occur in exactly one chapter group')
chapters.each do |c|
  qs=questions.select{|q|q['chapterId']==c['id']}
  score=qs.sum{|q|q['score']||0}
  assert(c['questionIds']==qs.map{|q|q['id']},"Wrong chapter questions #{c['id']}")
  assert(c['primaryScore']==score && c['scoreShare']==(score*100.0/4080).round(4),"Chapter score mismatch #{c['id']}")
  assert(c['questionCount']==qs.size && c['primaryUnknownCount']==qs.count{|q|q['score'].nil?},"Chapter count mismatch #{c['id']}")
  assert(qs.all?{|q|!q['chapterBasis'].to_s.empty?},'Chapter assignment must have evidence')
end
assert(chapters.select{|c|c['chapter']}.sum{|c|c['primaryScore']}==1979,'Chapter score double counting or loss')
assert(chapters.sum{|c|c['primaryScore']}+data['summary']['unresolvedScore']==4080,'Chapter totals plus unverified scores must conserve paper total')
assert(chapters.last['questionIds']==%w[p16-q12 p16-q21] && chapters.last['primaryScore']==2,'Missing questions must be separate')
assert(questions.find{|q|q['id']=='p27-q11'}['chapterId']=='c:4','Polynomial add-only exception must not be assigned to multiplication')
assert(questions.find{|q|q['id']=='p20-q22'}['chapterId']=='c:12','Statistics chart interpretation must be separate from data analysis')
assert(questions.find{|q|q['id']=='p03-q24'}['chapterId']=='c:30','Circle tangency must be separate from general circle properties')
assert(papers.size==32 && questions.size==795 && valid.size==793,'Unexpected sample size')
assert(questions.map{|q|q['id']}.uniq.size==795,'Duplicate question ID')
assert(questions.select{|q|q['missing']}.map{|q|q['id']}==%w[p16-q12 p16-q21],'Unexpected missing questions')
questions.each do |q|
  ids=q['knowledgeIds']+q['topicIds']
  assert(ids.uniq==ids,"Duplicate association in #{q['id']}")
  assert(q['missing'] ? ids.empty? : !ids.empty?,"Missing or spurious association #{q['id']}")
  assert(q['answerHtml'].size>0,"Missing answer #{q['id']}")
  assert(q['mapping'].all?{|m|items.key?(m['target']) && !m['evidence'].empty?},"Invalid evidence #{q['id']}")
  assert(q['mapping'].map{|m|m['target']}.uniq.sort==ids.sort,"Mapping does not match ID list #{q['id']}")
  if q['score'].nil? || q['missing']
    assert(q['scoreAllocation'].empty?,"Unverified or omitted score assigned #{q['id']}")
  else
    assert(q['score']>0 && q['scoreEvidence'] && !q['scoreEvidence']['text'].empty?,"Score without evidence #{q['id']}")
    assert(q['scoreAllocation'].size==1 && q['scoreAllocation'][0]['target']==q['primaryId'] && ids.include?(q['primaryId']),"Invalid primary assignment #{q['id']}")
    assert(q['scoreAllocation'][0]['score']==q['score'],"Score split or loss #{q['id']}")
  end
end
items.each_value do |item|
  matched=valid.select{|q|(q['knowledgeIds']+q['topicIds']).include?(item['id'])}
  pids=matched.map{|q|q['paperId']}.uniq
  assert(item['questionIds'].sort==matched.map{|q|q['id']}.sort,"Wrong question IDs #{item['id']}")
  assert(item['questionCount']==matched.size && item['paperCount']==pids.size,"Bad deduplication #{item['id']}")
  assert(item['questionRate']==(matched.size*100.0/793).round(2),"Wrong question denominator #{item['id']}")
  assert(item['paperRate']==(pids.size*100.0/32).round(2),"Wrong paper denominator #{item['id']}")
  assert(item['related'].all?{|id|items.key?(id)},"Invalid topic navigation #{item['id']}")
  primary=valid.select{|q|q['primaryId']==item['id']}
  owned=primary.sum{|q|q['score']||0};linked=matched.sum{|q|q['score']||0}
  assert(item['primaryScore']==owned && item['linkedScore']==linked,"Score sum mismatch #{item['id']}")
  assert(item['scoreShare']==(owned*100/4080).round(4) && item['linkedScoreShare']==(linked*100/4080).round(4),"Weighted denominator mismatch #{item['id']}")
  assert(item['primaryUnknownCount']==primary.count{|q|q['score'].nil?} && item['scoreUnknownCount']==matched.count{|q|q['score'].nil?},"Unknown score count mismatch #{item['id']}")
end
summary=data['summary']
assert(papers.sum{|p|p['totalScore']}==4080 && summary['totalScore']==4080,'Wrong total paper score')
assert(questions.sum{|q|q['score']||0}==1981 && summary['knownScore']==1981,'Wrong known score')
assert(items.values.sum{|i|i['primaryScore']}==1979 && summary['assignedScore']==1979,'Primary allocations must conserve scores')
assert(summary['assignedScore']+summary['unallocatedScore']==4080 && summary['unresolvedScore']==2099 && summary['unallocatedScore']==2101,'Missing scores must remain in denominator')
assert(questions.count{|q|q['score'].nil?}==238 && summary['scoreUnknownQuestionCount']==238,'Unknown scores must remain null')
assert(summary['scoreCoverage']==(1979.0/4080*100).round(4),'Coverage denominator mismatch')
by_question=questions.map{|q|[q['id'],q]}.to_h
{'p03-q17'=>5,'p03-q20'=>6,'p08-q23'=>14,'p08-q1'=>4,'p09-q11'=>3,'p09-q15'=>4,'p17-q16'=>6,'p17-q11'=>4,'p31-q17'=>8,'p31-q18'=>8,'p31-q19'=>10,'p16-q12'=>2,'p16-q21'=>nil,'p04-q12'=>6,'p04-q13'=>6,'p04-q14'=>6}.each do |id,score|
  assert(by_question.fetch(id)['score']==score,"Explicit score rule regression #{id}")
end
assert(papers.find{|p|p['id']=='p06'}['totalScore']==150,'Chengdu A/B repeated headings must remain separate')
assert(questions.select{|q|q.dig('scoreEvidence','kind')=='external'}.sum{|q|q['score']}==18,'External supplementation mismatch')
atlas=JSON.parse(File.read(File.join(ROOT,'../data/knowledge.json')))
atlas['nodes'].each do |node|
  assert(node['exam']==items.fetch(node['id']).slice('questionCount','paperCount','primaryScore','scoreShare','linkedScore','linkedScoreShare','primaryUnknownCount','scoreUnknownCount'),"Atlas statistic mismatch #{node['id']}")
end
papers.each do |p|
  assert(p['questions'].map{|q|q['number']}==(1..p['questionCount']).to_a,"Question gap #{p['id']}")
  assert(Digest::SHA256.file(File.join(ROOT,p['sourceFile'])).hexdigest==p['sha256'],"Source document changed #{p['id']}")
  html=File.read(File.join(ROOT,p['id']+'.html'))
  assert(html.scan(/class="exam-question"/).size==p['questionCount'],"Missing rendered question #{p['id']}")
  assert(html.scan(/<details class="answer">/).size==p['questionCount'],"Answer not collapsed #{p['id']}")
  assert(!html.include?('katex-error'),"Failed formula #{p['id']}")
  assert(html.scan(/class="evidence score-evidence"/).size==p['questionCount'],"Missing score evidence in paper #{p['id']}")
  assert(p['scoreSections'].sum{|sec|sec['total']}==p['totalScore'],'Section total mismatch')
  p['scoreSections'].each do |sec|
    known=sec['questionIds'].sum{|id|by_question.fetch(id)['score']||0}
    assert(known==sec['knownQuestionPoints'] && known+sec['unresolvedPoints']==sec['total'],"Section conservation mismatch #{sec['id']}")
  end
end
# Inspect every relative asset, static cross-page anchor, and supported dynamic hash.
html_files=Dir.glob(File.join(ROOT,'*.html'))+[File.join(ROOT,'../index.html')]
cache=html_files.map{|path|[File.expand_path(path),File.read(path)]}.to_h
cache.each do |path,html|
  ids=html.scan(/\sid="([^"]+)"/).flatten
  assert(ids.uniq.size==ids.size,"Duplicate HTML IDs #{path}")
  html.scan(/\b(?:href|src)="([^"]+)"/).flatten.uniq.each do |raw|
    href=CGI.unescapeHTML(raw);next if href.match?(/\A[a-z]+:/i)
    file,hash=href.split('#',2);target=file.empty? ? path : File.expand_path(file,File.dirname(path))
    assert(File.file?(target),"Missing asset #{path}: #{href}")
    next if hash.nil? || hash.empty?
    if hash.start_with?('item=')
      id=CGI.unescape(hash.sub('item=',''))
      assert(items.key?(id)||chapter_ids.include?(id),"Invalid item hash #{hash}")
    elsif hash.start_with?('question=')
      assert(questions.any?{|q|q['id']==hash.sub('question=','')},"Invalid question hash #{hash}")
    elsif hash.start_with?('paper=')
      assert(papers.any?{|p|p['id']==hash.sub('paper=','')},"Invalid paper hash #{hash}")
    else
      target_html=cache[target] || File.read(target)
      assert(target_html.include?("id=\"#{hash}\""),"Missing static anchor #{path}: #{href}")
    end
  end
end
assert(papers.find{|p|p['id']=='p08'}['questions'][14]['type']=='解答题','Anhui unlabelled solution heading')
assert(papers.find{|p|p['id']=='p26'}['questions'][0]['type']=='选择题','Hubei fullwidth leading space')
assert(questions.find{|q|q['id']=='p17-q21'}['knowledgeIds'].include?('27.2.2'),'Source-tag correction missing')
# Per-paper and per-item displayed counts have been recalculated independently above.
rows=CSV.read(File.join(ROOT,'data/frequency.csv'),encoding:'bom|utf-8',headers:true)
assert(rows.size==items.size,'CSV coverage mismatch')
rows.each{|row|assert(row['主考点归属分值'].to_f==items.fetch(row['ID'])['primaryScore'] && row['总卷面分值'].to_f==4080,'CSV score mismatch')}
audit=CSV.read(File.join(ROOT,'data/score-audit.csv'),encoding:'bom|utf-8',headers:true)
assert(audit.size==795 && audit.count{|row|row['单题分值'].nil?}==238,'Audit export must preserve unknown scores')
audit.each{|row|assert(row['章节ID']==by_question.fetch(row['题号'])['chapterId'],'Audit chapter mismatch')}
chapter_csv=CSV.read(File.join(ROOT,'data/chapter-frequency.csv'),encoding:'bom|utf-8',headers:true)
assert(chapter_csv.size==35,'Chapter export must include 34 chapters and unclassified group')
chapter_csv.each{|row|c=chapters.find{|x|x['id']==row['章节ID']};assert(row['已核分值'].to_f==c['primaryScore'] && row['分数占比百分比'].to_f==c['scoreShare'],'Chapter CSV mismatch')}
index=File.read(File.join(ROOT,'index.html'))
assert(index.scan(/data-chapter-question="([^"]+)"/).flatten.sort==questions.map{|q|q['id']}.sort,'Grouped HTML must list every question exactly once')
assert(index.scan(/class="chapter-exams"/).size==35,'Chapter directory incomplete')
chapter_json=JSON.parse(File.read(File.join(ROOT,'data/chapter-frequency.json')))
assert(chapter_json['chapters']==chapters,'Chapter download differs from source data')
puts 'PASS: original 34 chapters, exclusive question classification, weighted chapter scores, 795 grouped links and chapter exports.'
puts 'PASS: score evidence, unequal per-question weights, primary score conservation 1979 + 2101 = 4080, 238 unknown scores, weighted rankings and atlas statistics.'
puts "PASS: 32 source hashes; 795 question IDs / 793 valid; #{items.size} deduplicated frequency rows; #{html_files.size} HTML pages and every local link/asset."
