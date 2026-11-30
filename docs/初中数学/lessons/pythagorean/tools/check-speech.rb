require 'tmpdir'
require_relative 'openai-speech'

def check(condition, message)
  raise message unless condition
end

def rejects(message)
  begin
    yield
  rescue OpenAISpeech::Error => e
    check(e.message.include?(message), "Unexpected error: #{e.message}")
    return
  end
  raise 'Expected rejection'
end

Dir.mktmpdir('check-openai-speech') do |dir|
  profile = File.join(dir, 'profile')
  File.write(profile, "export OPENAI_API_KEY=\"test-secret\" # sample\n")
  check(OpenAISpeech.key_from(env: {}, paths: [profile]) == 'test-secret', 'Literal profile assignment')
  check(OpenAISpeech.key_from(env: {'OPENAI_API_KEY'=>'environment'}, paths: [profile]) == 'environment', 'Environment precedence')
  File.write(profile, 'export OPENAI_API_KEY="$(touch /tmp/never-execute-this)"')
  check(OpenAISpeech.key_from(env: {}, paths: [profile]).nil?, 'Do not execute shell syntax')
  wav = 'RIFF' + [136].pack('V') + 'WAVEfmt ' + [16, 1, 1, 24000, 48000, 2, 16].pack('VvvVVvv') + 'data' + [100].pack('V') + "\0" * 100
  calls = 0
  transport = lambda do |body, key|
    calls += 1
    data = JSON.parse(body)
    check(data['model'] == 'gpt-4o-mini-tts' && data['response_format'] == 'wav', 'Speech request format')
    check(!body.include?(key), 'No credential in request content or cache key')
    [200, wav]
  end
  speech = OpenAISpeech.new(cache_dir: dir, key: 'test-secret', transport: transport)
  first = speech.synthesize('勾股定理。')
  check(!first[:cached], 'First call generates')
  check(speech.synthesize('勾股定理。')[:cached] && calls == 1, 'Reuse unchanged audio')
  offline = OpenAISpeech.new(cache_dir: dir)
  check(offline.synthesize('勾股定理。')[:cached], 'Cached audio works without a key')
  rejects('missing') { offline.synthesize('新讲稿') }
  speech.synthesize('不同的讲稿')
  check(calls == 2, 'Text changes invalidate cache')
  other = OpenAISpeech.new(cache_dir: dir, key: 'test-secret', settings: OpenAISpeech::SETTINGS.merge(voice: 'cedar'), transport: transport)
  check(other.synthesize('勾股定理。')[:signature] != first[:signature], 'Voice changes invalidate cache')
  File.binwrite(first[:path], 'corrupt')
  check(!speech.synthesize('勾股定理。')[:cached], 'Corrupt cache regenerated')
  rejects('empty') { speech.synthesize('') }
  rejects('limit') { speech.synthesize('中' * 4097) }
  bad = OpenAISpeech.new(cache_dir: dir, key: 'test-secret', transport: ->(*) { [200, '<html>not audio</html>'] })
  rejects('invalid') { bad.synthesize('错误的音频') }
  denied = OpenAISpeech.new(cache_dir: dir, key: 'test-secret', transport: ->(*) { [401, '{"error":{"code":"invalid_api_key","message":"test-secret"}}'] })
  rejects('invalid_api_key') { denied.synthesize('认证失败') }
  retries = 0
  retrying = OpenAISpeech.new(cache_dir: dir, key: 'test-secret', sleeper: ->(*) {}, transport: ->(*) { retries += 1; retries < 3 ? [503, '{}'] : [200, wav] })
  retrying.synthesize('重试')
  check(retries == 3, 'Bounded transient retries')
  exhausted = OpenAISpeech.new(cache_dir: dir, key: 'test-secret', sleeper: ->(*) {}, transport: ->(*) { [429, '{"error":{"code":"rate_limit_exceeded"}}'] })
  rejects('rate_limit_exceeded') { exhausted.synthesize('限流') }
end
puts 'PASS: credential parsing, request format, audio cache/invalidation, missing key, invalid audio, authentication errors, bounded retries'
