# 离线语音转录

Windows x64 便携版随附识别引擎和模型。完整解压后启动幕语，导入一段有对白的音视频，选择源语言或自动检测并开始转录。转录在本机 CPU 上运行，不需要 API 密钥。没有显示字幕时，先确认原视频能听到对白。转录不能读取画面中已烧录的文字。

## 从源码配置

1. 从 [whisper.cpp b5907 官方发布页](https://github.com/ggml-org/whisper.cpp/releases/tag/b5907) 下载 [Windows x64 CPU 压缩包](https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-x64.zip)。这个构建的命令行程序报告版本为 1.9.6。
2. 校验下载文件，将压缩包中 `Release` 目录下的 `whisper-cli.exe`、`whisper.dll` 和所有以 `ggml` 开头的 DLL 放入项目根目录下的 `tools/whisper/`。保留不同 CPU 的 DLL，程序会自行选择。
3. 下载 [多语言 Base Q5_1 模型](https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base-q5_1.bin) 和 [Silero VAD 6.2.0 人声检测模型](https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v6.2.0.bin)，校验后原名放入同一目录。人声检测模型可选，用于减少静音和纯音乐片段的误识别。
4. 重启幕语。已有其他模型目录时，可以在启动前设置环境变量 `MUYU_WHISPER_DIR`，指向包含上述文件的文件夹。其他系统需自行准备该系统的 `whisper-cli` 可执行文件和依赖库。

也可以仅下载 [多语言 Tiny Q5_1](https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny-q5_1.bin) 作为语音识别模型。Tiny 体积更小，中文准确率通常也更低。两个模型同时存在时，幕语优先使用 Base。请勿使用名称中含 `.en.` 的英语专用模型替代多语言模型。

## 核验下载文件

在 PowerShell 中进入下载目录，执行以下命令。将返回的 SHA-256 与下表逐项比对，不区分字母大小写。命令只读取文件。

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath whisper-bin-x64.zip, ggml-base-q5_1.bin, ggml-silero-v6.2.0.bin | Format-List
```

| 下载文件 | SHA-256 |
| --- | --- |
| whisper-bin-x64.zip | `ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b` |
| ggml-base-q5_1.bin | `422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898` |
| ggml-silero-v6.2.0.bin | `2aa269b785eeb53a82983a20501ddf7c1d9c48e33ab63a41391ac6c9f7fb6987` |
| ggml-tiny-q5_1.bin（备选） | `818710568da3ca15689e31a743197b520007872ff9576237bda97bd1b469c3d7` |

## 排查

- **程序缺少 DLL**。请完整解压，检查 `whisper.dll` 和 `ggml*.dll` 是否与命令行程序来自同一构建。若仍缺少 `VCOMP140.DLL`、`MSVCP140.dll` 或 `VCRUNTIME140.dll`，请安装微软提供的 [Visual C++ v14 x64 运行库](https://learn.microsoft.com/zh-cn/cpp/windows/latest-supported-vc-redist)。
- **媒体无法解码**。请安装 [FFmpeg](https://ffmpeg.org/download.html)，将其可执行文件所在目录加入 PATH 后重启应用。未安装 FFmpeg 时，可用浏览器解码其能读取的音频，或自行准备 16 kHz 单声道 PCM 16 位 WAV。
- **识别不准**。手动选择源语言。短句、静音、音乐、同音字、数字及中英文混读可能影响识别结果，请逐条校对人名、品牌、时间及断句。人声检测可能漏掉音量很低的对白，可在不含 VAD 模型的独立目录中重试。
- **临时空间不足**。每小时音频解码后约占 115 MB，另需为原媒体和识别结果预留空间。任务结束或发生可处理的错误后，程序会清理该任务的临时目录。

## 第三方许可

便携版在 `tools/whisper/` 中附带以下 MIT 许可证。重新分发相应组件时请保留其许可证和版权声明。

- [whisper.cpp 与 ggml](https://github.com/ggml-org/whisper.cpp/blob/b5907/LICENSE)，© 2023–2026 The ggml authors。
- [OpenAI Whisper](https://github.com/openai/whisper/blob/main/LICENSE)，© 2022 OpenAI。模型采用 [ggerganov/whisper.cpp](https://huggingface.co/ggerganov/whisper.cpp) 的 GGML 量化版本。
- [Silero VAD](https://github.com/snakers4/silero-vad/blob/master/LICENSE)，© 2020–至今 Silero Team。模型来自 [ggml-org/whisper-vad](https://huggingface.co/ggml-org/whisper-vad)。
