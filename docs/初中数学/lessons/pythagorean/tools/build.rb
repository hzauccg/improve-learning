require 'json'
require 'base64'
require 'open3'
ROOT = File.expand_path('..', __dir__)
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
body.sub!('<head>', "<!-- KaTeX MIT license\n#{File.read(File.join(VENDOR,'LICENSE'))}\n-->\n<head>")
File.write(File.join(ROOT,'index.html'), body)
puts "Built offline lesson: #{formulae.length} formulas, #{body.bytesize} bytes"
