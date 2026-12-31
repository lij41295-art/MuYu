# 为幕语贡献代码和文档

从一个能复现的问题开始。修复字幕格式、改进中文提示、补充测试和说明浏览器兼容性都很有帮助。

## 本地运行

使用 Python 3.10 或更高版本，在含有 `app.py` 的目录执行以下命令。编辑器和单元测试仅依赖标准库，无需安装 npm 包。

```sh
python -m unittest discover -s tests -v
node --check web/movie.js
node --test tests/test_online.js
python app.py
```

默认服务只监听本机的 `127.0.0.1`，端口由系统分配。调试时可运行 `python app.py --no-browser --port 8765`，再打开 `http://127.0.0.1:8765/`。关闭服务前先保存工程，然后在终端按 Ctrl+C。

测试本地识别时，请参阅 [Whisper 配置](docs/whisper.md)。源码运行视频功能时，请将 FFmpeg、FFprobe 放入 `tools/ffmpeg/` 或系统 `PATH`，并确认 FFmpeg 有 libass 和 libx264。Windows 画面识别需可用的简体中文 OCR 组件。纯字幕编辑不依赖这些媒体工具。可用 `python app.py "片段.mp4"` 检查启动时读入视频的流程。

## 协作流程

1. **说明问题。** 先查找已有反馈。描述版本、操作系统、浏览器、复现步骤、预期结果和实际结果。涉及转录时附上模型文件名、音频格式及是否启用 FFmpeg。
2. **缩小样例。** 构造两三条虚构字幕来演示问题。时间重叠、繁简字符、表情或特殊符号都可直接写进测试。使用最短的必要片段，避免提交原始录音。
3. **独立修改。** 从当前主分支创建工作分支，一次集中处理一个问题。修复缺陷时先添加能复现的测试，再修改实现。用户可见的流程如有变化，请同步更新 [中文说明](README.md) 和 [英文说明](README.en.md)。
4. **提交审阅。** 在拉取请求中说明原因、影响范围、测试命令和仍未验证的平台。界面改动可附已脱敏的前后截图。若尚未建立远程仓库，可先保留本地补丁与测试记录。

## 数据与接口约定

单条字幕以毫秒整数表示时间，区间包含起点，不包含终点。下面两条示例可用于检查时间重叠。

```json
[
  {"id": 1, "start": 0, "end": 1600, "text": "早上好", "translation": "Good morning"},
  {"id": 2, "start": 1400, "end": 3000, "text": "今天去哪里？", "translation": ""}
]
```

这是字幕列表 `cues`。保存的工程还含 `sourceLang`、`targetLang`、`layout` 等字段。旧工程缺少这些字段时仍可导入。服务端按行重新分配从 1 开始的 `id`，检查结果的 `index` 从 0 开始。修改顺序后需要重新检查，避免用旧索引标记新行。

| Python 接口 | 约定 |
| --- | --- |
| `muyu.subtitles.parse_subtitles(data, filename)` | 传入文件字节和文件名，返回字幕列表。保留可修复的时间异常。 |
| `muyu.subtitles.lint(cues)` | 返回含 `index`、`code` 和 `message` 的问题列表。 |
| `muyu.subtitles.fix_timing(cues)` | 返回调整后的副本，保持原文和译文。已有文字、重叠和嵌套区间都应纳入测试。 |
| `muyu.subtitles.render_subtitles(cues, fmt, mode)` | 返回字符串。格式为 `srt`、`vtt`、`ass`、`txt`，模式为 `original`、`translation`、`bilingual`。 |
| `muyu.transcribe.transcribe(media, ffmpeg, whisper_dir, language, progress)` | 在本机执行语音识别，返回字幕列表。 |
| `muyu.video.probe(path, ffprobe)` | 返回宽高、时长和可读文字轨。`index` 使用媒体流的绝对编号。 |
| `muyu.video.extract(path, ffmpeg, index)` | 只从已探测的文字轨提取原文和时间。 |
| `muyu.screenocr.scan(path, ffmpeg, info, options, progress, cancelled)` | 在 Windows 本机识别中文字幕。`top` 和 `bottom` 从画面顶部起算，单位为百分比。 |
| `muyu.video.render(path, ffmpeg, info, cues, options, output, progress, cancelled)` | 合成为 MP4。`burned` 模式只加译文，`both` 模式同时压入原文和译文。 |
| `muyu.language.process(cues, task, target, api_key, model, progress)` | 经用户同意后分批处理。翻译仅改 `translation`，校对仅改 `text`。进度回调接收 0 到 100 的整数。 |

`app.py` 负责本地服务和输入校验，`web/` 存放浏览器界面。内部 POST 请求使用当前会话的 `X-MuYu` 请求头。请保留主机、来源和会话检查。不要把这个单用户服务暴露到局域网或公网。

- `POST /parse` 接收原始文件字节，扩展名通过 `ext` 查询参数传递。
- `POST /project`、`/lint`、`/fix`、`/export` 读取包含 `cues` 的 JSON。导出还需指定 `format` 和 `mode`。
- `POST /online` 处理免密钥联网翻译，界面默认使用 LibreTranslate。示例请求为 `{"service":"libre","source":"zh","target":"en","texts":["早上好"],"consent":true}`，成功时返回 `{"translations":["Good morning"]}`。每段原文最多 500 个 UTF-8 字节。`mymemory` 每次只接收一段，`libre`（LibreTranslate · adminForge）每次最多 12 段。页面按原顺序更新译文，停止或出错时保留已完成的字幕。
- `POST /pick` 通过 Windows 文件选择框导入，`POST /attach?ext=mp4` 接收网页拖入的文件。浏览器使用服务端分配的随机媒体标识，不接受客户端指定的本机路径。
- `POST /read-track` 根据 `method` 选取同名文件 `sidecar`、文字轨 `track`、画面识别 `ocr` 或语音识别 `speech`。`POST /render` 用媒体 `id`、`cues` 和 `options` 导出。`position` 为 `below` 或 `above`，`size` 为字号占画面高度的百分比，`bottom` 为字幕块底边距画面底边的百分比。
- `POST /read-track`、`/render`、`/media` 和 `/ai` 返回任务编号。通过 `POST /job` 提交含 `id` 的 JSON 查询 `state` 和 `progress`。耗时任务一次只运行一个。收到 `done` 后再替换编辑内容，收到 `error` 时保留原有工作。
- `POST /cancel` 可请求停止画面识别或视频合成。视频完成后，使用 `GET /file/<download>` 下载临时 MP4。源视频预览使用 `GET /file/<id>`，支持字节范围读取。请勿在日志、截图或链接分享中暴露这些标识。

## 隐私与测试

- 不提交密钥、会话标识、个人录音、私有字幕、真实工程、构建产物或下载的模型。提交前检查改动清单，截图中也要遮盖姓名、目录路径和账号信息。
- 对字幕文本按不可信内容处理。界面使用纯文本渲染，调用外部程序时按参数列表传递。导出格式需测试实体、换行、反斜杠和花括号的转义。
- 翻译和校对须保留明确的发送确认，只向服务方传递必要字幕文本及语言信息。MyMemory 需提示[匿名用量限制](https://mymemory.translated.net/doc/usagelimits.php)及[长期保存与合作方共享风险](https://mymemory.translated.net/terms-and-conditions)。adminForge 可能限流，参见[使用条款](https://adminforge.de/nutzungsbestimmungen)和[隐私说明](https://adminforge.de/datenschutz)。不将字幕查询地址或密钥写入日志和错误提示，不在文件或工程中保存密钥。OpenAI 请求保留 `store: false`，并提醒用户参阅 [OpenAI 数据控制说明](https://developers.openai.com/api/docs/guides/your-data)。
- 自动化测试使用模拟响应，不读取本机凭据，不调用外部翻译服务。覆盖空行、漏行、顺序变化、拒绝响应、超时和后续批次失败。不要在错误后自动重新发送或切换到付费服务。
- 如发现可能泄露数据的问题，公开报告中只描述影响与版本。请通过项目维护者提供的私下渠道沟通敏感细节。

## 合并前的手动检查

- 试用 Windows 文件选择框、视频和字幕一起拖入、把视频拖到程序上的三种路径。检查同名字幕、内嵌多语言文字轨、只有画面字幕的视频和无字幕语音识别。
- 用模拟响应测试语种交换、切换线路和重新授权。确认切换语种后不会沿用前一次发送授权。
- 核对双语 MP4 的分辨率、音轨、时长与字幕位置。已有画面原文时只压译文，空白底片上应显示两种语言。取消不应覆盖原视频。

- 用上面的两条字幕验证重叠提示，修复后确认条数和文字不变。
- 将双语工程保存后重新打开，确认时间、原文、译文仍可分别编辑。检查译文缺失时的原文回退。
- 用虚构字幕和模拟响应检查 MyMemory 和 LibreTranslate 的三个范围。确认默认跳过已有译文，未同意时不发送，停止或达到额度后保留已完成的译文，撤销能恢复原值。核对原文和时间码未变。
- 分别导出 SRT、VTT、ASS 和 TXT。对比前两者的毫秒时间、ASS 的百分之一秒精度和 TXT 的纯文本输出。
- 涉及媒体时，分别验证缺少工具时的提示和具备工具时的短片转录。测试取消云端操作后是否仍能继续本地编辑。
