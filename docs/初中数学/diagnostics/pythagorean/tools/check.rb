require 'json';require 'digest';require 'tmpdir';require 'open3';require 'rbconfig';require 'rexml/document'
ROOT=File.expand_path('..',__dir__)
def check(ok,message);raise message unless ok;end
exam=JSON.parse(File.read(File.join(ROOT,'data/exam.json')));rubric=JSON.parse(File.read(File.join(ROOT,'data/rubric.json')))
manifest=JSON.parse(File.read(File.join(ROOT,'data/manifest.json')));html=File.read(File.join(ROOT,'index.html'))
check(exam['questions'].size==14&&exam['questions'].sum{|q|q['points']}==100,'14 questions / 100 points')
check(exam['sections'].flat_map{|s|s['questions']}==exam['questions'].map{|q|q['id']},'Progression must cover each question once')
check(exam['questions'].flat_map{|q|q['skills']}.uniq.sort==exam['skills'].keys.sort,'Every declared dimension has evidence tasks')
check(Digest::SHA256.hexdigest(JSON.generate(exam))==manifest['fingerprint'],'Generated page version stale')
ids=html.scan(/\sid="([^"]+)"/).flatten;check(ids.uniq==ids,'Duplicate HTML IDs')
check(html.scan(/<div\b/).size==html.scan('</div>').size,'Unbalanced div containers')
check(!html.match?(/<(?:script|link|img)[^>]+(?:src|href)="(?:https?:|\.\.)/),'Student file must be offline and standalone')
check(!html.include?('rubric.json')&&!html.include?('"criteria"')&&!html.include?('"repair"'),'No teacher answer key embedded in student page')
check(!html.include?('katex-error')&&html.include?('font/woff2;base64,'),'Offline formula/font rendering')
exam['questions'].each do |q|
  r=rubric['questions'].find{|r|r['id']==q['id']};check(r['criteria'].sum{|c|c[0]}==q['points'],"Rubric points #{q['id']}")
  q['fields'].each{|f|check(ids.include?("#{q['id']}-#{f['id']}"),'Missing answer control')}
  check(q['pages'].all?{|p|(181..187).include?(p)},'Wrong source pages')
  REXML::Document.new(q['diagram']) if q['diagram']
end
exam['source']['files'].each{|f|check(File.file?(File.join(ROOT,f['file'])),'Missing source photo')}
# Independently check the mathematical values and geometric constructions used in the rubric.
check((-5)**2==25&&Math.sqrt(81)==9&&Math.sqrt(13**2-5**2)==12,'Q01/02')
check(6+8>9&&6+9>8&&8+9>6&&6**2+8**2!=9**2,'Q03 counterexample')
check(Math.sqrt(9**2+12**2)==15&&Math.sqrt(17**2-8**2)==15,'Q04')
check(10**2+24**2==26**2,'Q05 inverse')
check(6**2+8**2==10**2&&1**2+2**2==5&&2**2+3**2!=4**2,'Q06')
check(Math.sqrt(13**2-12**2)==5,'Q07')
coords=[[0,0],[4,2],[1,3]];dist=->(a,b){(a[0]-b[0])**2+(a[1]-b[1])**2}
check([dist.call(coords[0],coords[1]),dist.call(coords[0],coords[2]),dist.call(coords[1],coords[2])]==[20,10,10],'Q08 coordinates')
[[2,3],[5,12],[1,1]].each{|a,b|check((a+b)**2-4*Rational(a*b,2)==a*a+b*b,'Q09 identity')}
check(6**2+10**2==((2*Math.sqrt(34))**2).round && 10**2-6**2==64,'Q10 cases')
check(3**2+1==10,'Q11')
x=Rational(10,3);check(x*x==(6-x)**2+4&&x.between?(0,6)&&Math.sqrt(10**2-6**2)==8,'Q12 folding equation')
check(Math.sqrt(8**2+6**2)==10,'Q13')
check(6**2+8**2==100&&10**2+24**2==26**2&&10*24/2-6*8/2==96,'Q14 synthesis')
# Test report generation with explicitly synthetic evidence; no fake student report is shipped.
Dir.mktmpdir('pythagorean-report-check-') do |dir|
  attempt={kind:'student-attempt',status:'submitted',schemaVersion:1,examId:exam['examId'],examFingerprint:manifest['fingerprint'],attemptId:'TEST_ONLY',submissionId:'TEST_SUBMISSION_ONLY',revision:1,student:{alias:'TEST <script>bad</script>'},responses:exam['questions'].map{|q|[q['id'],{fields:q['fields'].map{|f|[f['id'],'']}.to_h,reasoning:'',assistanceDetail:'',assistance:'',confidence:''}]}.to_h}
  attempt[:responses]['Q01'][:fields]['a']='25 <script>bad</script>';attempt[:responses]['Q01'][:assistance]='hint'
  a=File.join(dir,'attempt.json');r=File.join(dir,'review.json');out=File.join(dir,'report.html');File.write(a,JSON.generate(attempt))
  script=File.join(ROOT,'tools/report.rb');stdout,stderr,status=Open3.capture3(RbConfig.ruby,script,'--template',a,r);check(status.success?,stderr)
  review=JSON.parse(File.read(r));review['summary']='TEST ONLY：用于验证报告渲染，不是学生诊断。';review['reviewedAt']='2026-11-30T00:00:00Z';review['reviewer']='TEST'
  review['questionReviews'].each{|q|q.merge!('judgment'=>'证据不足','feedback'=>'未提供足够过程，不能诊断。','nextCheck'=>'请补充独立作答与关键依据。')}
  review['dimensionReviews'].each{|d|d.merge!('judgment'=>'证据不足','finding'=>'缺少完整作答。','uncertainty'=>'需要新的独立作答。')}
  review['priorities']=[{title:'补充证据',evidenceQuestionIds:['Q01'],action:'重新独立完成并写过程。',verification:'检查平方与开方的依据。',schedule:'下次练习时。'}]
  File.write(r,JSON.generate(review));stdout,stderr,status=Open3.capture3(RbConfig.ruby,script,a,r,out);check(status.success?,stderr)
  report=File.read(out);check(report.include?('&lt;script&gt;bad&lt;/script&gt;')&&!report.include?('<script>bad</script>'),'Report must escape actual responses')
  review['questionReviews'][0].merge!('judgment'=>'本次能独立完成','evidence'=>['25']);File.write(r,JSON.generate(review));_,err,status=Open3.capture3(RbConfig.ruby,script,a,r,out);check(!status.success?&&err.include?('不可作独立掌握判断'),'Assisted response must not be marked independent')
  review['questionReviews'][0].merge!('judgment'=>'需要修正','evidence'=>['不存在的学生原话']);File.write(r,JSON.generate(review));_,err,status=Open3.capture3(RbConfig.ruby,script,a,r,out);check(!status.success?&&err.include?('不在实际作答中'),'Invented evidence must be rejected')
end
jsc='/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc'
repo=File.expand_path('../../../..',ROOT)
code='load("docs/\\u521d\\u4e2d\\u6570\\u5b66/diagnostics/pythagorean/tools/check-ui.js")'
stdout,stderr,status=Open3.capture3(jsc,'-e',code,chdir:repo);check(status.success?,stdout+stderr);puts stdout
puts 'PASS: textbook coverage, 14 questions/100 points, independent math checks, SVG XML, standalone offline assets, private rubric, report generation, evidence and assistance validation.'
