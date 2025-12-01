# YouTube Transcript Downloader

A Python script to download YouTube video transcripts with timestamps. Supports exporting to multiple formats and generating datasets for Speech-to-Text (STT) model fine-tuning.

## Features

- 🌍 **Multi-language support** with Arabic priority
- 📝 **Multiple export formats**: TXT, CSV, SRT
- 🤖 **STT fine-tuning datasets**: JSONL, CSV manifest, HuggingFace format
- 🎵 **Audio download & segmentation**: Creates matched audio-text pairs
- 🔗 **Flexible URL input**: Supports various YouTube URL formats

## Installation

```bash
pip install -r requirements.txt
```

**Note:** For audio features, install FFmpeg:
- Windows: `winget install ffmpeg`
- Mac: `brew install ffmpeg`
- Linux: `sudo apt install ffmpeg`

## Usage

### Basic Usage

```bash
# Download transcript (TXT, CSV, SRT)
python youtube_transcript_downloader.py "https://www.youtube.com/watch?v=VIDEO_ID"

# Or just use the video ID
python youtube_transcript_downloader.py VIDEO_ID
```

### STT Fine-tuning Dataset

```bash
# Generate STT training data (manifests only)
python youtube_transcript_downloader.py VIDEO_ID --stt-format

# Generate complete STT dataset with audio segments
python youtube_transcript_downloader.py VIDEO_ID --stt-format --download-audio
```

### Options

| Option | Description |
|--------|-------------|
| `--output-dir`, `-o` | Output directory (default: `transcripts`) |
| `--no-preview` | Skip transcript preview |
| `--no-export` | Don't save files, just display |
| `--full-text` | Print full transcript text |
| `--stt-format` | Export STT fine-tuning formats |
| `--download-audio` | Download and segment audio |
| `--sample-rate` | Audio sample rate in Hz (default: 16000) |

## Output Files

### Standard Export
- `VIDEO_ID_LANG.txt` - Transcript with timestamps
- `VIDEO_ID_LANG.csv` - CSV format
- `VIDEO_ID_LANG.srt` - Subtitle format

### STT Format (`--stt-format`)
- `*_stt_manifest.jsonl` - JSONL manifest (Whisper, NeMo compatible)
- `*_stt_manifest.csv` - CSV manifest
- `*_stt_hf_dataset.json` - HuggingFace datasets format
- `*_stt_summary.json` - Dataset summary

### With Audio (`--download-audio`)
- `VIDEO_ID_full_audio.wav` - Full audio (16kHz mono)
- `VIDEO_ID_segments/` - Segmented audio clips
- `*_manifest_with_paths.jsonl` - Manifest with full audio paths

## Examples

```bash
# Arabic video with STT dataset
python youtube_transcript_downloader.py ZTxe10wR9i8 --stt-format --download-audio -o arabic_dataset

# English video, custom sample rate
python youtube_transcript_downloader.py LSP2yGhZmzU --stt-format --download-audio --sample-rate 22050 -o english_dataset

# Quick preview without saving
python youtube_transcript_downloader.py VIDEO_ID --no-export
```

## Requirements

- Python 3.8+
- youtube-transcript-api
- yt-dlp (for audio download)
- FFmpeg (for audio segmentation)
