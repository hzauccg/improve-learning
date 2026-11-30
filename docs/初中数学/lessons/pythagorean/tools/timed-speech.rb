require 'digest'
require 'json'
# Join PCM speech clips with a short silent checkpoint window. No estimated word timings.
module TimedSpeech
  GAP=0.6
  def self.read_wav(path)
    bytes=File.binread(path);raise 'Invalid WAV' unless bytes[0,4]=='RIFF' && bytes[8,4]=='WAVE'
    pos=12;format=nil;data=nil
    while pos+8<=bytes.bytesize
      kind=bytes[pos,4];size=bytes[pos+4,4].unpack1('V');chunk=bytes[pos+8,[size,bytes.bytesize-pos-8].min]
      format=chunk if kind=='fmt ';data=chunk if kind=='data'
      pos+=8+size+(size%2)
    end
    raise 'Unsupported speech WAV' unless format && data && format.unpack1('v')==1
    {format:format,data:data,rate:format[8,4].unpack1('V'),align:format[12,2].unpack1('v')}
  end
  def self.join(speech,texts,folder)
    parts=texts.map { |text| speech.synthesize(text) };waves=parts.map { |part| read_wav(part[:path]) }
    format=waves.first[:format];raise 'Incompatible speech formats' unless waves.all? { |w| w[:format]==format }
    rate=waves.first[:rate];align=waves.first[:align];gap="\0"*((rate*GAP/align).round*align)
    pcm=''.b;timings=[]
    waves.each { |w| start=pcm.bytesize.to_f/rate;pcm<<w[:data];timings<<{start:start,end:pcm.bytesize.to_f/rate};pcm<<gap }
    signature=Digest::SHA256.hexdigest(parts.map { |part| part[:signature] }.join+GAP.to_s+'timed-v1')
    path=File.join(folder,signature+'.wav')
    content='fmt '+[format.bytesize].pack('V')+format+'data'+[pcm.bytesize].pack('V')+pcm
    File.binwrite(path,'RIFF'+[content.bytesize+4].pack('V')+'WAVE'+content)
    {path:path,signature:signature,timings:timings,cached:parts.all? { |part| part[:cached] }}
  end
end
