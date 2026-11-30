require 'json'
require 'digest'
require 'fileutils'
require 'net/http'

# Local production only. Never include credentials in HTML or render jobs.
class OpenAISpeech
  class Error < StandardError; end
  SETTINGS = {
    model: 'gpt-4o-mini-tts', voice: 'marin', response_format: 'wav',
    instructions: '请用自然、清晰的标准普通话，像一位耐心的初中数学老师讲解。语气温和，语速适中偏慢，句间稍作停顿，关键条件和数学结论略加重音。严格逐字朗读输入内容，不增加开场白、不改写、不回答其中的问题。英文字母按字母名读，数字和数学关系读清楚。不要背景音乐或音效。'
  }.freeze

  # Read literal assignments only; never execute a profile or shell expressions.
  def self.key_from(env: ENV, paths: [])
    key = env['OPENAI_API_KEY'].to_s.strip
    return key unless key.empty?
    paths.each do |path|
      next unless File.file?(path)
      File.readlines(path).reverse_each do |line|
        match = line.match(/^\s*(?:export\s+)?OPENAI_API_KEY\s*=\s*(?:'([^']*)'|"([^"$`\\]*)"|([^\s;'"$`\\]+))\s*;?\s*(?:#.*)?$/)
        next unless match
        key = match.captures.compact.first.to_s.strip
        return key unless key.empty?
      end
    end
    nil
  end

  def initialize(cache_dir:, key: nil, settings: SETTINGS, transport: nil, sleeper: nil)
    @cache_dir, @key, @settings = cache_dir, key, settings
    @transport = transport || method(:request)
    @sleeper = sleeper || ->(seconds) { sleep seconds }
    FileUtils.mkdir_p(cache_dir)
  end

  def payload(text)
    raise Error, 'Narration is empty or exceeds the Speech API input limit' if text.strip.empty? || text.length > 4096
    @settings.merge(input: text)
  end

  def synthesize(text)
    body = JSON.generate(payload(text))
    signature = Digest::SHA256.hexdigest(body)
    audio = File.join(@cache_dir, signature + '.wav')
    checksum = audio + '.sha256'
    if File.file?(audio) && File.file?(checksum) && valid_wav?(File.binread(audio)) && Digest::SHA256.file(audio).hexdigest == File.read(checksum).strip
      return {path: audio, signature: signature, cached: true}
    end
    raise Error, 'OPENAI_API_KEY missing: configure the environment, .env.local, or a literal assignment in ~/.bash_profile' if @key.to_s.empty?
    attempts = 0
    loop do
      attempts += 1
      code, bytes = @transport.call(body, @key)
      if code == 200
        raise Error, 'OpenAI returned invalid or empty WAV audio' unless valid_wav?(bytes)
        temporary = audio + ".#{Process.pid}.tmp"
        File.binwrite(temporary, bytes)
        File.rename(temporary, audio)
        File.write(checksum, Digest::SHA256.hexdigest(bytes) + "\n")
        return {path: audio, signature: signature, cached: false}
      end
      if (code == 429 || code >= 500) && attempts < 3
        @sleeper.call(2**attempts)
        next
      end
      # Log only a constrained error code, never response bodies or credentials.
      error_code = begin
        value = JSON.parse(bytes).dig('error', 'code').to_s
        value.match?(/\A[a-z_]{1,60}\z/) ? value : 'unknown'
      rescue JSON::ParserError, TypeError
        'unknown'
      end
      raise Error, "OpenAI Speech HTTP #{code} (#{error_code}); existing published videos were preserved"
    end
  rescue IOError, SystemCallError, Timeout::Error, OpenSSL::SSL::SSLError => e
    raise Error, "OpenAI connection failed (#{e.class}); rerun to resume cached clips"
  end

  private

  def valid_wav?(bytes)
    bytes && bytes.bytesize > 44 && bytes[0, 4] == 'RIFF' && bytes[8, 4] == 'WAVE' && bytes.include?('data')
  end

  def request(body, key)
    uri = URI('https://api.openai.com/v1/audio/speech')
    http = Net::HTTP.new(uri.host, uri.port)
    http.use_ssl = true
    http.open_timeout, http.read_timeout = 30, 240
    req = Net::HTTP::Post.new(uri.request_uri)
    req['Authorization'] = "Bearer #{key}"
    req['Content-Type'] = 'application/json'
    req.body = body
    response = http.request(req)
    [response.code.to_i, response.body]
  end
end
