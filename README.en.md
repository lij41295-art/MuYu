# MuYu 幕语

[简体中文](README.md) · English · [Contributing in Chinese](CONTRIBUTING.md)

MuYu creates bilingual videos. Import a video, choose where to read its subtitles, translate into a second language, and save an MP4. The editor opens in your browser with a Simplified Chinese interface. Editing, OCR, speech recognition and rendering run on your computer. Online translation requires your confirmation.

**[Download the portable Windows x64 build](https://github.com/lij41295-art/MuYu/releases/download/v0.3.0/MuYu-0.3.0-Windows-x64.zip)** · [Release notes](https://github.com/lij41295-art/MuYu/releases/tag/v0.3.0) · [Illustrated guide in Chinese](docs/MuYu-Guide-zh-CN.pdf)

![The sample film with English added below the original Chinese](docs/bilingual-preview.jpg)

## Create a bilingual video on Windows (v0.3.0)

**First-time video setup** — Extract the ZIP and double-click `Get-FFmpeg.cmd` beside `MuYu.exe`. Press **Y** to download [Gyan's FFmpeg 9.1 Essentials build](https://www.gyan.dev/ffmpeg/builds/) and verify the ZIP checksum before extracting FFmpeg and FFprobe. Restart MuYu after setup. Skip this step if both commands are already on PATH or if you only work with subtitle files.

1. Extract the complete portable package and run `MuYu.exe`. Leave the console open. If the browser does not open, copy the printed loopback address into Chrome or Edge.
2. Choose **导入视频** and select a video. You can also drop a video onto `MuYu.exe`. To load your own subtitle file, drag the video and one subtitle file into the editor together.
3. In **读取原字幕**, select a source from the table below. Check **原文已印在画面上，只添加译文** only if the original captions are already visible in the picture.
4. Set the source language (**原文语言**) and target language (**翻译成**). The default pair is Simplified Chinese to English. Review the text selection and privacy notice, check the consent box, and choose **开始翻译**.
5. Review names, numbers, and timing. Open **字幕位置** to preview the longest lines, adjust size and bottom spacing, and choose which language appears first. Select **导出双语视频**, click **生成 MP4**, and choose **保存 MP4** when rendering finishes. Wait for the download before closing MuYu. Your source video stays intact.
6. Use **保存项目** to save an editable `.muyu.json` file. Keep the original media alongside it. Drag both files back into the editor to resume.

| Source | Which option to use |
| --- | --- |
| Matching subtitle file | **同名字幕** finds files such as `film.srt` beside `film.mp4` when you open the video with the Windows picker or drop it onto the executable. |
| Embedded text | **视频字幕轨** lets you choose a text track by language or stream number. Bitmap tracks cannot be read as text. |
| Captions burned into the picture | Choose **识别画面字幕（OCR）** and set the upper and lower edges of the caption band, measured from the top of the frame. The defaults are 80% and 98%. This feature reads Chinese and requires Windows 10 or later with the Simplified Chinese OCR component. |
| Separate subtitles or a saved project | Select **另选字幕文件或幕语项目**. You can also open a subtitle file by itself with **导入字幕**. |
| Speech only | Use **从声音识别原文（备用）**. The wording and timing may differ from any existing captions. |

After reading a matching subtitle file or embedded track, MuYu opens the translation dialog. After OCR or transcription, correct the text and timing first, then click **联网翻译**. OCR can miss brief captions or mistake a sign for dialogue. Prefer a reliable timed file when one is available.

For captions already visible in the video, select **画面已有原文 · 只加译文** to avoid a duplicate original line. For a clean video, choose **同时添加原文和译文** to draw both lines. The MP4 permanently includes these captions. You can also export a separate subtitle file.

## Online translation

**LibreTranslate · adminForge** is the default. You can switch to **MyMemory** manually. Neither requires your own key or a local translation model. The menu offers Simplified Chinese, Traditional Chinese, English, Japanese, Korean, French, German, Spanish, Italian, Portuguese, Russian, Vietnamese, and Turkish. Available language pairs depend on the service.

- **仅未翻译的字幕** fills missing lines. If you stop or a request fails, completed cues stay in the editor. Save the project and use this option to resume later.
- **仅当前一条** replaces the selected translation.
- **全部字幕** updates existing translations. When changing the target language, first save the current project, then select all cues to avoid mixing languages.

Both services receive the selected source text and the language pair. Avoid sending sensitive material. MuYu never switches providers automatically.

- **MyMemory** receives one segment per request and allows [5,000 characters per day for anonymous use](https://mymemory.translated.net/doc/usagelimits.php), subject to provider limits. Its [terms](https://mymemory.translated.net/terms-and-conditions) describe long-term storage and possible sharing with partners.
- **LibreTranslate · adminForge** receives up to 12 segments per request. Rate limits may apply. Review its [terms](https://adminforge.de/nutzungsbestimmungen) and [privacy notice](https://adminforge.de/datenschutz).

The v0.3.0 [PDF guide](docs/MuYu-Guide-zh-CN.pdf), [offline HTML guide](docs/MuYu-Guide-zh-CN.html) and [practice files](docs/MuYu-Practice.zip) walk through the video workflow. See pages 5–6 for caption sources and OCR, pages 10–12 for translation and export, and page 13 for restoring a project.

## Try a round trip

For a quick test, play the 24-second **山海之间** sample and switch between **原文**, **双语**, and **译文**. At 00:06, the third cue should read “风从山谷吹向海面。” The [sample project](samples/demo.json) contains eight paired lines for the [sample clip](samples/demo.mp4).

1. Select **导入视频** to preview your media, then **导入字幕** to load SRT, WebVTT, ASS, SSA, or a JSON project. You can also edit subtitle files on their own.
2. Edit a cue, add a translation, and run **字幕检查** to check for overlaps. Choose **保存项目** to save a JSON copy before running automatic timing repair.
3. Review the result. Repair sorts cues and adjusts invalid intervals and overlaps. Readability warnings such as short durations and long lines still need editorial judgment.
4. Choose **导出字幕** and select **双语** for stacked subtitles, or **原文** for the original track. **译文** uses the translation where available and falls back to the original for missing translations.
5. Reopen the JSON project to keep editing the two languages separately. Keep the media file alongside it and select it again for playback.

| Output | Good for | What to expect |
| --- | --- | --- |
| MP4 | Sharing a finished video | Permanent captions, with audio retained when present |
| SRT | Video players and editors | Millisecond timing |
| WebVTT | Web video | Plain text cues with millisecond timing |
| ASS | Players that support ASS | A new default style and centisecond timing |
| TXT | Copyediting and scripts | Text only |
| JSON project | Returning to MuYu | Separate text fields, timing, languages, and layout |

Keep a copy of any styled source file. MuYu edits text and timing. It drops imported positioning, styling, and speaker metadata. A bilingual SRT or VTT combines both languages into the same cue.

## Running from source

In the folder containing `app.py`, run `python app.py` with Python 3.10 or later. No JavaScript build is required. To choose a port manually, run `python app.py --no-browser --port 8765` and visit `http://127.0.0.1:8765/`. Save your work before stopping the process. The Windows x64 package includes the speech tools. Video processing tools are a separate download. Source users need to supply the tools for each feature they want to use.

- **Speech recognition.** Place the [whisper.cpp](https://github.com/ggml-org/whisper.cpp) command-line program, its matching runtime libraries, and a [multilingual GGML model](https://huggingface.co/ggerganov/whisper.cpp) together under `tools/whisper/` beside `app.py` or `MuYu.exe`. If the portable build already contains them, you can skip the download. Set `MUYU_WHISPER_DIR` before starting MuYu to point to an existing installation. See [Whisper setup in Chinese](docs/whisper.md).
- **Video processing.** Place [FFmpeg and FFprobe](https://ffmpeg.org/download.html) in `tools/ffmpeg/` on Windows or make both commands available on `PATH`. Use an FFmpeg build with libass and libx264. Browser playback depends on codec support.

A typical Windows source setup has these files. Keep the matching DLLs together with the executable.

```text
app.py
tools/
  ffmpeg/
    ffmpeg.exe
    ffprobe.exe
  whisper/
    whisper-cli.exe
    whisper.dll
    ggml*.dll
    ggml-base-q5_1.bin
```

The smaller `ggml-tiny-q5_1.bin` is another option. If both are present, MuYu uses the base model. Select **语音识别** to transcribe a recording. Check names, numbers, and cue boundaries against the audio before publishing.

## Privacy and cloud features

MuYu listens on `127.0.0.1` for one local user. Keep it on the loopback interface. Local uploads, transcription and rendered output can use temporary disk space. Download finished videos before closing the workspace. Exported projects and subtitle files contain readable text, so store them accordingly.

Review the consent prompt before sending text. MuYu keeps your media, file names, existing translations, and cue times on your computer.

To use a paid translation model, select **OpenAI** in **联网翻译**. This option and **AI 校对** send the original subtitle strings in batches to the OpenAI Responses API, plus the target language for translation. The default model is [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna). The client requests `store: false`. [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data) explain retention for abuse monitoring and other service operations.

OpenAI requires your own API key. Only send material you may share. [API billing is separate from a ChatGPT subscription](https://developers.openai.com/api/docs/quickstart). If a later OpenAI batch fails, the editor keeps your input intact, though earlier requests may still incur charges. Check the original and translated text together after proofreading.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| The browser shows an expired session | Reopen the latest local address from the current process. Save any unsaved edits first if possible. |
| Text is garbled after import | Save a copy as UTF-8 and import that copy. |
| Processing fails on a large file | Browser uploads are limited to 2 GiB per media file and 32 MiB per subtitle file or project, with up to 20,000 cues. For larger videos use the Windows picker. |
| A timed export fails | Check for negative times or end times at or before the start. Review the timing repair before exporting again. |

## Development

Run the test suite from the source root with `python -m unittest discover -s tests -v`. Run `node --test tests/test_online.js` for the translation queue. The language tests simulate API responses and use no real credentials. See [CONTRIBUTING.md](CONTRIBUTING.md) for the cue format, local interfaces, and suggested regression checks.
