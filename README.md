# 幕语 MuYu

[English](README.en.md) · [离线语音识别配置](docs/whisper.md) · [参与开发](CONTRIBUTING.md)

幕语是中文界面的字幕编辑器。打开一段视频，读取原有字幕，选择要翻译成的语言，再预览并保存双语 MP4。视频、画面文字识别和合成都在本机处理，联网翻译需要你确认发送原文。

**[下载 Windows x64 便携版](https://github.com/lij41295-art/MuYu/releases/download/v0.3.0/MuYu-0.3.0-Windows-x64.zip)** · [v0.3.0 发布说明](https://github.com/lij41295-art/MuYu/releases/tag/v0.3.0) · [图文手册 PDF](docs/MuYu-Guide-zh-CN.pdf) · [练习包](https://github.com/lij41295-art/MuYu/raw/refs/heads/main/docs/MuYu-Practice.zip)

![《山海之间》示例，保留原有中文并在下方添加英文](docs/bilingual-preview.jpg)

## Windows 快速开始 · v0.3.0

**首次使用视频功能**　完整解压便携包。在 `MuYu.exe` 旁双击 `Get-FFmpeg.cmd`，按 **Y** 确认下载视频工具，完成后再打开幕语。已有可用的 FFmpeg 和 FFprobe，或只想编辑、翻译及导出字幕文件时，可跳过这一步。

<details>
<summary>下载失败，或希望自己配置视频工具</summary>

脚本从 [Gyan Windows 构建站](https://www.gyan.dev/ffmpeg/builds/)下载 [FFmpeg 9.1 Essentials ZIP](https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-9.1-essentials_build.zip)（约 114 MiB），核对 [SHA-256](https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-9.1-essentials_build.zip.sha256) 后只取两个程序。它不会修改系统 PATH。手动配置时，解压 ZIP，将 `bin` 中的 `ffmpeg.exe` 和 `ffprobe.exe` 放到幕语目录下的 `tools/ffmpeg/`，再重启幕语。若出现校验错误，请停止使用该下载文件。

</details>

1. **打开工作台。** 双击 `MuYu.exe`，保留命令行窗口。若浏览器没有自动打开，把窗口中以 `http://127.0.0.1` 开头的完整地址复制到 Chrome 或 Edge。
2. **导入视频。** 点右上角的 **导入视频**，或把一个视频拖到 `MuYu.exe` 上。若有同名字幕，例如 `片段.mp4` 和 `片段.srt`，请放在同一个文件夹中。也可以把视频和一份字幕一起拖进网页。
3. **读取原字幕。** 按下表选择字幕来源。先确认画面上是否已经印有原文。若已有原文，勾选 **原文已印在画面上，只添加译文**，以免重复显示。若画面里没有字，取消勾选。
4. **选择语言。** 进入 **联网翻译**，核对 **原文语言** 和 **翻译成**。默认是简体中文转英语。确认发送范围，勾选同意后点 **开始翻译**。对照视频检查译文、人名、数字和时间点。
5. **预览并保存。** 点 **字幕位置**，检查原文和译文的上下顺序、字号、距底边的距离。点 **导出双语视频**，核对预览后点 **生成 MP4**。完成后点 **保存 MP4**，等浏览器下载完成再关闭工作台。原视频会保留。
6. **留一份可编辑项目。** 点 **保存项目** 下载 `.muyu.json`。下次可用 **导入字幕** 打开项目，再选原视频，或把视频和项目一起拖入网页。退出时点项目名旁的 **⋯ → 关闭本地工作台**。

### 怎样选择字幕来源

| 视频中有什么 | 在「读取原字幕」里怎么选 |
| --- | --- |
| 旁边有同名 SRT、VTT、ASS 或 SSA | 选 **同名字幕**，核对文件名，点 **读取字幕**。 |
| 播放器中可以切换的文字字幕 | 选 **视频字幕轨**，核对语言和轨道编号，点 **读取字幕**。图片字幕轨不能直接作为文字轨提取。 |
| 字幕已经印在画面里 | 选 **识别画面字幕（OCR）**。按距离画面顶部的百分比设定区域，默认 80% 至 98%。把上下沿调到能完整框住字幕，再点 **开始识别**。需要 Windows 10 或更新版本的简体中文 OCR 语言组件。 |
| 字幕文件另有名称，或有上次保存的项目 | 选 **另选字幕文件或幕语项目**。仅处理字幕文件也可以直接点 **导入字幕**。 |
| 没有可读取的字幕，只有人声 | 选 **从声音识别原文（备用）**，按对白选择语言。识别结果和原字幕的断句、时间可能有差异。 |

同名字幕或文字轨读取后会进入翻译窗口。画面识别和语音识别完成后，请先核对文字与时间，再点 **联网翻译**。画面识别适合位置稳定、对比度高的中文字幕。短暂出现的文字、生僻字、装饰字体和画面中的招牌都可能影响结果。已有可靠字幕文件时优先使用文件。

**如何避免重影。** 如果暂停时在原视频里就能看见中文，请在导出时选择 **画面已有原文 · 只加译文**。这样只会叠加第二行，原字幕的字体和位置不变。原文与画面分开时，选 **同时添加原文和译文**。建议检查最长的一条译文，如有遮挡，可调小字号或把译文移到原文上方。

### 联网翻译与补译

默认使用 **LibreTranslate · adminForge**，也可手动选择 **MyMemory**。两项服务都无需填写密钥或安装本地翻译模型，支持的方向和可用额度由服务方决定。菜单提供 13 种选项，包括简体中文、繁体中文、英语、日语、韩语、法语、德语、西班牙语、意大利语、葡萄牙语、俄语、越南语和土耳其语。

- **仅未翻译的字幕** 会保留已有译文。遇到断网、限流或点击 **停止** 时，已完成的字幕会保留，可先保存项目，稍后继续补译。
- **仅当前一条** 用于修改某一句。先选中行号，再打开翻译窗口。
- **全部字幕** 会更新已有译文。把英文版改成日文版时，先保存英文项目，再选择日语和全部字幕，避免混入旧译文。

想先熟悉流程，可以直接导入[两条中文字幕示例](docs/联网翻译示例.srt)。翻译后用 **未翻译** 筛选检查空缺。幕语不会自动切换翻译服务。

**隐私提醒**　两项服务都需要接收所选字幕的原文和翻译方向。请勿发送敏感内容。

- **MyMemory** 每次接收一段。[匿名免费额度](https://mymemory.translated.net/doc/usagelimits.php)为每天 5,000 个字符，以服务方为准。根据[服务条款](https://mymemory.translated.net/terms-and-conditions)，服务方会长期保存提交的片段，且可能与合作方共享。
- **LibreTranslate · adminForge** 每批最多接收 12 段，繁忙时可能限流。请先查看[使用条款](https://adminforge.de/nutzungsbestimmungen)和[隐私说明](https://adminforge.de/datenschutz)。

## 图文使用手册

**[在线阅读 PDF](docs/MuYu-Guide-zh-CN.pdf)** · [离线网页版](docs/MuYu-Guide-zh-CN.html) · [下载练习素材 ZIP](https://github.com/lij41295-art/MuYu/raw/refs/heads/main/docs/MuYu-Practice.zip)

新版手册配合《山海之间》示例，讲解从读入原字幕到导出双语 MP4 的全过程。离线网页版请下载后用浏览器打开。

- **第一次使用**，按第 3 页完成一段双语 MP4。想先熟悉编辑器，可以从第 4 页的内置示例开始。
- **只有画面字幕**，按第 5–6 页选择字幕来源、框选中文，再核对识别结果。
- **翻译和导出**，第 10–12 页介绍选择语言、补译、调整两行字幕和导出视频或字幕文件。
- **继续编辑**，第 13 页介绍保存项目和关联原片。隐私与故障排查见第 14–15 页。

## 编辑、检查与导出

点行号即可跳转，起止时间可写成 `00:03.500` 或 `01:02:03.500`。将播放指针放到一句话中间，再点 **拆分**。也可以合并下一条或整体移动时间轴。点 **字幕检查** 查看提示。自动修复会排序、调整重叠和错误时长，可用 Ctrl+Z 撤销。

| 文件 | 用途 |
| --- | --- |
| 双语 MP4 | 直接播放，字幕固定在画面上。请先核对漏译的行，缺少译文时该行不会显示第二种语言。 |
| SRT、WebVTT、ASS | **导出字幕** 可选原文、译文或双语。双语文件的原文在上，译文在下。选择译文时，缺少译文的行会回退到原文。ASS 用默认样式，时间精度为百分之一秒。 |
| TXT | 无时间码的文字稿。 |
| `.muyu.json` | 保留原文、译文、时间、语言方向和字幕布局，便于后续编辑。请另存原视频。 |

导入字幕支持 UTF-8、UTF-16 与常见中文编码。幕语读取时间和纯文本，请保留原字幕文件中的特效、颜色、样式和位置。预览取决于浏览器解码能力，推荐 MP4（H.264 + AAC）、MP3 或 WAV。网页拖入的单个媒体文件上限为 2 GiB，较大视频请使用 Windows 的 **导入视频**。单次字幕或项目请求上限 32 MiB，最多 20,000 条。

## 本地处理与联网功能

- 编辑、字幕检查、语音和画面识别、视频合成都在本机完成。拖入的媒体和待下载的 MP4 会使用临时空间。请在关闭工作台前下载成品。不要把本地服务转发到公网。
- **联网翻译**和 **AI 校对**均需确认发送。幕语不会把音视频、文件名、时间码或已有译文发给翻译或校对服务。请仅处理获准分享的文字。
- 也可在 **联网翻译** 中改选 **OpenAI**。此选项和 **AI 校对** 均需自备 OpenAI API 密钥，API 用量单独计费。幕语将原文分批发给 OpenAI，翻译时还会发送目标语言。模型可在弹窗修改。
- 幕语不把密钥保存到项目或配置文件。OpenAI 请求设置 `store: false`，服务端数据处理仍遵循 [OpenAI 数据控制说明](https://developers.openai.com/api/docs/guides/your-data)。
- OpenAI 翻译更新译文，校对更新原文。若 OpenAI 任务中途出错，编辑器保留处理前的文本，已执行的请求仍可能计费。发布前请检查译文、术语和时间轴。

## 从源码运行

源代码使用 Python 3.10 或更新版本的标准库，前端为原生 HTML、CSS 和 JavaScript，无需前端构建。进入含有 `app.py` 的目录。

```sh
python app.py
```

指定本机端口并手动打开浏览器可执行 `python app.py --no-browser --port 8765`，访问 `http://127.0.0.1:8765/`。若要运行离线识别，将便携版中的 `tools/whisper` 目录复制到源码根目录下的同一位置，或按[配置说明](docs/whisper.md)下载依赖。GitHub 上的 Windows x64 便携版配有语音识别引擎和模型，视频工具通过 `Get-FFmpeg.cmd` 单独获取。源码不包含这些工具。若要读取视频轨道和导出 MP4，请把 [FFmpeg 与 FFprobe](https://ffmpeg.org/download.html) 加入系统 PATH，或将两个可执行文件放入 `tools/ffmpeg/`。请使用带 libass 和 libx264 的构建。若启动时出现 DLL 缺失，请参见[依赖排查](docs/whisper.md)。

### 测试与打包

```sh
python -B -m unittest discover -s tests -v
node --check web/app.js
node --check web/movie.js
node --test tests/test_online.js
```

Node.js 仅用于脚本检查和前端测试。单元测试使用模拟的云端响应，不消耗真实 API 额度。Windows 打包需要 PyInstaller 和已准备好的语音识别引擎及模型。在源码根目录执行以下命令。

```powershell
python -m pip install pyinstaller
python -m PyInstaller --onedir --console --noupx --name MuYu --icon web/muyu.ico --add-data "web:web" --add-data "samples:samples" app.py
New-Item -ItemType Directory -Path "dist/MuYu/tools" -Force
Copy-Item -LiteralPath "tools/whisper" -Destination "dist/MuYu/tools/whisper" -Recurse
Copy-Item -LiteralPath "Get-FFmpeg.cmd", "Get-FFmpeg.ps1", "README.md", "README.en.md", "LICENSE" -Destination "dist/MuYu"
Copy-Item -LiteralPath "docs" -Destination "dist/MuYu/docs" -Recurse
Copy-Item -LiteralPath "docs/quickstart.txt" -Destination "dist/MuYu/先读我.txt"
```

保留运行时、模型和其他随包软件的许可证，分发整个 `dist/MuYu` 目录。项目使用 [MIT 许可证](LICENSE)。第三方软件遵循各自的许可，详见[模型与运行库来源](docs/whisper.md)。

