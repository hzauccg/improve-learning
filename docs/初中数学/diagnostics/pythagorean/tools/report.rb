# Render evidence-based human/assistant review; never infer a diagnosis from a final answer alone.
require 'json';require 'cgi';require 'time'
ROOT=File.expand_path('..',__dir__)
def h(value);CGI.escapeHTML(value.to_s);end
def text_block(value);h(value).gsub("\n",'<br>');end
def require_ok(ok,message);raise ArgumentError,message unless ok;end
exam=JSON.parse(File.read(File.join(ROOT,'data/exam.json')))
manifest=JSON.parse(File.read(File.join(ROOT,'data/manifest.json')))
rubric=JSON.parse(File.read(File.join(ROOT,'data/rubric.json')))['questions'].map{|r|[r['id'],r]}.to_h
mode=ARGV.first=='--template'
args=mode ? ARGV.drop(1) : ARGV
abort 'Usage: ruby tools/report.rb --template attempt.json review.json OR ruby tools/report.rb attempt.json review.json report.html' unless args.size==(mode ? 2 : 3)
attempt=JSON.parse(File.read(args[0]))
require_ok(attempt['kind']=='student-attempt' && attempt['status']=='submitted','请使用已提交的作答文件；草稿不作为正式报告来源。')
require_ok(attempt['examId']==exam['examId'] && attempt['examFingerprint']==manifest['fingerprint'],'试卷版本不匹配。请使用对应版本的题目与评分说明。')
require_ok(attempt['submissionId'].is_a?(String) && !attempt['submissionId'].empty?,'提交记录缺少 submissionId。')
exam['questions'].each do |q|
  r=attempt.fetch('responses').fetch(q['id']);require_ok(r['fields'].is_a?(Hash) && q['fields'].all?{|f|r['fields'][f['id']].is_a?(String)} && r['reasoning'].is_a?(String),'作答字段不完整。')
end
if mode
  template={examId:exam['examId'],examFingerprint:manifest['fingerprint'],attemptId:attempt['attemptId'],submissionId:attempt['submissionId'],reviewedAt:nil,reviewer:'',summary:'',questionReviews:exam['questions'].map{|q|{id:q['id'],score:nil,judgment:'待分析',evidence:[],firstDeviation:'',feedback:'',nextCheck:''}},dimensionReviews:exam['skills'].map{|id,title|{id:id,judgment:'待分析',questionIds:[],finding:'',uncertainty:''}},priorities:[],notes:'填写实际证据后才可生成报告。judgment 可用：本次能独立完成 / 在帮助下完成 / 部分理解 / 需要修正 / 证据不足。evidence 必须为该题实际作答中的原文片段。priorities 为1–3项，每项包含 title、evidenceQuestionIds、action、verification、schedule。'}
  File.write(args[1],JSON.pretty_generate(template)+"\n");puts "Created review scaffold: #{args[1]} (not a student diagnosis)";exit
end
review=JSON.parse(File.read(args[1]))
%w[examId examFingerprint attemptId submissionId].each{|k|require_ok(review[k]==attempt[k],"报告与作答的 #{k} 不匹配。")}
require_ok(review['summary'].is_a?(String) && !review['summary'].strip.empty?,'必须先分析实际作答并填写总结。')
require_ok(review['reviewedAt'].is_a?(String) && !review['reviewer'].to_s.empty?,'填写评阅时间与评阅者。');Time.iso8601(review['reviewedAt'])
judgments=['本次能独立完成','在帮助下完成','部分理解','需要修正','证据不足']
reviews=review.fetch('questionReviews');require_ok(reviews.map{|r|r['id']}.sort==exam['questions'].map{|q|q['id']}.sort,'须覆盖每题且不能重复。')
reviews.each do |r|
  q=exam['questions'].find{|q|q['id']==r['id']};a=attempt['responses'][r['id']]
  require_ok(judgments.include?(r['judgment']),"#{r['id']} 尚未完成分析。")
  score=r['score'];require_ok(score.nil? || (score.is_a?(Numeric) && score>=0 && score<=q['points']),"#{r['id']} 分数超出量规。")
  require_ok(r['evidence'].is_a?(Array),"#{r['id']} 缺少证据数组。")
  actual=(a['fields'].values+[a['reasoning'],a['assistanceDetail']]).join("\n")
  r['evidence'].each{|e|require_ok(e.is_a?(String) && !e.empty? && actual.include?(e),"#{r['id']} 引用的证据不在实际作答中。")}
  require_ok(r['judgment']=='证据不足' || !r['evidence'].empty?,"#{r['id']} 诊断需引用实际作答证据。")
  require_ok(r['judgment']!='本次能独立完成' || a['assistance']=='independent',"#{r['id']} 未记录独立完成，不可作独立掌握判断。")
  require_ok(!r['feedback'].to_s.empty? && !r['nextCheck'].to_s.empty?,"#{r['id']} 需给出反馈与可检验的下一步。")
end
dimensions=review.fetch('dimensionReviews');require_ok(dimensions.map{|d|d['id']}.sort==exam['skills'].keys.sort,'能力维度需逐一说明证据或不足。')
dimensions.each do |d|
  relevant=exam['questions'].select{|q|q['skills'].include?(d['id'])}.map{|q|q['id']}
  require_ok(judgments.include?(d['judgment']) && d['questionIds'].is_a?(Array) && (d['questionIds']-relevant).empty?,"维度 #{d['id']} 判断或证据题号无效。")
  require_ok(d['judgment']=='证据不足' || !d['questionIds'].empty?,"维度 #{d['id']} 缺少证据题号。")
  require_ok(!d['finding'].to_s.empty? && !d['uncertainty'].to_s.empty?,"维度 #{d['id']} 需说明发现及证据限制。")
end
priorities=review.fetch('priorities');require_ok(priorities.size.between?(1,3),'优先改进项应为1至3项。')
priorities.each do |p|
  require_ok(%w[title action verification schedule].all?{|k|!p[k].to_s.empty?},'每项计划须含动作、验证方法和安排。')
  require_ok(p['evidenceQuestionIds'].is_a?(Array) && !p['evidenceQuestionIds'].empty? && (p['evidenceQuestionIds']-exam['questions'].map{|q|q['id']}).empty?,'改进计划须关联实际题目。')
end
labels={''=>'未记录','independent'=>'独立完成（学生自报）','hint'=>'获得提示','reference'=>'查阅资料','answer'=>'看过答案或解法','sure'=>'有把握','unsure'=>'不确定','guess'=>'主要靠猜','attempted'=>'已尝试','stuck'=>'卡住','not-learned'=>'未学过'}
scored=reviews.reject{|r|r['score'].nil?};score=scored.sum{|r|r['score']};possible=scored.sum{|r|exam['questions'].find{|q|q['id']==r['id']}['points']}
rows=dimensions.map{|d|"<tr><th>#{h(exam['skills'][d['id']])}</th><td>#{h(d['judgment'])}<small>#{d['questionIds'].map{|id|"<a href=\"##{id}\">#{id}</a>"}.join(' / ')}</small></td><td>#{text_block(d['finding'])}<small>证据限制：#{text_block(d['uncertainty'])}</small></td></tr>"}.join
plan=priorities.map.with_index{|p,i|"<article class=\"question\"><h3>#{i+1}. #{h(p['title'])}</h3><p>依据：#{h(p['evidenceQuestionIds'].join('、'))}</p><p><b>怎么练：</b>#{text_block(p['action'])}</p><p><b>怎么验证：</b>#{text_block(p['verification'])}</p><p><b>安排：</b>#{text_block(p['schedule'])}</p></article>"}.join
student_html=File.read(File.join(ROOT,'index.html'))
question_html=exam['questions'].map do |q|
  statement=student_html[/<article class="question" id="#{q['id']}".*?<div class="prompt">(.*?)<\/div>/m,1]
  r=reviews.find{|r|r['id']==q['id']};a=attempt['responses'][q['id']]
  answer=q['fields'].map{|f|"<dt>#{h(f['label'])}</dt><dd>#{a['fields'][f['id']].strip.empty? ? '（未填写）' : text_block(a['fields'][f['id']])}</dd>"}.join
  evidence=r['evidence'].map{|e|"<blockquote>#{text_block(e)}</blockquote>"}.join
  "<article class=\"question\" id=\"#{q['id']}\"><header class=\"q-heading\"><h3>#{q['id']} · #{h(q['title'])}</h3><span class=\"points\">#{r['score'].nil? ? '待评' : r['score']} / #{q['points']} 分</span></header><details><summary>查看题目</summary><div class=\"prompt\">#{statement}</div>#{q['diagram'] ? "<figure class=\"diagram\">#{q['diagram']}</figure>" : ''}</details><p><b>#{h(r['judgment'])}</b> · 信心：#{h(labels[a['confidence']]||'未记录')} · 帮助：#{h(labels[a['assistance']]||'未记录')}</p><details><summary>查看原始作答</summary><dl>#{answer}<dt>过程与卡点</dt><dd>#{text_block(a['reasoning'])}</dd><dt>帮助内容</dt><dd>#{text_block(a['assistanceDetail'])}</dd></dl></details><h4>可见证据</h4>#{evidence.empty? ? '<p>当前作答证据不足，不能确定错误原因。</p>' : evidence}<p><b>首个偏差 / 待确认处：</b>#{text_block(r['firstDeviation'].to_s.empty? ? '未据现有证据确认偏差。' : r['firstDeviation'])}</p><p><b>反馈：</b>#{text_block(r['feedback'])}</p><p><b>下一步验证：</b>#{text_block(r['nextCheck'])}</p><details><summary>参考解法与评分依据</summary><p>#{text_block(rubric[q['id']]['answer'])}</p><ul>#{rubric[q['id']]['criteria'].map{|p,t|"<li>#{p} 分：#{h(t)}</li>"}.join}</ul></details></article>"
end.join
style=student_html[/<style>(.*?)<\/style>/m,1]+"table{border-collapse:collapse;width:100%;background:white}th,td{border:1px solid #dce5eb;padding:14px;text-align:left;vertical-align:top;font-size:13px}small{display:block;color:#586a77;margin-top:8px}blockquote{border-left:3px solid #528baa;padding:10px 18px;background:#edf5fb;margin:12px 0;overflow-wrap:anywhere}dd{white-space:normal;overflow-wrap:anywhere;margin-bottom:12px}.table-wrap{overflow-x:auto}h4{margin-bottom:6px}.question p{overflow-wrap:anywhere}"
html="<!doctype html><html lang=\"zh-CN\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>#{h(attempt['student']['alias'])} · 勾股定理诊断报告</title><style>#{style}</style><body><main class=\"wrap\"><section class=\"hero\"><div class=\"eyebrow\">EVIDENCE-BASED LEARNING REVIEW</div><h1>勾股定理 · 学习诊断报告</h1><p>学生代号：#{h(attempt['student']['alias'])} · 评阅：#{h(review['reviewer'])} · #{h(review['reviewedAt'])}</p><p>提交编号：#{h(attempt['submissionId'])}；第 #{attempt['revision']} 次提交。</p><div class=\"specs\"><span>本次已评得分 #{score} / #{possible}</span><span>已评 #{scored.size} / 14 题</span><span>本卷总分100</span></div><p class=\"notice\">这是本次任务的表现，不是稳定掌握概率或年级排名。帮助情况为学生自报；只有最终答案时，不能据此断定错误原因。未作答不直接等同于不会，后续改进须用新的独立作答验证。</p><h2>当前表现与证据边界</h2><p>#{text_block(review['summary'])}</p></section><section><h2>能力维度与知识盲点</h2><div class=\"table-wrap\"><table><thead><tr><th>检查目标</th><th>当前判断 / 证据题</th><th>发现与限制</th></tr></thead><tbody>#{rows}</tbody></table></div></section><section class=\"stage\"><h2>优先改进计划</h2>#{plan}</section><section class=\"stage\"><h2>逐题分析</h2>#{question_html}</section><footer>依据版本 #{h(exam['version'])} 试卷与实际提交文件生成。试卷指纹 #{h(manifest['fingerprint'])}。保留原始作答文件与评阅JSON，方便追溯。未建立跨会话学生档案。</footer></main></body></html>"
license=student_html[/<!-- KaTeX license.*?-->/m]
html.sub!('<html',"#{license}\n<html") if license
File.write(args[2],html);puts "Rendered #{args[2]} from verified attempt/review pair."
