# A separate aggregation layer: one question, one textbook chapter, one full score.
module ExamChapters
  def self.aggregate(result, knowledge_data)
    root=File.expand_path('..',__dir__)
    read_rows=->(file){File.readlines(File.join(root,'data',file)).reject{|s|s.start_with?('#')||s.strip.empty?}.map{|s|id,ch,basis=s.strip.split('|',3);[id,{chapter:Integer(ch),basis:basis}]}.to_h}
    rules=read_rows.call('chapter-rules.tsv');reviews=read_rows.call('chapter-reviewed.tsv')
    nodes=knowledge_data['nodes'].map{|n|[n['id'],n]}.to_h
    valid_chapters=knowledge_data['chapters'].map{|c|c['id']}
    (rules.values+reviews.values).each{|r|raise 'Invalid chapter rule' unless valid_chapters.include?(r[:chapter]) && !r[:basis].to_s.empty?}
    questions=result[:papers].flat_map{|p|p['questions']}
    raise 'Unknown reviewed question' unless (reviews.keys-questions.map{|q|q['id']}).empty?
    questions.each do |q|
      chapter=nil;basis='题干缺失，无法确定章节'
      unless q['missing']
        if (review=reviews[q['id']])
          chapter=review[:chapter];basis='逐题复核：'+review[:basis]
        elsif (rule=rules[q['primaryId']])
          chapter=rule[:chapter];basis='章节对应规则：'+rule[:basis]
        elsif (node=nodes[q['primaryId']]) && valid_chapters.include?(node['chapter'])
          chapter=node['chapter'];basis="沿用主考点「#{node['title']}」的原书第#{chapter}章归属"
        else
          basis='主考点跨章或内容不足，待复核章节；不按关联点数量投票或均分'
        end
      end
      q['chapterId']=chapter ? "c:#{chapter}" : 'c:unclassified'
      q['chapterBasis']=basis
    end
    total=result[:summary][:totalScore]
    groups=knowledge_data['chapters'].map do |c|
      {id:"c:#{c['id']}",chapter:c['id'],title:"第 #{c['id']} 章 · #{c['title']}",scope:'chapter',order:c['id'],domain:knowledge_data['nodes'].find{|n|n['chapter']==c['id']}['grade'],related:[]}
    end
    groups<<{id:'c:unclassified',chapter:nil,title:'章节待归属 / 题干缺失',scope:'chapter',order:999,domain:'不计入34章合计，已知分值仍包含于总分',related:[]}
    groups.each do |c|
      qs=questions.select{|q|q['chapterId']==c[:id]};score=qs.sum{|q|q['score']||0};pending=qs.count{|q|q['score'].nil?}
      c.merge!({primaryScore:score,scoreShare:(score*100.0/total).round(4),primaryUnknownCount:pending,linkedScore:score,linkedScoreShare:(score*100.0/total).round(4),scoreUnknownCount:pending,questionCount:qs.size,paperCount:qs.map{|q|q['paperId']}.uniq.size,questionIds:qs.map{|q|q['id']},primaryQuestionIds:qs.map{|q|q['id']}})
    end
    assigned=groups.select{|c|c[:chapter]}.sum{|c|c[:primaryScore]}
    result[:chapters]=groups
    result[:summary].merge!({chapterAssignedScore:assigned,chapterUnassignedKnownScore:groups.last[:primaryScore],chapterUnclassifiedQuestionCount:groups.last[:questionCount],chapterScoreCoverage:(assigned*100.0/total).round(4)})
    result[:methodology][:chapter]='按原目录34章，主考点直接归章；综合专题采用明确章节对应规则与逐题复核。每题归一个主章节，整题分值只计一次。章节未知与单题分值未知分别保留，分母仍为全部卷面总分。'
    File.write(File.join(root,'data/chapter-frequency.json'),JSON.pretty_generate({summary:result[:summary],methodology:result[:methodology][:chapter],chapters:groups})+"\n")
  end
end
