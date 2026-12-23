# MuYu 幕语

[简体中文](README.md) · English · [Contributing in Chinese](CONTRIBUTING.md)

MuYu is a single-user subtitle editor that opens in your browser and runs on your computer. Import a subtitle track or transcribe a recording, adjust the timing, and export the original text, a translation, or both. The interface is in Simplified Chinese.

**Editing works offline.** Local transcription requires a speech model. Only the optional OpenAI translation and proofreading features need an API key.

## Start the editor

**Windows portable build.** Extract the entire archive to a writable folder. Run `MuYu.exe` and keep its companion files together. If you are using the source package, follow the next section instead.

**From source.** Open a terminal in the folder containing `app.py`. Use Python 3.10 or later. The editor uses the Python standard library and plain browser assets. You can skip pip and npm.

```sh
python app.py
```

Keep the process running while you edit. If a browser tab does not open, paste the printed address into a current browser on the same computer. To choose a port and open the browser manually, run `python app.py --no-browser --port 8765` and visit `http://127.0.0.1:8765/`. Save your work before stopping the process with Ctrl+C.

## Try a round trip

For a quick test, play the 24-second **山海之间** sample and switch between **原文**, **双语**, and **译文**. At 00:06, the third cue should read “风从山谷吹向海面。” The [sample project](samples/demo.json) contains eight paired lines for the [sample clip](samples/demo.mp4).

1. Select **导入音视频** to preview your media, then **导入字幕** to load SRT, WebVTT, ASS, SSA, or a JSON project. You can also edit subtitle files on their own.
2. Edit a cue, add a translation, and run **字幕检查** to check for overlaps. Choose **保存项目** to save a JSON copy before running automatic timing repair.
3. Review the result. Repair sorts cues and adjusts invalid intervals and overlaps. Readability warnings such as short durations and long lines still need editorial judgment.
4. Choose **导出字幕** and select **双语** for stacked subtitles, or **原文** for the original track. **译文** uses the translation where available and falls back to the original for missing translations.
5. Reopen the JSON project to keep editing the two languages separately. Keep the media file alongside it and select it again for playback.

| Output | Good for | What to expect |
| --- | --- | --- |
| SRT | Video players and editors | Millisecond timing |
| WebVTT | Web video | Plain text cues with millisecond timing |
| ASS | Players that support ASS | A new default style and centisecond timing |
| TXT | Copyediting and scripts | Text only |
| JSON project | Returning to MuYu | Separate original and translation fields plus timing |

Keep a copy of any styled source file. MuYu edits text and timing. It drops imported positioning, styling, and speaker metadata. A bilingual SRT or VTT combines both languages into the same cue.

## Optional local media tools

- **Speech recognition.** Place the [whisper.cpp](https://github.com/ggml-org/whisper.cpp) command-line program, its matching runtime libraries, and a [multilingual GGML model](https://huggingface.co/ggerganov/whisper.cpp) together under `tools/whisper/` beside `app.py` or `MuYu.exe`. If the portable build already contains them, you can skip the download. Set `MUYU_WHISPER_DIR` before starting MuYu to point to an existing installation. See [Whisper setup in Chinese](docs/whisper.md).
- **Media conversion.** Install [FFmpeg](https://ffmpeg.org/download.html) on your system, make `ffmpeg` available on `PATH`, then restart MuYu. Without FFmpeg, small files your browser can decode can be converted to WAV locally for transcription. Browser playback depends on codec support.
- **Embedded text.** FFmpeg can extract the first subtitle stream if it contains compatible text. Picture subtitles and text burned into the video need a different workflow. Speech recognition can recover spoken dialogue, but it cannot read on-screen text.

A typical Windows source setup has these files. Keep the matching DLLs together with the executable.

```text
app.py
tools/
  whisper/
    whisper-cli.exe
    whisper.dll
    ggml*.dll
    ggml-base-q5_1.bin
```

The smaller `ggml-tiny-q5_1.bin` is another option. If both are present, MuYu uses the base model. Select **语音识别** to transcribe a recording. Check names, numbers, and cue boundaries against the audio before publishing.

## Privacy and cloud features

MuYu listens on `127.0.0.1` for one local user. Keep it on the loopback interface. Local transcription and track extraction use temporary files. Exported projects and subtitle files contain readable text, so store them accordingly.

When you choose cloud translation or proofreading, review the consent prompt. MuYu sends the original subtitle strings in batches to the OpenAI Responses API, plus the target language for translation. It does not send the media, your existing translations, or the cue times to the model. The default model is [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna). The client requests `store: false`. [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data) explain retention for abuse monitoring and other service operations.

Use your own API key and only send material you may share. [API billing is separate from a ChatGPT subscription](https://developers.openai.com/api/docs/quickstart). If a later batch fails, the editor keeps your input intact, though earlier requests may still incur charges. Check the original and translated text together after proofreading.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| The browser shows an expired session | Reopen the latest local address from the current process. Save any unsaved edits first if possible. |
| Text is garbled after import | Save a copy as UTF-8 and import that copy. |
| Processing fails on a large file | The local server accepts media requests up to 2 GiB, other requests up to 32 MiB, and at most 20,000 cues. Browser decoding can require much more memory. Try a shorter clip. |
| A timed export fails | Check for negative times or end times at or before the start. Review the timing repair before exporting again. |

## Development

Run the test suite from the source root with `python -m unittest discover -s tests -v`. The language tests simulate API responses and use no real credentials. See [CONTRIBUTING.md](CONTRIBUTING.md) for the cue format, local interfaces, and suggested regression checks.
