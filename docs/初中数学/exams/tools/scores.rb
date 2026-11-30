# Read only explicit scoring rules. Never divide a section total among its questions.
module ExamScores
  OVERRIDES_PATH = File.expand_path('../data/score-overrides.tsv',__dir__)
  def self.extract(papers)
    overrides = File.readlines(OVERRIDES_PATH).reject{|line|line.start_with?('#')||line.strip.empty?}.map do |line|
      id,score,url,evidence,probe=line.strip.split('|',5)
      [id,{score:Float(score),url:url,evidence:evidence,probe:probe}]
    end.to_h
    papers.each do |paper|
      segments=[]
      paper['questions'].each do |q|
        if segments.empty? || segments.last[:heading]!=q['section']
          segments << {heading:q['section'],questions:[]}
        end
        segments.last[:questions]<<q
      end
      sections=segments.map.with_index do |seg,index|
        heading=seg[:heading];qs=seg[:questions]
        assignments={}
        # Individual ranges (Beijing, Dongying, Nantong).
        heading.scan(/(?:第)?(\d+)\s*[-~～—至]\s*(\d+)\s*题(?:每小题|每题|各)?\s*(\d+(?:\.\d+)?)分/) do |a,b,score|
          (a.to_i..b.to_i).each{|n|assignments[n]=[score.to_f,'原卷题号范围分值']}
        end
        # Explicit single item, including "第16题6分".
        heading.scan(/第(\d+)题(?:每小题|每题|各|为|计)?\s*(\d+(?:\.\d+)?)分/){|n,s|assignments[n.to_i]=[s.to_f,'原卷单题分值']}
        # Enumeration, e.g. "第17题、第18题各8分".
        heading.scan(/((?:第\d+题[、，,]?)+)各(\d+(?:\.\d+)?)分/) do |numbers,score|
          numbers.scan(/第(\d+)题/).flatten.each{|n|assignments[n.to_i]=[score.to_f,'原卷列举题号分值']}
        end
        remainder=heading.match(/其余每(?:小)?题(\d+(?:\.\d+)?)分/)
        if remainder
          qs.each{|q|assignments[q['number']]||=[remainder[1].to_f,'原卷其余题分值']}
        elsif assignments.empty? && (uniform=heading.match(/每(?:小)?题\s*(\d+(?:\.\d+)?)分/))
          qs.each{|q|assignments[q['number']]=[uniform[1].to_f,'原卷明确每题分值']}
        end
        total=heading[/(?:共|满分|计)\s*(\d+(?:\.\d+)?)分/,1]&.to_f
        if qs.size==1 && total
          assignments[qs.first['number']]||=[total,'原卷单题大题总分']
        end
        qs.each do |q|
          score,method=assignments[q['number']]
          q['score']=score
          q['scoreEvidence']=score ? {kind:'local',source:paper['sourceFile'],text:heading,method:method} : nil
          q['scoreStatus']=score ? '分值已核实' : '原卷未列单题分值'
          q['scoreSectionId']="#{paper['id']}-section#{index+1}"
          if (override=overrides[q['id']])
            raise "External source does not match local question #{q['id']}" unless q['stemText'].include?(override[:probe])
            raise "Conflicting score #{q['id']}" if score && score!=override[:score]
            q['score']=override[:score]
            q['scoreStatus']='分值已核实'
            q['scoreEvidence']={kind:'external',source:override[:url],text:override[:evidence],method:'同题扫描卷核对',matchedText:override[:probe]}
          end
        end
        known=qs.sum{|q|q['score']||0}
        raise "Section score exceeds total #{paper['id']}: #{heading}" if total && known>total
        if qs.all?{|q|q['score']}
          raise "Section score mismatch #{paper['id']}: #{known} != #{total}" if total && known!=total
          total||=known
        end
        raise "No section total #{paper['id']}: #{heading}" unless total
        declared=heading[/共(?:有)?\s*(\d+)\s*(?:个)?小?题/,1]&.to_i
        {id:"#{paper['id']}-section#{index+1}",heading:heading,questionIds:qs.map{|q|q['id']},declaredQuestionCount:declared,total:total,knownQuestionPoints:known,unresolvedPoints:total-known,countMismatch:declared && declared!=qs.size}
      end
      paper['scoreSections']=sections
      paper['totalScore']=sections.sum{|s|s[:total]}
      paper['knownQuestionScore']=paper['questions'].sum{|q|q['score']||0}
    end
    papers
  end
end
if $PROGRAM_NAME==__FILE__
  require 'json'
  path=File.expand_path('../data/extracted.json',__dir__)
  d=JSON.parse(File.read(path));ExamScores.extract(d['papers'])
  d['papers'].each{|p|puts "#{p['id']} #{p['name']}: #{p['knownQuestionScore']}/#{p['totalScore']}分已定题号, #{p['questions'].count{|q|q['score'].nil?}}题待核实"}
  puts "TOTAL #{d['papers'].sum{|p|p['knownQuestionScore']}} / #{d['papers'].sum{|p|p['totalScore']}}"
  File.write('/private/tmp/exam-scoring-audit.json',JSON.pretty_generate(d['papers'].map{|p|p.reject{|k,v|k=='questions'}}))
end
