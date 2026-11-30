# Extract the supplied DOCX papers without modifying them. Standard-library Ruby.
require 'rexml/document'
require 'open3'
require 'json'
require 'fileutils'
require 'cgi'
require 'digest'
ROOT = File.expand_path('..', __dir__)
INPUT = ARGV[0] || '/Users/lufyc/Downloads/2027版.知识清单.数学.全国版.初中.学生用书/全国最新中考试卷精选/中考真题卷/26年精选全国中考真题卷'
def h(s); CGI.escapeHTML(s.to_s); end
def plain(e)
  return e.text.to_s if %w[w:t m:t].include?(e.expanded_name)
  e.elements.map { |c| plain(c) }.join
end
def val(e, path, default='')
  child=REXML::XPath.first(e,path)
  child ? (child.attributes['m:val'] || child.attributes['w:val'] || default) : default
end
def math_text(text)
  text.to_s.each_char.map do |c|
    {'\\'=>'\\backslash ', '{'=>'\\{', '}'=>'\\}', '_'=>'\\_', '&'=>'\\&', '#'=>'\\#', '$'=>'\\$', '%'=>'\\%', '∽'=>'\\sim ', '△'=>'\\triangle ', '▱'=>'\\mathord{\\unicode{x25B1}}', '∥'=>'\\parallel ', '∵'=>'\\because ', '∴'=>'\\therefore ', '⩾'=>'\\ge ', '⩽'=>'\\le ', '　'=>' ', '​'=>''}[c] || c
  end.join.gsub(/[\p{Han}]+/) { |s| "\\text{#{s}}" }.gsub(/\b(sin|cos|tan|cot)\b/){|s|"\\#{s} "}
end
def math(e)
  tag=e.name
  children=-> { e.elements.reject { |c| c.name.end_with?('Pr') || c.name=='ctrlPr' }.map { |c| math(c) }.join }
  child=->(name) { c=e.elements["m:#{name}"]; c ? math(c) : '' }
  case tag
  when 't' then math_text(e.text)
  when 'f' then "\\frac{#{child.call('num')}}{#{child.call('den')}}"
  when 'rad'
    degree=child.call('deg'); "\\sqrt#{degree.empty? ? '' : "[#{degree}]"}{#{child.call('e')}}"
  when 'sSup' then "{#{child.call('e')}}^{#{child.call('sup')}}"
  when 'sSub' then "{#{child.call('e')}}_{#{child.call('sub')}}"
  when 'sSubSup' then "{#{child.call('e')}}_{#{child.call('sub')}}^{#{child.call('sup')}}"
  when 'd'
    begc=val(e,'m:dPr/m:begChr','('); endc=val(e,'m:dPr/m:endChr',')')
    delim=->(s) { {'{'=>'\\{','}'=>'\\}',''=>' .','‖'=>'\\Vert','|'=>'|','⌈'=>'\\lceil','⌉'=>'\\rceil','⌊'=>'\\lfloor','⌋'=>'\\rfloor'}[s] || s }
    parts=e.get_elements('m:e').map { |c| math(c) }
    sep=val(e,'m:dPr/m:sepChr','|')
    "\\left#{delim.call(begc)} #{parts.join("\\middle#{delim.call(sep)} ")} \\right#{delim.call(endc)}"
  when 'm'
    rows=e.get_elements('m:mr').map { |r| r.get_elements('m:e').map { |c| math(c) }.join(' & ') }
    "\\begin{matrix}#{rows.join(' \\\\ ')}\\end{matrix}"
  when 'groupChr'
    chr=val(e,'m:groupChrPr/m:chr','⏟')
    command={'⏜'=>'overgroup','⏝'=>'undergroup','⏞'=>'overbrace','⏟'=>'underbrace'}[chr] || 'overbrace'
    "\\#{command}{#{child.call('e')}}"
  when 'bar' then "\\#{val(e,'m:barPr/m:pos','bot')=='top' ? 'overline' : 'underline'}{#{child.call('e')}}"
  else children.call
  end
end
class Converter
  attr_reader :formulas, :images
  def initialize(paper, relationships)
    @paper=paper; @relationships=relationships; @formulas=[]; @images=[]
  end
  def convert(e)
    name=e.expanded_name
    case name
    when 'w:t' then h(e.text)
    when 'w:tab' then '<span class="tab">　</span>'
    when 'w:br','w:cr' then '<br>'
    when 'm:oMath','m:oMathPara'
      latex=math(e); @formulas << latex
      "<span class=\"formula\" data-tex=\"#{h(latex)}\">#{h(plain(e))}</span>"
    when 'w:drawing','w:pict'
      img=REXML::XPath.first(e,'.//a:blip') || REXML::XPath.first(e,'.//v:imagedata')
      return '' unless img
      rid=img.attributes['r:embed'] || img.attributes['r:id']
      path=@relationships[rid]
      raise "Missing image relationship #{@paper}:#{rid}" unless path
      @images << path
      extent=REXML::XPath.first(e,'.//wp:extent')
      width=extent ? [extent.attributes['cx'].to_f/9525.0, 6].max.round(1) : 250
      "<img class=\"exam-image\" src=\"media/#{@paper}/#{h(File.basename(path))}\" style=\"width:#{width}px\" loading=\"lazy\" alt=\"原卷配图\">"
    when 'w:p'
      content=e.elements.reject { |c| c.expanded_name=='w:pPr' }.map { |c| convert(c) }.join
      content.empty? ? '' : "<p>#{content}</p>"
    when 'w:tbl'
      "<div class=\"table-scroll\"><table>#{e.get_elements('w:tr').map { |row| "<tr>#{row.get_elements('w:tc').map { |cell| "<td>#{cell.elements.map { |c| convert(c) }.join}</td>" }.join}</tr>" }.join}</table></div>"
    when 'mc:AlternateContent'
      choice=e.elements['mc:Choice'] || e.elements['mc:Fallback']
      choice ? choice.elements.map { |c| convert(c) }.join : ''
    when 'w:r'
      content=e.elements.reject { |c| c.expanded_name=='w:rPr' }.map { |c| convert(c) }.join
      align=val(e,'w:rPr/w:vertAlign')
      align=='superscript' ? "<sup>#{content}</sup>" : (align=='subscript' ? "<sub>#{content}</sub>" : content)
    else
      return '' if e.name.end_with?('Pr') || %w[w:instrText w:del].include?(name)
      e.elements.map { |c| convert(c) }.join
    end
  end
end
papers=[]; all_formulas=[]
files=Dir.glob(File.join(INPUT,'*.docx')).sort
raise 'Expected 32 input papers' unless files.length==32
files.each_with_index do |file,idx|
  pid=format('p%02d',idx+1)
  xml,status=Open3.capture2('unzip','-p',file,'word/document.xml'); raise 'Unzip failed' unless status.success?
  relxml,_=Open3.capture2('unzip','-p',file,'word/_rels/document.xml.rels')
  rels=REXML::Document.new(relxml).root.elements.map { |r| [r.attributes['Id'],r.attributes['Target']] }.to_h
  doc=REXML::Document.new(xml); converter=Converter.new(pid,rels)
  blocks=REXML::XPath.match(doc,'//w:body/*').reject { |e| e.expanded_name=='w:sectPr' }
  questions=[]; current=nil; mode=:stem; section=''; title=plain(blocks.first)
  blocks.each do |block|
    text=plain(block).strip.sub(/\A[\s\u3000]+/,'')
    if text.match?(/^(?:[一二三四五六七八九十]+[、．.]|第[一二三四五六七八九十]+部分)/) && text.match?(/选择|填空|解答|本大题|本题满分/)
      section=text; next
    end
    start=text.match(/\A(\d+)[.．、].{0,22}?2026/)
    tag=text.match(/\A(\d+)[.．、]\s*考点[:：]?(.*)/)
    # Two answer labels omit the literal "考点" in the supplied documents.
    alt=(File.basename(file).include?('天津') && text.start_with?('22.三角函数的实际应用')) || (File.basename(file).include?('浙江') && text.start_with?('22.用样本估计总体'))
    if start
      current={id:"#{pid}-q#{start[1]}",paperId:pid,number:start[1].to_i,type:section.include?('选择') ? '选择题' : (section.include?('填空') ? '填空题' : '解答题'), section:section,stemHtml:'',answerHtml:'',stemText:'',answerText:'',sourceTags:'',tagPresent:false}
      questions << current; mode=:stem
    elsif tag || alt
      raise "Answer without question #{file}: #{text}" unless current
      n=tag ? tag[1].to_i : 22
      raise "Question-answer number mismatch #{file}: #{n}" unless current[:number]==n
      current[:sourceTags]=tag ? tag[2].strip : text.sub(/^22\./,'')
      current[:tagPresent]=true; mode=:answer; next
    end
    next unless current
    content=converter.convert(block)
    current[mode==:stem ? :stemHtml : :answerHtml] << content
    current[mode==:stem ? :stemText : :answerText] << text+"\n" unless text.empty?
  end
  raise "Non-contiguous question numbers: #{file}" unless questions.map { |q|q[:number] }==(1..questions.size).to_a
  raise "Missing answer marker: #{file}" unless questions.all? { |q|q[:tagPresent] }
  questions.each { |q| q[:missing] = q[:stemText].strip.match?(/\A\d+[.．、]2026[^\n]*略\z/) }
  dest=File.join(ROOT,'originals',File.basename(file));FileUtils.mkdir_p(File.dirname(dest));FileUtils.cp(file,dest)
  dir=File.join(ROOT,'media',pid);FileUtils.mkdir_p(dir)
  converter.images.uniq.each do |target|
    image,status=Open3.capture2('unzip','-p',file,'word/'+target);raise 'Image extraction failed' unless status.success?
    File.binwrite(File.join(dir,File.basename(target)),image)
  end
  papers << {id:pid,name:File.basename(file,'.docx'),title:title,sourceFile:'originals/'+File.basename(file),sha256:Digest::SHA256.file(file).hexdigest,questionCount:questions.size,questions:questions}
  all_formulas.concat(converter.formulas)
  puts "#{pid} #{File.basename(file)}: #{questions.size}题, #{converter.images.uniq.size}张图"
end
File.write(File.join(ROOT,'data/extracted.json'),JSON.generate({papers:papers})+"\n")
File.write(File.join(ROOT,'data/formulas.json'),JSON.generate(all_formulas.uniq)+"\n")
puts "Extracted #{papers.sum { |p|p[:questions].size }} questions and #{all_formulas.uniq.size} unique formulas."
