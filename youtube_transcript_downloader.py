import argparse
import re
import csv
import os
import json
import subprocess
import shutil
from datetime import timedelta

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api.formatters import SRTFormatter, TextFormatter

# Create API instance
ytt_api = YouTubeTranscriptApi()


def extract_video_id(url):
    """
    Extract video ID from various YouTube URL formats.
    
    Supported formats:
    - https://www.youtube.com/watch?v=VIDEO_ID
    - https://youtu.be/VIDEO_ID
    - https://www.youtube.com/embed/VIDEO_ID
    - https://www.youtube.com/v/VIDEO_ID
    - Just the VIDEO_ID itself
    """
    patterns = [
        r'(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/|youtube\.com\/v\/)([^&\n?#]+)',
        r'^([a-zA-Z0-9_-]{11})$'  # Just the video ID
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    return None


def get_available_transcripts(video_id):
    """
    Get all available transcripts for a video.
    Returns transcript list object and information about available languages.
    """
    try:
        transcript_list = ytt_api.list(video_id)
        
        available_transcripts = {
            'manual': [],
            'generated': []
        }
        
        # Iterate through all transcripts
        for transcript in transcript_list:
            info = {
                'language': transcript.language,
                'language_code': transcript.language_code,
                'is_translatable': transcript.is_translatable
            }
            if transcript.is_generated:
                available_transcripts['generated'].append(info)
            else:
                available_transcripts['manual'].append(info)
        
        return transcript_list, available_transcripts
        
    except Exception as e:
        print(f"Error: {e}")
        return None, None


def display_available_transcripts(available_transcripts):
    """Display available transcripts in a formatted way."""
    if available_transcripts is None:
        return
    
    print("=" * 50)
    print("AVAILABLE TRANSCRIPTS")
    print("=" * 50)
    
    print("\n📝 Manual Transcripts:")
    if available_transcripts['manual']:
        for t in available_transcripts['manual']:
            arabic_marker = " ⭐ (Arabic)" if t['language_code'] == 'ar' else ""
            print(f"  - {t['language']} ({t['language_code']}){arabic_marker}")
    else:
        print("  No manual transcripts available")
    
    print("\n🤖 Auto-Generated Transcripts:")
    if available_transcripts['generated']:
        for t in available_transcripts['generated']:
            arabic_marker = " ⭐ (Arabic)" if t['language_code'] == 'ar' else ""
            print(f"  - {t['language']} ({t['language_code']}){arabic_marker}")
    else:
        print("  No auto-generated transcripts available")
    
    print("=" * 50)


def get_arabic_transcript(video_id, transcript_list=None):
    """
    Try to get Arabic transcript with the following priority:
    1. Manual Arabic transcript
    2. Auto-generated Arabic transcript
    3. Any transcript translated to Arabic
    4. Fall back to any available transcript
    
    Returns tuple: (transcript_data, language_info)
    """
    if transcript_list is None:
        try:
            transcript_list = ytt_api.list(video_id)
        except Exception as e:
            print(f"Error fetching transcripts: {e}")
            return None, None
    
    # Priority 1: Try to get manual Arabic transcript
    try:
        transcript = transcript_list.find_manually_created_transcript(['ar'])
        print("✅ Found manual Arabic transcript!")
        fetched = transcript.fetch()
        return fetched.to_raw_data(), {'type': 'manual', 'language': 'Arabic', 'code': 'ar'}
    except Exception:
        pass
    
    # Priority 2: Try to get auto-generated Arabic transcript
    try:
        transcript = transcript_list.find_generated_transcript(['ar'])
        print("✅ Found auto-generated Arabic transcript!")
        fetched = transcript.fetch()
        return fetched.to_raw_data(), {'type': 'auto-generated', 'language': 'Arabic', 'code': 'ar'}
    except Exception:
        pass
    
    # Priority 3: Try to translate any available transcript to Arabic
    try:
        for transcript in transcript_list:
            if transcript.is_translatable:
                translated = transcript.translate('ar')
                print(f"✅ Translated {transcript.language} transcript to Arabic!")
                fetched = translated.fetch()
                return fetched.to_raw_data(), {
                    'type': 'translated', 
                    'language': 'Arabic (translated from ' + transcript.language + ')', 
                    'code': 'ar'
                }
    except Exception:
        pass
    
    # Priority 4: Fall back to any available transcript
    try:
        for transcript in transcript_list:
            print(f"⚠️ Arabic not available. Using {transcript.language} transcript instead.")
            fetched = transcript.fetch()
            return fetched.to_raw_data(), {
                'type': 'auto-generated' if transcript.is_generated else 'manual',
                'language': transcript.language,
                'code': transcript.language_code
            }
    except Exception as e:
        print(f"Error: Could not fetch any transcript. {e}")
        return None, None
    
    return None, None


def format_timestamp(seconds):
    """Convert seconds to HH:MM:SS format."""
    td = timedelta(seconds=seconds)
    hours, remainder = divmod(td.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    else:
        return f"{minutes:02d}:{seconds:02d}"


def format_srt_timestamp(seconds):
    """Convert seconds to SRT format (HH:MM:SS,mmm)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def format_transcript(transcript_data, language_info):
    """Format transcript data into a readable structure."""
    if transcript_data is None:
        return None
    
    formatted = []
    for entry in transcript_data:
        formatted.append({
            'timestamp': format_timestamp(entry['start']),
            'start_seconds': entry['start'],
            'duration': entry['duration'],
            'end_seconds': entry['start'] + entry['duration'],
            'text': entry['text']
        })
    
    return formatted


def display_transcript(formatted_transcript, language_info, max_entries=10):
    """Display transcript in a formatted way."""
    if formatted_transcript is None:
        print("No transcript available.")
        return
    
    print("\n" + "=" * 60)
    print(f"TRANSCRIPT ({language_info['language']} - {language_info['type']})")
    print("=" * 60)
    
    display_count = min(max_entries, len(formatted_transcript))
    
    for i, entry in enumerate(formatted_transcript[:display_count]):
        print(f"\n[{entry['timestamp']}] {entry['text']}")
    
    if len(formatted_transcript) > max_entries:
        print(f"\n... and {len(formatted_transcript) - max_entries} more entries")
    
    print("\n" + "=" * 60)
    print(f"Total entries: {len(formatted_transcript)}")
    print("=" * 60)


def export_to_txt(formatted_transcript, filename, language_info):
    """Export transcript to a text file with timestamps."""
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(f"Transcript ({language_info['language']} - {language_info['type']})\n")
        f.write("=" * 50 + "\n\n")
        
        for entry in formatted_transcript:
            f.write(f"[{entry['timestamp']}] {entry['text']}\n")
    
    print(f"✅ Saved to {filename}")


def export_to_csv(formatted_transcript, filename, language_info):
    """Export transcript to CSV file."""
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Timestamp', 'Start (seconds)', 'Duration', 'Text'])
        
        for entry in formatted_transcript:
            writer.writerow([
                entry['timestamp'],
                entry['start_seconds'],
                entry['duration'],
                entry['text']
            ])
    
    print(f"✅ Saved to {filename}")


def export_to_srt(transcript_data, filename):
    """Export transcript to SRT subtitle format."""
    with open(filename, 'w', encoding='utf-8') as f:
        for i, entry in enumerate(transcript_data, 1):
            start = entry['start']
            end = start + entry['duration']
            
            f.write(f"{i}\n")
            f.write(f"{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}\n")
            f.write(f"{entry['text']}\n\n")
    
    print(f"✅ Saved to {filename}")


def fix_overlapping_segments(transcript_data, min_duration=0.3):
    """
    Fix overlapping transcript segments by trimming them to not overlap.
    
    This keeps each segment's ORIGINAL text but adjusts the audio boundaries
    so that each segment ends when the next one begins (no overlap).
    
    Args:
        transcript_data: List of transcript entries with 'start', 'duration', 'text'
        min_duration: Minimum segment duration in seconds (default: 0.3)
    
    Returns:
        List of non-overlapping segments with original text preserved
    """
    if not transcript_data:
        return []
    
    # Sort by start time
    sorted_data = sorted(transcript_data, key=lambda x: x['start'])
    
    fixed_segments = []
    
    for i, entry in enumerate(sorted_data):
        start = entry['start']
        original_end = entry['start'] + entry['duration']
        text = entry['text'].strip()
        
        # Determine the end time: either original end or when next segment starts
        if i < len(sorted_data) - 1:
            next_start = sorted_data[i + 1]['start']
            # If next segment starts before this one ends, trim this segment
            end = min(original_end, next_start)
        else:
            end = original_end
        
        duration = end - start
        
        # Only keep segments with minimum duration and non-empty text
        if duration >= min_duration and text:
            fixed_segments.append({
                'start': round(start, 3),
                'duration': round(duration, 3),
                'text': text
            })
    
    print(f"   📊 Fixed {len(transcript_data)} segments → {len(fixed_segments)} non-overlapping segments")
    
    return fixed_segments


def merge_short_segments(segments, min_duration=2.0, max_duration=15.0):
    """
    Optionally merge very short segments into longer ones for better STT training.
    
    Args:
        segments: List of non-overlapping segments
        min_duration: Minimum desired duration (segments shorter will be merged)
        max_duration: Maximum duration (won't merge beyond this)
    
    Returns:
        List of merged segments
    """
    if not segments:
        return []
    
    merged = []
    current = {
        'start': segments[0]['start'],
        'end': segments[0]['start'] + segments[0]['duration'],
        'texts': [segments[0]['text']]
    }
    
    for seg in segments[1:]:
        seg_end = seg['start'] + seg['duration']
        current_duration = current['end'] - current['start']
        potential_duration = seg_end - current['start']
        
        # Merge if current is too short and merging won't exceed max
        if current_duration < min_duration and potential_duration <= max_duration:
            current['end'] = seg_end
            current['texts'].append(seg['text'])
        else:
            # Save current and start new
            merged.append({
                'start': current['start'],
                'duration': round(current['end'] - current['start'], 3),
                'text': ' '.join(current['texts'])
            })
            current = {
                'start': seg['start'],
                'end': seg_end,
                'texts': [seg['text']]
            }
    
    # Don't forget the last one
    merged.append({
        'start': current['start'],
        'duration': round(current['end'] - current['start'], 3),
        'text': ' '.join(current['texts'])
    })
    
    if len(merged) != len(segments):
        print(f"   📊 Merged short segments: {len(segments)} → {len(merged)} segments")
    
    return merged


def create_non_overlapping_segments(transcript_data, target_duration=10.0, min_duration=2.0, max_duration=20.0):
    """
    Create clean, non-overlapping segments with target duration for STT training.
    
    This is an alternative approach that creates fixed-duration segments,
    which can be better for some STT training pipelines.
    
    Args:
        transcript_data: List of transcript entries
        target_duration: Target duration for each segment (default: 10.0 seconds)
        min_duration: Minimum segment duration (default: 2.0 seconds)
        max_duration: Maximum segment duration (default: 20.0 seconds)
    
    Returns:
        List of non-overlapping segments with target duration
    """
    if not transcript_data:
        return []
    
    # Sort by start time
    sorted_data = sorted(transcript_data, key=lambda x: x['start'])
    
    segments = []
    current_segment = {
        'start': sorted_data[0]['start'],
        'texts': [],
        'last_end': sorted_data[0]['start']
    }
    
    for entry in sorted_data:
        entry_start = entry['start']
        entry_end = entry['start'] + entry['duration']
        entry_text = entry['text'].strip()
        
        current_duration = entry_end - current_segment['start']
        
        # If adding this would exceed max duration, save current and start new
        if current_duration > max_duration and current_segment['texts']:
            duration = current_segment['last_end'] - current_segment['start']
            if duration >= min_duration:
                segments.append({
                    'start': current_segment['start'],
                    'duration': round(duration, 3),
                    'text': ' '.join(current_segment['texts'])
                })
            current_segment = {
                'start': entry_start,
                'texts': [entry_text],
                'last_end': entry_end
            }
        else:
            # Add to current segment
            if entry_text:
                current_segment['texts'].append(entry_text)
            current_segment['last_end'] = max(current_segment['last_end'], entry_end)
            
            # If we've reached target duration, save and start new
            current_duration = current_segment['last_end'] - current_segment['start']
            if current_duration >= target_duration:
                segments.append({
                    'start': current_segment['start'],
                    'duration': round(current_duration, 3),
                    'text': ' '.join(current_segment['texts'])
                })
                current_segment = {
                    'start': entry_end,
                    'texts': [],
                    'last_end': entry_end
                }
    
    # Don't forget the last segment
    if current_segment['texts']:
        duration = current_segment['last_end'] - current_segment['start']
        if duration >= min_duration:
            segments.append({
                'start': current_segment['start'],
                'duration': round(duration, 3),
                'text': ' '.join(current_segment['texts'])
            })
    
    print(f"   📊 Created {len(segments)} fixed-duration segments from {len(transcript_data)} entries")
    
    return segments


def export_to_stt_jsonl(transcript_data, filename, video_id, language_info):
    """
    Export transcript to JSON Lines format for STT fine-tuning.
    
    Each line contains:
    - audio_filepath: placeholder path for the audio segment
    - text: the transcription text
    - duration: duration in seconds
    - start_time: start time in seconds
    - end_time: end time in seconds
    
    Compatible with: Whisper, NeMo, wav2vec2, HuggingFace datasets
    """
    with open(filename, 'w', encoding='utf-8') as f:
        for i, entry in enumerate(transcript_data):
            start = entry['start']
            end = start + entry['duration']
            
            record = {
                "audio_filepath": f"{video_id}_segment_{i:05d}.wav",
                "text": entry['text'].strip(),
                "duration": round(entry['duration'], 3),
                "start_time": round(start, 3),
                "end_time": round(end, 3),
                "video_id": video_id,
                "language": language_info['code'],
                "segment_id": i
            }
            f.write(json.dumps(record, ensure_ascii=False) + '\n')
    
    print(f"✅ Saved STT manifest to {filename}")


def export_to_stt_csv(transcript_data, filename, video_id, language_info):
    """
    Export transcript to CSV format optimized for STT fine-tuning.
    
    Columns:
    - segment_id: unique identifier for the segment
    - audio_filepath: placeholder path for audio segment
    - text: transcription text (normalized)
    - start_time: start time in seconds (float)
    - end_time: end time in seconds (float)  
    - duration: duration in seconds (float)
    - video_id: source video ID
    - language: language code
    """
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            'segment_id', 'audio_filepath', 'text', 
            'start_time', 'end_time', 'duration',
            'video_id', 'language'
        ])
        
        for i, entry in enumerate(transcript_data):
            start = entry['start']
            end = start + entry['duration']
            
            writer.writerow([
                i,
                f"{video_id}_segment_{i:05d}.wav",
                entry['text'].strip(),
                round(start, 3),
                round(end, 3),
                round(entry['duration'], 3),
                video_id,
                language_info['code']
            ])
    
    print(f"✅ Saved STT CSV to {filename}")


def export_to_huggingface_dataset(transcript_data, filename, video_id, language_info):
    """
    Export transcript to HuggingFace datasets compatible JSON format.
    
    Creates a JSON file that can be loaded with:
    datasets.load_dataset('json', data_files='filename.json')
    """
    records = []
    for i, entry in enumerate(transcript_data):
        start = entry['start']
        end = start + entry['duration']
        
        records.append({
            "id": f"{video_id}_{i:05d}",
            "audio": {
                "path": f"{video_id}_segment_{i:05d}.wav",
                "sampling_rate": 16000  # Standard for STT models
            },
            "sentence": entry['text'].strip(),
            "start": round(start, 3),
            "end": round(end, 3),
            "duration": round(entry['duration'], 3),
            "language": language_info['code']
        })
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    
    print(f"✅ Saved HuggingFace dataset to {filename}")


def export_stt_formats(transcript_data, video_id, language_info, output_dir=".", merge_segments=True):
    """Export transcript to all STT fine-tuning formats.
    
    Args:
        transcript_data: Raw transcript data from YouTube
        video_id: YouTube video ID
        language_info: Language information dict
        output_dir: Output directory
        merge_segments: Whether to fix overlapping segments (recommended for STT)
    """
    os.makedirs(output_dir, exist_ok=True)
    
    base_filename = f"{video_id}_{language_info['code']}_stt"
    
    # Fix overlapping segments for clean STT training data
    if merge_segments:
        print("   🔄 Fixing overlapping segments for clean STT data...")
        # First fix overlaps (trim segments to not overlap)
        processed_data = fix_overlapping_segments(transcript_data)
        # Optionally merge very short segments (< 2 seconds) into longer ones
        processed_data = merge_short_segments(processed_data, min_duration=1.5, max_duration=10.0)
    else:
        processed_data = transcript_data
    
    # Export to all STT formats
    export_to_stt_jsonl(
        processed_data, 
        os.path.join(output_dir, f"{base_filename}_manifest.jsonl"),
        video_id,
        language_info
    )
    export_to_stt_csv(
        processed_data,
        os.path.join(output_dir, f"{base_filename}_manifest.csv"),
        video_id,
        language_info
    )
    export_to_huggingface_dataset(
        processed_data,
        os.path.join(output_dir, f"{base_filename}_hf_dataset.json"),
        video_id,
        language_info
    )
    
    # Also create a summary file
    summary = {
        "video_id": video_id,
        "language": language_info['language'],
        "language_code": language_info['code'],
        "transcript_type": language_info['type'],
        "original_segments": len(transcript_data),
        "merged_segments": len(processed_data),
        "total_segments": len(processed_data),
        "total_duration": round(sum(e['duration'] for e in processed_data), 2),
        "files_generated": [
            f"{base_filename}_manifest.jsonl",
            f"{base_filename}_manifest.csv",
            f"{base_filename}_hf_dataset.json"
        ]
    }
    
    summary_file = os.path.join(output_dir, f"{base_filename}_summary.json")
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    
    print(f"✅ Saved summary to {summary_file}")
    print(f"\n📁 All STT files saved to: {output_dir}")
    print(f"   Total segments: {len(processed_data)}")
    print(f"   Total duration: {summary['total_duration']:.2f} seconds")
    
    # Return processed data for audio segmentation
    return processed_data


def check_dependencies():
    """Check if yt-dlp and ffmpeg are installed."""
    dependencies = {
        'yt-dlp': shutil.which('yt-dlp'),
        'ffmpeg': shutil.which('ffmpeg')
    }
    
    missing = [name for name, path in dependencies.items() if path is None]
    
    if missing:
        print(f"❌ Missing dependencies: {', '.join(missing)}")
        print("\nInstall them with:")
        if 'yt-dlp' in missing:
            print("  pip install yt-dlp")
        if 'ffmpeg' in missing:
            print("  Windows: winget install ffmpeg")
            print("  Mac: brew install ffmpeg")
            print("  Linux: sudo apt install ffmpeg")
        return False
    
    return True


def download_youtube_audio(video_id, output_dir=".", sample_rate=16000):
    """
    Download audio from YouTube using yt-dlp.
    
    Args:
        video_id: YouTube video ID
        output_dir: Directory to save the audio file
        sample_rate: Target sample rate (default 16000 for STT models)
    
    Returns:
        Path to the downloaded audio file, or None if failed
    """
    os.makedirs(output_dir, exist_ok=True)
    
    output_file = os.path.join(output_dir, f"{video_id}_full_audio.wav")
    
    # If file already exists, skip download
    if os.path.exists(output_file):
        print(f"⏭️ Audio file already exists: {output_file}")
        return output_file
    
    print(f"📥 Downloading audio for video: {video_id}")
    
    # yt-dlp command to download and convert to WAV
    # Using ffmpeg post-processor to convert to mono WAV at specified sample rate
    cmd = [
        'yt-dlp',
        '-x',  # Extract audio
        '--audio-format', 'wav',
        '--audio-quality', '0',  # Best quality
        '--postprocessor-args', f'ffmpeg:-ar {sample_rate} -ac 1',  # Resample to mono
        '-o', output_file,
        f'https://www.youtube.com/watch?v={video_id}'
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        
        if result.returncode != 0:
            print(f"❌ Error downloading audio: {result.stderr}")
            return None
        
        # yt-dlp might add extension, check for the file
        if not os.path.exists(output_file):
            # Try to find the downloaded file
            for ext in ['.wav', '.wav.wav']:
                potential_file = output_file.replace('.wav', '') + ext
                if os.path.exists(potential_file):
                    if potential_file != output_file:
                        os.rename(potential_file, output_file)
                    break
        
        if os.path.exists(output_file):
            print(f"✅ Audio downloaded: {output_file}")
            return output_file
        else:
            print(f"❌ Audio file not found after download")
            return None
            
    except Exception as e:
        print(f"❌ Error downloading audio: {e}")
        return None


def segment_audio(audio_file, transcript_data, video_id, output_dir=".", sample_rate=16000):
    """
    Segment audio file into clips based on transcript timestamps using ffmpeg.
    
    Args:
        audio_file: Path to the full audio file
        transcript_data: List of transcript entries with start/duration
        video_id: Video ID for naming segments
        output_dir: Directory to save audio segments
        sample_rate: Sample rate for output files
    
    Returns:
        List of created segment file paths
    """
    segments_dir = os.path.join(output_dir, f"{video_id}_segments")
    os.makedirs(segments_dir, exist_ok=True)
    
    print(f"\n✂️ Segmenting audio into {len(transcript_data)} clips...")
    
    segment_files = []
    failed_segments = []
    
    for i, entry in enumerate(transcript_data):
        start_time = entry['start']
        duration = entry['duration']
        
        segment_filename = f"{video_id}_segment_{i:05d}.wav"
        segment_path = os.path.join(segments_dir, segment_filename)
        
        # Skip if segment already exists
        if os.path.exists(segment_path):
            segment_files.append(segment_path)
            continue
        
        # ffmpeg command to extract segment
        cmd = [
            'ffmpeg',
            '-y',  # Overwrite output file
            '-i', audio_file,
            '-ss', str(start_time),  # Start time
            '-t', str(duration),  # Duration
            '-ar', str(sample_rate),  # Sample rate
            '-ac', '1',  # Mono
            '-acodec', 'pcm_s16le',  # 16-bit PCM
            segment_path
        ]
        
        try:
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                encoding='utf-8', 
                errors='replace'
            )
            
            if result.returncode == 0 and os.path.exists(segment_path):
                segment_files.append(segment_path)
            else:
                failed_segments.append(i)
                
        except Exception as e:
            failed_segments.append(i)
        
        # Progress indicator
        if (i + 1) % 50 == 0 or (i + 1) == len(transcript_data):
            print(f"   Processed {i + 1}/{len(transcript_data)} segments...")
    
    print(f"✅ Created {len(segment_files)} audio segments in: {segments_dir}")
    
    if failed_segments:
        print(f"⚠️ Failed to create {len(failed_segments)} segments: {failed_segments[:10]}{'...' if len(failed_segments) > 10 else ''}")
    
    return segment_files, segments_dir


def update_manifest_paths(manifest_file, segments_dir):
    """
    Update the manifest file with actual audio file paths.
    
    Args:
        manifest_file: Path to the JSONL manifest file
        segments_dir: Directory containing the audio segments
    """
    if not os.path.exists(manifest_file):
        return
    
    # Read existing manifest
    records = []
    with open(manifest_file, 'r', encoding='utf-8') as f:
        for line in f:
            records.append(json.loads(line))
    
    # Update paths
    for record in records:
        filename = record['audio_filepath']
        record['audio_filepath'] = os.path.join(segments_dir, filename)
    
    # Write updated manifest
    updated_manifest = manifest_file.replace('.jsonl', '_with_paths.jsonl')
    with open(updated_manifest, 'w', encoding='utf-8') as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')
    
    print(f"✅ Updated manifest with full paths: {updated_manifest}")
    return updated_manifest


def download_and_segment_audio(video_id, transcript_data, language_info, output_dir=".", sample_rate=16000):
    """
    Complete pipeline to download YouTube audio and segment it for STT training.
    
    Args:
        video_id: YouTube video ID
        transcript_data: List of transcript entries
        language_info: Language information dict
        output_dir: Output directory
        sample_rate: Target sample rate (default 16000 Hz for STT)
    
    Returns:
        Tuple of (segment_files, segments_dir) or (None, None) if failed
    """
    # Check dependencies
    if not check_dependencies():
        return None, None
    
    print("\n" + "=" * 60)
    print("🎵 AUDIO DOWNLOAD AND SEGMENTATION")
    print("=" * 60)
    
    # Download full audio
    audio_file = download_youtube_audio(video_id, output_dir, sample_rate)
    
    if audio_file is None:
        return None, None
    
    # Segment audio
    segment_files, segments_dir = segment_audio(
        audio_file, 
        transcript_data, 
        video_id, 
        output_dir, 
        sample_rate
    )
    
    # Update manifest with full paths
    base_filename = f"{video_id}_{language_info['code']}_stt"
    manifest_file = os.path.join(output_dir, f"{base_filename}_manifest.jsonl")
    update_manifest_paths(manifest_file, segments_dir)
    
    print("\n" + "=" * 60)
    print("✅ AUDIO PROCESSING COMPLETE")
    print("=" * 60)
    print(f"   Full audio: {audio_file}")
    print(f"   Segments directory: {segments_dir}")
    print(f"   Total segments: {len(segment_files)}")
    print(f"   Sample rate: {sample_rate} Hz (mono)")
    
    return segment_files, segments_dir


def export_transcript(transcript_data, formatted_transcript, video_id, language_info, output_dir=".", stt_format=False):
    """Export transcript to all formats.
    
    Returns:
        processed_stt_data: Merged/processed transcript data for STT (if stt_format=True), else None
    """
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    base_filename = f"{video_id}_{language_info['code']}"
    
    # Export to all formats
    export_to_txt(formatted_transcript, os.path.join(output_dir, f"{base_filename}.txt"), language_info)
    export_to_csv(formatted_transcript, os.path.join(output_dir, f"{base_filename}.csv"), language_info)
    export_to_srt(transcript_data, os.path.join(output_dir, f"{base_filename}.srt"))
    
    processed_stt_data = None
    
    # Export STT fine-tuning formats if requested
    if stt_format:
        print("\n🤖 Generating STT fine-tuning formats...")
        processed_stt_data = export_stt_formats(transcript_data, video_id, language_info, output_dir)
    
    print(f"\n📁 All files saved to: {output_dir}")
    
    return processed_stt_data


def download_youtube_transcript(url, output_dir="transcripts", display_preview=True, export_files=True, stt_format=False):
    """
    Main function to download YouTube transcript with Arabic priority.
    
    Args:
        url: YouTube video URL or video ID
        output_dir: Directory to save exported files
        display_preview: Whether to display a preview of the transcript
        export_files: Whether to export transcript to files
        stt_format: Whether to export STT fine-tuning formats
    
    Returns:
        tuple: (formatted_transcript, language_info, video_id, transcript_data, processed_stt_data)
    """
    # Extract video ID
    video_id = extract_video_id(url)
    if not video_id:
        print("❌ Invalid YouTube URL or video ID")
        return None, None, None, None, None
    
    print(f"🎬 Video ID: {video_id}")
    print("-" * 50)
    
    # Get available transcripts
    transcript_list, available_transcripts = get_available_transcripts(video_id)
    
    if transcript_list is None:
        return None, None, None, None, None
    
    # Display available transcripts
    display_available_transcripts(available_transcripts)
    
    # Get Arabic transcript (or fallback)
    print("\n🔍 Searching for Arabic transcript...")
    transcript_data, language_info = get_arabic_transcript(video_id, transcript_list)
    
    if transcript_data is None:
        print("❌ No transcript available for this video")
        return None, None, None, None, None
    
    # Format transcript
    formatted_transcript = format_transcript(transcript_data, language_info)
    
    # Display preview
    if display_preview:
        display_transcript(formatted_transcript, language_info)
    
    # Export to files
    processed_stt_data = None
    if export_files:
        print("\n📤 Exporting transcript...")
        processed_stt_data = export_transcript(transcript_data, formatted_transcript, video_id, language_info, output_dir, stt_format)
    
    return formatted_transcript, language_info, video_id, transcript_data, processed_stt_data


def get_full_text(transcript):
    """Get the full transcript as plain text (without timestamps)."""
    if transcript:
        return "\n".join([entry['text'] for entry in transcript])
    return ""


def batch_download(video_urls, output_dir="transcripts", display_preview=False, stt_format=False):
    """Download transcripts from multiple videos at once."""
    results = []
    for url in video_urls:
        print(f"\n{'='*60}")
        print(f"Processing: {url}")
        print("=" * 60)
        transcript, lang_info, video_id, _, _ = download_youtube_transcript(
            url, 
            output_dir=output_dir, 
            display_preview=display_preview,
            stt_format=stt_format
        )
        results.append((url, transcript, lang_info, video_id))
    return results


def main():
    """Main entry point for command-line usage."""
    parser = argparse.ArgumentParser(
        description="Download YouTube transcripts with Arabic priority.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python youtube_transcript_downloader.py "https://www.youtube.com/watch?v=ZTxe10wR9i8"
    python youtube_transcript_downloader.py ZTxe10wR9i8 --output-dir my_transcripts
    python youtube_transcript_downloader.py "https://youtu.be/ZTxe10wR9i8" --no-preview
    python youtube_transcript_downloader.py ZTxe10wR9i8 --stt-format  # Generate STT fine-tuning data
    python youtube_transcript_downloader.py ZTxe10wR9i8 --stt-format --download-audio  # Full STT dataset with audio
        """
    )
    
    parser.add_argument(
        "url",
        help="YouTube video URL or video ID"
    )
    parser.add_argument(
        "--output-dir", "-o",
        default="transcripts",
        help="Directory to save exported files (default: transcripts)"
    )
    parser.add_argument(
        "--no-preview",
        action="store_true",
        help="Skip displaying transcript preview"
    )
    parser.add_argument(
        "--no-export",
        action="store_true",
        help="Skip exporting transcript to files"
    )
    parser.add_argument(
        "--full-text",
        action="store_true",
        help="Print the full transcript text (without timestamps)"
    )
    parser.add_argument(
        "--stt-format",
        action="store_true",
        help="Export STT fine-tuning formats (JSONL manifest, CSV, HuggingFace dataset)"
    )
    parser.add_argument(
        "--download-audio",
        action="store_true",
        help="Download and segment audio for STT training (requires yt-dlp and ffmpeg)"
    )
    parser.add_argument(
        "--sample-rate",
        type=int,
        default=16000,
        help="Audio sample rate in Hz (default: 16000, standard for STT models)"
    )
    
    args = parser.parse_args()
    
    # Download transcript
    transcript, lang_info, video_id, transcript_data, processed_stt_data = download_youtube_transcript(
        url=args.url,
        output_dir=args.output_dir,
        display_preview=not args.no_preview,
        export_files=not args.no_export,
        stt_format=args.stt_format
    )
    
    # Download and segment audio if requested
    if args.download_audio and transcript and video_id:
        # Use processed (merged) STT data if available, otherwise use raw transcript data
        audio_transcript_data = processed_stt_data if processed_stt_data else transcript_data
        
        if audio_transcript_data:
            download_and_segment_audio(
                video_id,
                audio_transcript_data,
                lang_info,
                args.output_dir,
                args.sample_rate
            )
    
    # Print full text if requested
    if args.full_text and transcript:
        full_text = get_full_text(transcript)
        print("\n📝 Full Transcript Text:")
        print("-" * 50)
        print(full_text)


if __name__ == "__main__":
    main()
