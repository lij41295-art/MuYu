# 幕语 MuYu

[English](README.en.md) · [离线语音识别配置](docs/whisper.md) · [参与开发](CONTRIBUTING.md)

幕语是中文界面的本地字幕编辑器。把录音或视频转成带时间的字幕，用播放器逐条核对，最后导出原文、译文或双语字幕。也可以直接编辑已有的字幕文件，跳过语音识别。

## 图文使用手册

**[在线阅读 PDF](docs/MuYu-Guide-zh-CN.pdf)** · [离线网页版](docs/MuYu-Guide-zh-CN.html) · [下载练习素材 ZIP](https://github.com/lij41295-art/MuYu/raw/refs/heads/main/docs/MuYu-Practice.zip)

手册适用于 Windows 便携版 v0.1.0，共 13 页，包含 21 处界面截图。离线网页版请在文件页点击 **Download raw file**，保存后用浏览器打开，点击截图即可放大。

- **第一次使用**，从第 4 页开始，跟着《山海之间》修改第 3 条字幕并导出双语 SRT。
- **练习校时**，解压练习包，按第 9 页的步骤打开 `重叠练习.srt`，找出并修复半秒重叠。
- **继续上次的编辑**，参照第 12 页打开 `.muyu.json` 项目，再载入原音视频。

## Windows 快速开始

1. 将便携版 ZIP **全部解压**。双击 `MuYu.exe`，保留打开的命令行窗口。浏览器会打开一个只在本机可访问的地址。如果没有自动打开，将窗口里的 `http://127.0.0.1:端口/` 复制到 Chrome 或 Edge。
2. 首次进入会看到《山海之间》。这是一段无声演示，有 8 条可编辑的双语字幕。点击第 3 条会跳到第 6 秒。可以先修改一行，再点右上角的 **导出字幕** 试一下。
3. 点 **导入音视频**，选择有对白的文件。点左下方的 **语音识别**，根据录音选择语言，再点 **开始处理**。如果已有 SRT、VTT、ASS 或 SSA，直接点 **导入字幕** 即可。
4. 点行号跳转，直接修改时间、原文或译文。时间可写成 `00:03.500` 或 `01:02:03.500`。将播放指针放到一句话中间再点 **拆分**，也可以合并下一条或整体移动时间轴。
5. 点 **字幕检查** 查看提示。时间修复会排序、调整重叠和错误时长，可撤销。自动识别可能混淆同音字、中英文名称和数字，请对照原音确认。
6. 点 **导出字幕**，选择格式与语言。想保留可独立编辑的双语文本，点下方的 **保存项目**，下载 `.muyu.json`。下次通过 **导入字幕** 打开它，再选原媒体文件。
7. 关闭前保存。点左上角项目名旁的 **⋯ → 关闭本地工作台**。只关闭网页时，默认启动的服务在约 10 分钟没有活动后退出。

> 编辑内容在本次页面中处理。项目文件只包含名称、时间和字幕文字，不含原始音视频。导入另一段视频时，可继续使用当前字幕。要从头制作另一份字幕，请先保存，再从项目菜单新建空白项目。

## 输入与输出

| 操作 | 说明 |
| --- | --- |
| 载入字幕 | SRT、WebVTT、ASS、SSA，支持 UTF-8、UTF-16 与常见中文编码。读取时间和纯文本，原有特效、颜色、样式和位置会丢失。 |
| 语音识别 | Windows x64 便携版含 whisper.cpp、量化多语言 Base 模型与 Silero 人声检测。CPU 本地运行，无须提供密钥。 |
| 读取内嵌字幕 | 有 FFmpeg 时，可从语音识别窗口选择首个内嵌文字字幕轨。画面上已烧录的字或图片字幕无法直接读取。 |
| SRT / VTT / ASS | 包含时间码。ASS 使用默认样式，精度为百分之一秒。 |
| TXT | 导出文稿，无时间码。 |
| 双语 | 原文在上、译文在下。译文空缺时回退到原文。 |
| 项目文件 | 以 JSON 保存，可继续分别编辑原文和译文。 |

播放预览取决于浏览器解码能力，推荐 MP4（H.264 + AAC）、MP3 或 WAV。找到系统 PATH 中的 [FFmpeg](https://ffmpeg.org/download.html) 时，转录会使用它提取首条音轨，媒体文件上限 2 GiB。便携包不内置 FFmpeg。未找到时，浏览器尝试在本地把不超过 128 MiB 的受支持媒体转成 WAV，长录音建议使用 FFmpeg。单次请求字幕和项目上限 32 MiB，最多 20,000 条。若启动时出现 DLL 缺失，请参见[依赖排查](docs/whisper.md)。

## 本地处理与联网功能

- 编辑、规则检查、格式转换和语音转录在本机完成。浏览器向回环地址发送本地任务。音视频转录和提取字幕轨时会使用临时目录，任务完成后清理。不要把本地服务转发到公网。
- **AI 翻译**和**AI 校对**可选，需自备 OpenAI API 密钥，有独立的 API 用量费用。只有输入密钥、确认发送并开始处理后，才会将字幕原文分批发给 OpenAI。翻译还会发送目标语言。程序不会将音视频、时间码或原有译文发往 OpenAI。
- 每次请求单独提供密钥，幕语不把它保存到项目或配置文件。接口设置 `store: false`，服务端数据处理仍遵循 [OpenAI 数据控制说明](https://developers.openai.com/api/docs/guides/your-data)。请仅处理获准分享的文字。
- 翻译更新译文，校对更新原文。若中途出错，本地保留处理前的文本，服务方对已执行的请求仍可能计费。默认模型可在弹窗修改。发布前请检查译文、术语和时间轴。

## 从源码运行

源代码使用 Python 3.10 或更新版本的标准库，前端为原生 HTML、CSS 和 JavaScript，无需前端构建。进入含有 `app.py` 的目录。

```sh
python app.py
```

指定本机端口并手动打开浏览器可执行 `python app.py --no-browser --port 8765`，访问 `http://127.0.0.1:8765/`。若要运行离线识别，将便携版中的 `tools/whisper` 目录复制到源码根目录下的同一位置，或按[配置说明](docs/whisper.md)下载依赖。项目源码不重复包含二进制识别引擎和模型。

### 测试与打包

```sh
python -B -m unittest discover -s tests -v
node --check web/app.js
```

Node.js 仅用于可选的脚本语法检查。单元测试使用模拟的云端响应，不消耗真实 API 额度。Windows 打包需要 PyInstaller 和已经准备好的离线引擎。在源码根目录执行以下命令。

```powershell
python -m pip install pyinstaller
python -m PyInstaller --onedir --console --noupx --name MuYu --icon web/muyu.ico --add-data "web:web" --add-data "samples:samples" app.py
New-Item -ItemType Directory -Path "dist/MuYu/tools" -Force
Copy-Item -LiteralPath "tools/whisper" -Destination "dist/MuYu/tools/whisper" -Recurse
```

保留运行时、模型和其他随包软件的许可证，分发整个 `dist/MuYu` 目录。项目使用 [MIT 许可证](LICENSE)。第三方软件遵循各自的许可，详见[模型与运行库来源](docs/whisper.md)。

