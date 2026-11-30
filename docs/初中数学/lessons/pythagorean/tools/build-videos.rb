require 'json'
require 'digest'
require 'open3'
require 'fileutils'
require_relative 'openai-speech'
require_relative 'timed-speech'

$stdout.sync = true
root = File.expand_path('..', __dir__)
repo = File.expand_path('../../../..', root)
work = '/private/tmp/pythagorean-video-build'
stage = File.join(work, 'openai-videos')
FileUtils.mkdir_p(stage)
lock = File.open(File.join(work, 'build.lock'), 'w')
abort 'Another video build is running' unless lock.flock(File::LOCK_EX | File::LOCK_NB)
key = OpenAISpeech.key_from(paths: [File.join(repo, '.env.local'), File.expand_path('~/.bash_profile')])
speech = OpenAISpeech.new(cache_dir: File.join(work, 'openai-audio'), key: key)
source = File.join(__dir__, 'render-video.swift')
binary = File.join(work, 'render-video')
unless File.exist?(binary) && File.mtime(binary) >= File.mtime(source)
  abort 'Video renderer compile failed' unless system('swiftc', '-parse-as-library', '-module-cache-path', File.join(work, 'cache'), source, '-o', binary)
end
course = JSON.parse(File.read(File.join(root, 'data/video-course.json')))
course['voice'] = OpenAISpeech::SETTINGS[:voice]
manifest = {courseId: course['id'], fingerprint: Digest::SHA256.hexdigest(JSON.generate(course)),
            narration: {provider: 'OpenAI', aiGenerated: true}.merge(OpenAISpeech::SETTINGS), clips: {}}
begin
  course['units'].each_with_index do |unit, i|
    %w[intro explanation].each do |phase|
      id = "#{unit['id']}-#{phase}"
      puts "Synthesizing #{id} (OpenAI #{OpenAISpeech::SETTINGS[:voice]})"
      audio = TimedSpeech.join(speech,unit.fetch(phase),stage)
      output = File.join(stage, id + '.mp4')
      cache = File.join(stage, id + '.cache.json')
      signature = Digest::SHA256.hexdigest(JSON.generate(unit) + phase + File.read(source) + audio[:signature])
      if File.exist?(cache) && File.exist?(output)
        old = JSON.parse(File.read(cache))
        if old['signature'] == signature && Digest::SHA256.file(output).hexdigest == old.dig('metadata', 'sha256')
          manifest[:clips][id] = old['metadata']
          puts "Reused #{id}"
          next
        end
      end
      job = File.join(stage, id + '.json')
      payload = {scene: i + 1, phase: phase, title: unit['title'], sentences: unit.fetch(phase),
                 formulas: unit['beats'][phase].map { |beat| beat['formula'] }, cues: unit['beats'][phase].map { |beat| beat['cue'] }, timings: audio[:timings], audio: audio[:path], output: output, silent: File.join(stage, id + '-silent.mp4')}
      File.write(job, JSON.generate(payload))
      duration, status = Open3.capture2e(binary, job)
      abort "Render failed #{id}: #{duration}" unless status.success?
      seconds = Float(duration.strip)
      raise "Invalid duration: #{id}" unless seconds.finite? && seconds > 0.5
      metadata = {file: "media/videos/#{id}.mp4", duration: seconds, bytes: File.size(output),
                  sha256: Digest::SHA256.file(output).hexdigest, speechSignature: audio[:signature], timings: audio[:timings]}
      manifest[:clips][id] = metadata
      File.write(cache, JSON.generate({signature: signature, metadata: metadata}))
      puts "Rendered #{id}: #{seconds.round(2)}s (audio #{audio[:cached] ? 'cached' : 'generated'})"
    end
  end
rescue OpenAISpeech::Error => e
  abort e.message
end

# Publish only when all clips succeeded; roll back file replacements on failure.
changes = course['units'].flat_map { |u| %w[intro explanation].map { |p| [File.join(stage, "#{u['id']}-#{p}.mp4"), File.join(root, "media/videos/#{u['id']}-#{p}.mp4")] } }
File.write(File.join(stage, 'video-course.json'), JSON.pretty_generate(course) + "\n")
File.write(File.join(stage, 'video-manifest.json'), JSON.pretty_generate(manifest) + "\n")
%w[video-course.json video-manifest.json].each { |f| changes << [File.join(stage, f), File.join(root, 'data', f)] }
backups = []
begin
  changes.each do |src, dest|
    backup = File.join(stage, File.basename(dest) + '.previous')
    existed = File.exist?(dest)
    FileUtils.cp(dest, backup) if existed
    backups << [dest, backup, existed]
    FileUtils.cp(src, dest + '.new')
    File.rename(dest + '.new', dest)
  end
rescue StandardError
  backups.reverse_each { |dest, backup, existed| existed ? FileUtils.cp(backup, dest) : FileUtils.rm_f(dest) }
  raise
ensure
  changes.each { |_, dest| FileUtils.rm_f(dest + '.new') }
end
puts "Completed #{manifest[:clips].size} OpenAI narrated MP4 clips; #{manifest[:clips].values.sum { |v| v[:duration] || v['duration'] }.round}s"
