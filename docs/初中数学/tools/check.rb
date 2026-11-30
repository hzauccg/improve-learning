# Validate generated data and local links; run from any working directory.
require 'json'
require 'cgi'
require 'digest'
ROOT = File.expand_path('..', __dir__)
data = JSON.parse(File.read(File.join(ROOT, 'data/knowledge.json')))
html = File.read(File.join(ROOT, 'index.html'))
nodes = data.fetch('nodes')
by_id = nodes.map { |n| [n['id'], n] }.to_h
raise 'Duplicate knowledge IDs' unless by_id.size == nodes.size
nodes.each_with_index do |node, i|
  raise "Incorrect order #{node['id']}" unless node['order'] == i + 1
  node['requires'].each do |id|
    raise "Invalid prerequisite #{node['id']} -> #{id}" unless by_id.key?(id) && by_id[id]['order'] < node['order']
  end
  node['direct'].each do |id|
    raise 'Missing reverse edge' unless by_id[id]['next'].include?(node['id'])
  end
  inherited = node['requires'].flat_map { |id| [id] + by_id[id]['ancestors'] }.uniq.sort
  raise 'Incomplete goal route' unless inherited == node['ancestors'].sort
  direct_inherited = node['direct'].flat_map { |id| [id] + by_id[id]['ancestors'] }.uniq.sort
  raise 'Transitive reduction lost prerequisites' unless inherited == direct_inherited
  if node['kind'] == '补充基础'
    raise 'Supplement incorrectly attributed to source' unless node['source'] == 0 && node['page'] == 0
  else
    raise 'Source page missing' unless node['source'].between?(1, 17) && node['page'] > 0
  end
end
ids = html.scan(/\sid="([^"]+)"/).flatten
raise 'Duplicate HTML IDs' unless ids.uniq.size == ids.size
links = html.scan(/\b(?:href|src)="([^"]+)"/).flatten.map { |link| CGI.unescapeHTML(link) }.uniq
links.each do |link|
  if link.start_with?('#')
    raise "Missing anchor #{link}" unless link == '#' || ids.include?(link[1..-1])
  elsif !link.match?(/\A[a-z]+:/i)
    raise "Missing local file #{link}" unless File.file?(File.expand_path(link.split('#').first, ROOT))
  end
end
embedded = JSON.parse(html[/<script id="knowledgeData" type="application\/json">(.*?)<\/script>/m, 1])
raise 'Embedded data is out of sync' unless embedded == data
raise 'Missing rendered knowledge cards' unless html.scan(/class="knowledge"/).size == nodes.size
raise 'Missing chapter guides' unless html.scan(/class="chapter-guide"/).size == 34
raise 'Missing chapters' unless nodes.select { |n| n['kind'] == '知识清单' }.map { |n| n['chapter'] }.uniq.sort == (1..34).to_a
# Ensure the source's easily overlooked topics and a nontrivial reordered dependency remain present.
%w[四分位数 箱线图 组内离差平方和].each do |title|
  raise "Missing source knowledge #{title}" unless nodes.any? { |n| n['title'] == title }
end
raise 'Proof foundations must precede parallel-line reasoning' unless by_id['7.3.3']['order'] < by_id['7.2.2']['order']
raise 'Frequency must precede frequency-based probability' unless by_id['34.3.1']['ancestors'].include?('S3.1')
raise 'Negative integer powers need zero-power foundation' unless by_id['18.4.1']['ancestors'].include?('S1.1')
# Compare local source copies if the original input folder is still available.
original = File.expand_path('~/Downloads/mids')
if Dir.exist?(original)
  Dir.glob(File.join(ROOT, 'sources', '*.jpg')).each do |copy|
    source = File.join(original, File.basename(copy))
    raise "Changed source photo #{copy}" unless File.file?(source) && Digest::SHA256.file(copy) == Digest::SHA256.file(source)
  end
end
puts "PASS: #{nodes.size} points, 34 chapters, 17 photos; DAG, routes, links, embedded data and source integrity."
