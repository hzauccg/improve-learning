require 'json'
require 'base64'
require 'open3'
require 'digest'
require 'cgi'
ROOT = File.expand_path('..', __dir__)
EMBED_VIDEO = ARGV.include?('--embed-video')
VENDOR = File.expand_path('../../../../线性代数/vendor/katex', ROOT)
body = File.read(File.join(ROOT, 'lesson.html'))
formulae = body.scan(/\\\((.*?)\\\)|\\\[(.*?)\\\]/m).map { |inline, display| [inline || display, !display.nil?] }.uniq
jsc = '/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc'
source = "load(#{File.join(VENDOR, 'katex.min.js').to_json});print(JSON.stringify(#{formulae.to_json}.map(([s,d])=>katex.renderToString(s,{displayMode:d,throwOnError:true,output:'htmlAndMathml'}))));"
out, status = Open3.capture2(jsc, '-e', source)
raise 'KaTeX rendering failed' unless status.success?
math = formulae.zip(JSON.parse(out)).to_h
body.gsub!(/\\\((.*?)\\\)|\\\[(.*?)\\\]/m) { math.fetch([$1 || $2, !$2.nil?]) }
css = File.read(File.join(VENDOR, 'katex.min.css')).gsub(/url\(["']?(fonts\/[^)'" ]+)["']?\)/) do
  file = $1
  type = {'.woff2'=>'font/woff2', '.woff'=>'font/woff', '.ttf'=>'font/ttf'}.fetch(File.extname(file))
  "url(data:#{type};base64,#{Base64.strict_encode64(File.binread(File.join(VENDOR,file)))})"
end
body.sub!('<!-- STYLES -->', "<style>#{css}\n#{File.read(File.join(ROOT,'lesson.css'))}</style>")
body.sub!('<!-- SCRIPT -->', "<script>#{File.read(File.join(ROOT,'lesson.js'))}</script>")
course=JSON.parse(File.read(File.join(ROOT,'data/video-course.json')))
manifest=JSON.parse(File.read(File.join(ROOT,'data/video-manifest.json')))
raise 'Regenerate videos after changing course content' unless Digest::SHA256.hexdigest(JSON.generate(course))==manifest.fetch('fingerprint')
course['fingerprint']=manifest['fingerprint']
seconds=manifest.fetch('clips').values.sum { |clip| clip.fetch('duration') }.round
body.gsub!('<!-- VIDEO DURATION -->', "#{seconds / 60} 分 #{seconds % 60} 秒")
narration=manifest['narration']
voice_label=narration && narration['provider']=='OpenAI' ? "OpenAI AI 生成旁白（#{narration.fetch('voice')}）" : 'AI 合成中文旁白'
body.gsub!('<!-- VIDEO VOICE -->', CGI.escapeHTML(voice_label))
media=manifest.fetch('clips').to_h do |id,clip|
  path=File.join(ROOT,clip.fetch('file'))
  raise "Video hash mismatch: #{id}" if File.exist?(path) && Digest::SHA256.file(path).hexdigest!=clip.fetch('sha256')
  payload = EMBED_VIDEO ? {base64:Base64.strict_encode64(File.binread(path))} : {url:"#{clip.fetch('file')}?v=#{clip.fetch('sha256')[0,12]}"}
  [id,{duration:clip.fetch('duration')}.merge(payload)]
end
video_scripts="<script id=\"video-course-data\" type=\"application/json\">#{JSON.generate(course).gsub('<','\\u003c')}</script><script id=\"video-media-data\" type=\"application/json\">#{JSON.generate(media)}</script><script>#{File.read(File.join(ROOT,'video-model.js'))}</script><script>#{File.read(File.join(ROOT,'video-player.js'))}</script>"
body.sub!('<!-- VIDEO SCRIPT -->',video_scripts)
body.sub!('<head>', "<!-- KaTeX MIT license\n#{File.read(File.join(VENDOR,'LICENSE'))}\n-->\n<head>")
output = EMBED_VIDEO ? 'offline.html' : 'index.html'
File.write(File.join(ROOT,output), body)
puts "Built #{output}: #{formulae.length} formulas, #{body.bytesize} bytes (embedded video: #{EMBED_VIDEO})"
