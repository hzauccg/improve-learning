require 'json';require 'set'
require_relative 'scores'
require_relative 'chapters'
ROOT=File.expand_path('..',__dir__)
knowledge=JSON.parse(File.read(File.join(ROOT,'../data/knowledge.json')))['nodes']
by_id=knowledge.map{|n|[n['id'],n]}.to_h
rules=File.readlines(File.join(ROOT,'data/mapping-rules.tsv')).reject{|s|s.start_with?('#')||s.strip.empty?}.map.with_index do |line,i|
  left,_,note=line.strip.rpartition('|');pattern,_,ids=left.rpartition('|')
  {id:i+1,pattern:Regexp.new(pattern),targets:ids.split(','),note:note}
end
GROUPS={
'real-comparison'=>['实数大小比较与估值',['8.3.3','8.3.4']],
'polynomial'=>['整式综合运算',['4.2.4','16.2.3']],
'powers'=>['幂运算综合',['16.1.1','16.1.2','16.1.3','16.2.4']],
'products'=>['乘法公式综合',['16.3.1','16.3.2']],
'factor'=>['因式分解综合',['17.1.3','17.2.1']],
'linear-system'=>['二元一次方程组综合',['10.1.1','10.2.4','10.3.1']],
'linear-model'=>['一次方程与方程组建模',['5.3.1','10.3.1']],
'rational-equation'=>['分式方程综合',['18.5.1','18.5.2','18.5.3']],
'quadratic-equation'=>['一元二次方程解法综合',['25.2.1','25.2.2','25.2.4','25.2.5']],
'statistics'=>['统计与数据分析综合',['12.2.1','24.1.1','24.1.3','24.2.2']],
'range'=>['极差（考试补充）',[]],
'without-replacement'=>['不放回抽取的概率',['34.2.2','34.2.3']],
'coordinate-transform'=>['坐标变换综合',['9.2.3','15.2.2','28.2.5']],
'linear-function'=>['一次函数综合',['23.2.2','23.2.3','23.4.1']],
'inverse-function'=>['反比例函数综合',['27.1.2','27.2.2','27.3.2']],
'quadratic-function'=>['二次函数综合',['26.2.4','26.3.1','26.4.1']],
'quadratic-fit'=>['确定二次函数解析式',['26.1.1','26.2.3','26.2.4']],
'congruence'=>['全等三角形综合与判定',['14.1.3','14.2.1','14.2.2','14.2.3','14.2.4','14.2.6']],
'construction'=>['尺规作图综合',['14.2.5','14.3.1','15.1.5']],
'grid-drawing'=>['网格作图综合',['7.4.3','15.2.1','28.1.3']],
'circle'=>['圆的综合问题',['29.2.2','29.2.4','30.1.2']],
'auxiliary-circle'=>['辅助圆与隐圆',['29.1.1','29.2.4']],
'two-circles'=>['圆与圆的位置关系（考试补充）',[]],
'similarity'=>['相似三角形综合',['31.2.3','31.2.4']],
'patterns'=>['规律探索',['3.1.3']],
'new-definition'=>['新定义与阅读理解',[]],
'shortest-path'=>['最短路径与几何最值',['15.4.1','15.4.2']],
'geometry'=>['几何综合探究',[]],
'triangle-lines'=>['三角形重要线段综合',['13.2.3','13.2.4','13.2.5']]
}
groups=GROUPS.map{|key,(title,related)|["g:#{key}",{id:"g:#{key}",title:title,related:related,domain:'综合专题',scope:'topic'}]}.to_h
reviewed = File.readlines(File.join(ROOT,'data/reviewed-links.tsv')).reject { |line| line.start_with?('#') || line.strip.empty? }.map do |line|
  id, targets, note = line.strip.split('|',3)
  [id, {targets: targets.split(','), note: note}]
end.to_h
rules.each{|r|r[:targets].each{|id|raise "Unknown target #{id}" unless by_id[id]||groups[id]}}
raw=JSON.parse(File.read(File.join(ROOT,'data/extracted.json')))
ExamScores.extract(raw['papers'])
questions=raw['papers'].flat_map{|p|p['questions']}
questions.each do |q|
  matches=[]
  unless q['missing']
    rules.each do |rule|
      match=q['sourceTags'].match(rule[:pattern]);next unless match
      rule[:targets].each{|id|matches<<{target:id,evidence:match[0],basis:'原卷考点',note:rule[:note],rule:rule[:id]}}
    end
    # A specific congruence criterion is only counted if it actually occurs in the supplied solution.
    if matches.any?{|m|m[:target]=='g:congruence'}
      {'SAS'=>'14.2.1','ASA'=>'14.2.2','AAS'=>'14.2.3','SSS'=>'14.2.4','HL'=>'14.2.6'}.each do |method,id|
        if q['answerText'].match?(/\b#{method}\b/)
          matches<<{target:id,evidence:method,basis:'原卷解析',note:'解析明确使用的全等判定法'}
        end
      end
    end
    if reviewed[q['id']]
      review = reviewed[q['id']]
      review[:targets].each do |id|
        raise "Unknown reviewed target #{id}" unless by_id[id] || groups[id]
        matches << {target: id, evidence: review[:note], basis: '题干与解析复核', note: '对宽泛标签逐题阅读后的补充对应'}
      end
    end
  end
  q['mapping']=matches.uniq{|m|[m[:target],m[:evidence],m[:basis]]}
  q['knowledgeIds']=matches.map{|m|m[:target]}.reject{|id|id.start_with?('g:')}.uniq
  q['topicIds']=matches.map{|m|m[:target]}.select{|id|id.start_with?('g:')}.uniq
  q['mappingStatus']=q['missing'] ? '题干缺失' : (matches.empty? ? '待核对' : '已关联')
  q['primaryId']=nil
  q['scoreAllocation']=[]
  unless q['missing'] || matches.empty?
    labeled=matches.select{|m|m[:basis]=='原卷考点' && q['sourceTags'].include?(m[:evidence])}
    if labeled.any?
      earliest=labeled.map{|m|q['sourceTags'].index(m[:evidence])}.min
      candidates=labeled.select{|m|q['sourceTags'].index(m[:evidence])==earliest}
      candidates.sort_by!{|m|[-m[:evidence].length,m[:target].start_with?('g:') ? 1 : 0,m[:target]]}
      primary=candidates.first[:target]
      # A compound congruence label is not all allocated to the properties half.
      if primary=='14.1.3' && q['sourceTags'].match?(/\A全等三角形的(?:性质与判定|判定与性质)/)
        primary='g:congruence'
      end
      # Narrow a broad topic only when a manual review names exactly one concrete item.
      concrete_review=(reviewed[q['id']]||{})[:targets].to_a.reject{|id|id.start_with?('g:')}
      if primary.start_with?('g:') && concrete_review.size==1
        primary=concrete_review.first
      elsif primary=='g:congruence'
        methods=matches.select{|m|m[:basis]=='原卷解析'}.map{|m|m[:target]}.uniq
        primary=methods.first if methods.size==1
      end
      q['primaryId']=primary
      q['allocationBasis']='无分步评分：按原卷首列考点整题归属；同起点取更具体标签，宽泛标签保留专题；单一人工细化或唯一明确全等判定可替代宽泛标签。此为编辑统计规则，不是官方评分细则。'
      q['scoreAllocation']=[{target:primary,score:q['score'],basis:q['allocationBasis']}] if q['score']
    end
  end
end
unmatched=questions.select{|q|q['mappingStatus']=='待核对'}
File.write('/private/tmp/exam-unmatched.json',JSON.pretty_generate(unmatched))
items=knowledge.map{|n|{id:n['id'],title:n['title'],domain:n['domain'],order:n['order'],scope:'knowledge',related:[],chapter:n['chapter']}}+groups.values
valid=questions.reject{|q|q['missing']}
total_score=raw['papers'].sum{|p|p['totalScore']}
known_score=questions.sum{|q|q['score']||0}
assigned_score=questions.sum{|q|q['scoreAllocation'].sum{|a|a[:score]}}
items.each do |item|
  qs=valid.select{|q|(q['knowledgeIds']+q['topicIds']).include?(item[:id])}
  papers=qs.map{|q|q['paperId']}.uniq
  item.merge!({questionCount:qs.size,paperCount:papers.size,questionRate:(qs.size*100.0/valid.size).round(2),paperRate:(papers.size*100.0/raw['papers'].size).round(2),questionIds:qs.map{|q|q['id']},paperIds:papers})
  primary=valid.select{|q|q['primaryId']==item[:id]}
  owned=primary.sum{|q|q['score']||0}
  linked=qs.sum{|q|q['score']||0}
  item.merge!({primaryScore:owned,scoreShare:(owned*100.0/total_score).round(4),linkedScore:linked,linkedScoreShare:(linked*100.0/total_score).round(4),scoreKnownCount:qs.count{|q|q['score']},scoreUnknownCount:qs.count{|q|q['score'].nil?},primaryQuestionIds:primary.map{|q|q['id']},primaryUnknownCount:primary.count{|q|q['score'].nil?}})
end
result={version:1,papers:raw['papers'],items:items,summary:{paperCount:raw['papers'].size,recordCount:questions.size,validCount:valid.size,missingCount:questions.size-valid.size,unmappedCount:unmatched.size,reviewedCount:reviewed.size,linkedKnowledgeCount:items.count{|i|i[:scope]=='knowledge'&&i[:questionCount]>0}},methodology:{unit:'原卷独立题号；含多个小问仍计1题',basis:'优先按原卷考点对应；对宽泛标签逐题复核并记录依据。全等判定细分参考解析明确使用的方法。知识点与综合专题分开统计。',questionRate:'关联有效题数 / 793；同题同知识点去重。',paperRate:'含该知识点的试卷数 / 32；同卷同知识点去重。',scope:'仅代表所提供的32份精选试卷资料；文件年份按来源标注，不推断全国总体考频。',missing:'南京卷第12、21题的原文题干为“略”，保留题号，不计入有效题分母。',zero:'0表示在当前关联口径下未检出，不代表该知识点绝不考查。',groups:'专题的related仅用于跳转学习；专题题数不传播到相关子知识点，也不传播到先修知识点。'}}
result[:version]=2
result[:summary].merge!({totalScore:total_score,knownScore:known_score,assignedScore:assigned_score,unresolvedScore:total_score-known_score,excludedKnownScore:questions.select{|q|q['missing']}.sum{|q|q['score']||0},unallocatedScore:total_score-assigned_score,scoreCoverage:(assigned_score*100.0/total_score).round(4),scoreKnownQuestionCount:questions.count{|q|q['score']},scoreUnknownQuestionCount:questions.count{|q|q['score'].nil?},fullyScoredPaperCount:raw['papers'].count{|p|p['questions'].all?{|q|q['score']}}})
result[:methodology].merge!({defaultMetric:'分值占比（首列考点整题归属）',scoreShare:'归属于该知识点的已核分值之和 / 32份卷面总分4080；不按题数等权，不对各卷再次等权。未核分值保留在总分分母并显示为待归属。',linkedScoreShare:'涉及该知识点的题目已核满分之和 / 4080；每个知识点内按题号去重，知识点之间允许重叠，不能求和为100%。',allocation:'没有小问评分细则时，按原卷首列考点整题归属，依据在每题展示。只知道大题合计的题保持分值空缺，绝不平均分配。',missing:'南京第12题2分但无题干，不归属知识点；第21题无题干且单题分值未知。它们仍包含在卷面4080分中。',zero:'0分表示已核并按当前规则归属的分值为0，不代表该知识点不考。题数和卷数仅作为辅助信息。'})
ExamChapters.aggregate(result,JSON.parse(File.read(File.join(ROOT,'../data/knowledge.json'))))
File.write(File.join(ROOT,'data/score-audit.json'),JSON.pretty_generate({summary:result[:summary],papers:raw['papers'].map{|p|p.slice('id','name','totalScore','knownQuestionScore','scoreSections')},questions:questions.map{|q|q.slice('id','paperId','number','type','score','scoreStatus','scoreEvidence','scoreSectionId','primaryId','allocationBasis','scoreAllocation','chapterId','chapterBasis','missing')}})+"\n")
File.write(File.join(ROOT,'data/exams.json'),JSON.generate(result)+"\n")
File.write(File.join(ROOT,'data/frequency.json'),JSON.pretty_generate({summary:result[:summary],methodology:result[:methodology],items:items,chapters:result[:chapters]})+"\n")
puts JSON.pretty_generate(result[:summary])
unmatched.each{|q|puts "UNMAPPED #{q['id']}: #{q['sourceTags']} | #{q['stemText'][0,180]}"}
