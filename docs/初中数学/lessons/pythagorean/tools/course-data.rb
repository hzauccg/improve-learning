require 'json'
require_relative 'openai-speech'
root=File.expand_path('..',__dir__)
course=JSON.parse(File.read(File.join(root,'data/lesson-script.json')))
course['voice']=OpenAISpeech::SETTINGS[:voice]
course['units'].each do |unit|
  %w[intro explanation].each { |phase| unit[phase]=unit.fetch('beats').fetch(phase).map { |beat| beat.fetch('text') } }
  unit['formulas']=unit['beats']['explanation'].map { |beat| beat.fetch('formula') }
  unit['question']=unit['checkpoints'].first['question']
  unit['hint']='先回到图中的已知条件，辨认比较的量、直角与边的对应关系，再选能解释下一步的理由。'
  unit['checkpoints'].each do |gate|
    raise 'Checkpoint must precede another explanation' unless gate['after'].between?(0,unit[gate['phase']].size-1)
    raise 'Invalid options' unless gate['options'].map { |o| o['id'] }.uniq.size==3 && gate['options'].any? { |o| o['id']==gate['correct'] }
  end
end
File.write(File.join(root,'data/video-course.json'),JSON.pretty_generate(course)+"\n")
puts "Wrote #{course['units'].size} units / #{course['units'].sum { |u| u['checkpoints'].size }} checkpoints"
