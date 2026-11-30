require 'json';require 'open3';require 'tmpdir';require 'digest';require 'base64'
root=File.expand_path('..',__dir__)
course=JSON.parse(File.read(File.join(root,'data/video-course.json')))
manifest=JSON.parse(File.read(File.join(root,'data/video-manifest.json')))
raise 'Course changed without regenerated videos' unless manifest['fingerprint']==Digest::SHA256.hexdigest(JSON.generate(course))
raise 'Expected 24 clips' unless manifest['clips'].size==24
raise 'Expected 26 guided checkpoints' unless course['units'].sum { |u| u.fetch('checkpoints').size }==26
course['units'].each do |unit|
  %w[intro explanation].each do |phase|
    clip=manifest['clips'].fetch("#{unit['id']}-#{phase}")
    beats=unit.fetch('beats').fetch(phase);timings=clip.fetch('timings')
    raise "Missing beat timings #{unit['id']} #{phase}" unless timings.size==beats.size
    timings.each_with_index do |t,i|
      raise 'Invalid speech boundary' unless t['start']>=0 && t['end']>t['start'] && t['end']<clip['duration']
      raise 'Overlapping speech beats' if i>0 && t['start']-timings[i-1]['end']<0.59
    end
    unit['checkpoints'].select { |g| g['phase']==phase }.each do |gate|
      boundary=timings.fetch(gate.fetch('after'))['end']+0.25
      following=timings[gate['after']+1]&.fetch('start') || clip['duration']
      raise 'Checkpoint must stop before the next narrated deduction' unless boundary<following
      raise 'Missing option feedback' unless gate['options'].all? { |o| !o['feedback'].to_s.empty? }
    end
  end
end
if manifest['narration']
  raise 'Missing AI voice disclosure metadata' unless manifest['narration']['provider']=='OpenAI' && manifest['narration']['aiGenerated']==true
  raise 'Voice metadata mismatch' unless course['voice']==manifest['narration']['voice']
  raise 'Missing speech signatures' unless manifest['clips'].values.all? { |c| c['speechSignature'].to_s.match?(/\A[0-9a-f]{64}\z/) }
end
manifest['clips'].each do |id,m|
  path=File.join(root,m['file']);raise "Missing or empty video #{id}" unless File.size(path)>10000&&m['duration']>2
  raise "Video checksum mismatch #{id}" unless Digest::SHA256.file(path).hexdigest==m['sha256']
end
html=File.read(File.join(root,'index.html'))
raise 'Missing OpenAI voice disclosure' if manifest['narration'] && !html.include?('OpenAI AI 生成旁白')
raise 'Unresolved video placeholders' if html.match?(/<!-- VIDEO (DURATION|VOICE) -->/)
embedded=JSON.parse(html[/<script id="video-media-data" type="application\/json">(.*?)<\/script>/m,1])
manifest['clips'].each do |id,m|
  item=embedded.fetch(id)
  if item['base64']
    raise "Embedded media mismatch #{id}" unless Digest::SHA256.hexdigest(Base64.strict_decode64(item['base64']))==m['sha256']
  else
    raise "Media path/version mismatch #{id}" unless item.fetch('url')=="#{m['file']}?v=#{m['sha256'][0,12]}"
  end
end
raise 'Should not fetch external video' if html.match?(/<video[^>]+src="https?:/)
script=File.read(File.join(root,'video-model.js'))+"\nconst course=#{JSON.generate(course)};\n"+<<~'JS'
 function assert(ok,msg){if(!ok)throw Error(msg);}function rejects(fn,msg){let failed=false;try{fn();}catch(e){failed=true;}assert(failed,msg);}
 const model=new PythagoreanVideoModel(course,'test-hash');
 rejects(()=>model.choose(1),'cannot skip question');rejects(()=>model.submit('out of phase',false),'cannot submit while playing');
 assert(model.end()==='question','intro ends at question');assert(model.end()==='question','end cannot bypass question');rejects(()=>model.submit('   ',false),'empty answer blocked');
 model.draft('UI_TEST_ONLY：这是模拟测试，不是学生作答。',false);model.hint();model.submit('UI_TEST_ONLY：这是模拟测试，不是学生作答。',false);
 assert(model.state.phase==='explanation','submission unlocks explanation');assert(model.state.answers.s01.hintUsed,'hint recorded');assert(model.state.history.length===1,'submission history');
 let resumed=new PythagoreanVideoModel(course,'test-hash',JSON.parse(JSON.stringify(model.state)));assert(resumed.state.phase==='explanation'&&resumed.state.answers.s01.hintUsed,'restore preserves submission');
 model.end();assert(model.state.index===1&&model.state.phase==='intro','explanation unlocks next');
 for(let i=1;i<course.units.length;i++){assert(model.state.index===i,'sequential unit');model.end();rejects(()=>model.choose(i+1),'future unit locked');if(i===1)model.submit('',true);else model.submit('UI_TEST_ONLY 思路 '+i,false);model.end();}
 assert(model.state.phase==='done'&&model.state.finished.length===12,'all units finish');assert(model.state.answers.s02.uncertain,'explicit unknown allowed');
 const exported=model.export();assert(exported.questionSnapshot.length===12&&exported.kind==='guided-video-learning','export questions and evidence');exported.answers.s01.text='changed';assert(model.state.answers.s01.text!=='changed','export is independent snapshot');
 model.choose(0);model.end();model.submit('UI_TEST_ONLY 修订思路',false);model.end();assert(model.state.finished.length===12&&model.state.history.length===13,'replay revision preserves completions and history');
 let bad=JSON.parse(JSON.stringify(model.state));bad.fingerprint='other';rejects(()=>new PythagoreanVideoModel(course,'test-hash',bad),'version mismatch blocked');
 bad=JSON.parse(JSON.stringify(model.state));delete bad.answers.s01;rejects(()=>new PythagoreanVideoModel(course,'test-hash',bad),'completion without answer blocked');
 const fresh=new PythagoreanVideoModel(course,'test-hash');bad=JSON.parse(JSON.stringify(fresh.state));bad.index=5;rejects(()=>new PythagoreanVideoModel(course,'test-hash',bad),'restore cannot skip checkpoints');
 bad=JSON.parse(JSON.stringify(fresh.state));bad.phase='explanation';rejects(()=>new PythagoreanVideoModel(course,'test-hash',bad),'restore cannot unlock explanation');
 bad=JSON.parse(JSON.stringify(fresh.state));bad.answers.s01={text:'',uncertain:false,hintUsed:false};rejects(()=>new PythagoreanVideoModel(course,'test-hash',bad),'invalid cached answer rejected');
 print('PASS: required checkpoints, blank rejection, explicit unknown, hints, sequential unlock, replay revisions, restore validation, independent export.');
JS
Dir.mktmpdir('pythagorean-video-check-') do |dir|
  path=File.join(dir,'check.js');File.write(path,script)
  out,status=Open3.capture2e('/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc',path)
  raise out unless status.success?;puts out
end
puts "PASS: 24 checksummed MP4 assets with valid HTML references; #{manifest['clips'].values.sum{|v|v['duration']}.round}s narration."
