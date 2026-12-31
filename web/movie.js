'use strict';

// Scripts share the editor state in app.js. Only a random handle is sent back for local files.
let activeClip = null, sourceLang = 'zh', targetLang = 'en', loadingMedia = false;
const layoutDefaults = (burned = false) => ({
    mode: burned ? 'burned' : 'both', position: 'below', size: 5.1, bottom: burned ? 3 : 5
});
let movieLayout = layoutDefaults();

function setLanguagePair(from, to) {
    const names = OnlineTranslation.languages;
    sourceLang = Object.hasOwn(names, from) ? from : 'zh';
    targetLang = Object.hasOwn(names, to) && to !== sourceLang ? to : sourceLang === 'en' ? 'zh' : 'en';
    $('langPair').textContent = names[sourceLang] + ' → ' + names[targetLang]
}

function clearMovie() {
    activeClip = null;
    movieLayout = layoutDefaults();
    setLanguagePair('zh', 'en');
    resetTranslationChoice()
}

function updateMovieControls() {
    $('readSource').hidden = !activeClip;
    $('layout').hidden = !activeClip?.video;
    $('langPair').hidden = !cues.length || sample;
    $('exportMovie').disabled = loadingMedia;
    $('openMedia').disabled = loadingMedia;
    $('openSubs').disabled = loadingMedia
}

function initMovie() {
    clearMovie();
    updateMovieControls();
    on('readSource', () => sourceDialog());
    on('layout', () => layoutDialog(false));
    on('exportMovie', () => {
        if (!info.movie) return videoToolsHelp();
        if (!activeClip?.video) return chooseMovie();
        if (!cues.length) return sourceDialog();
        if (!cues.some(q => q.translation.trim())) return onlineDialog();
        layoutDialog(true)
    });
    new ResizeObserver(updateSubs).observe($('stage'))
}

function videoToolsHelp() {
    dialog('配置视频工具',
        '<p>读取视频字幕轨、识别画面文字和导出 MP4 需要 FFmpeg 和 FFprobe。</p>' +
        '<p>请先保存项目。Windows 便携版用户可在 MuYu.exe 旁双击 <b>Get-FFmpeg.cmd</b>，按 Y 确认下载。完成后重新打开幕语，再导入视频和项目。</p>' +
        '<p class="note">也可将两个工具放入 tools/ffmpeg 文件夹或加入系统 PATH。单独编辑、翻译和导出字幕文件可以直接使用。</p>')
}

function positionCaption(el, w, h, q, options, display) {
    const burned = options.mode === 'burned', below = options.position === 'below';
    const nodes = el.children;
    const original = !burned && display !== 'translation' ? q?.text : '';
    const tr = display !== 'original' ? q?.translation : '';
    nodes[0].textContent = original || '';
    nodes[1].textContent = tr || '';
    el.style.flexDirection = below ? 'column' : 'column-reverse';
    const size = h * options.size / 100;
    el.style.fontSize = size * .87 + 'px';
    el.style.width = w * .91 + 'px';
    el.style.bottom = ((el.parentElement.clientHeight - h) / 2 + h * options.bottom / 100) + 'px';
    el.style.setProperty('--halo', Math.max(.55, size * .034) + 'px')
}

function previewCaption(q) {
    const el = $('line1').parentElement;
    el.classList.toggle('movieCaptions', !!activeClip?.video);
    if (activeClip?.video) {
        const stage = $('stage'), aspect = activeClip.aspect || video.videoWidth / video.videoHeight || 16/9;
        const width = Math.min(stage.clientWidth, stage.clientHeight * aspect);
        positionCaption(el, width, width/aspect, q, movieLayout, mode)
    } else {
        el.removeAttribute('style');
        $('line1').textContent = q ? (mode === 'translation' && q.translation ? q.translation : q.text) : '';
        $('line2').textContent = q && mode === 'bilingual' ? q.translation : ''
    }
}

function projectLayout(settings) {
    const result = layoutDefaults(settings?.mode === 'burned');
    if (settings?.position === 'above') result.position = 'above';
    for (const [key, low, high] of [['size',2,8], ['bottom',1,40]]) {
        const n = settings?.[key];
        if (typeof n === 'number' && n >= low && n <= high) result[key] = n
    }
    return result
}

async function chooseMovie() {
    if (loadingMedia || dlg.open) return;
    if (!info.picker) return $('media').click();
    pause();
    let selected;
    loadingMedia = true;
    updateMovieControls();
    try {
        selected = await post('pick')
    } catch (e) {
        dialog('选择视频', '<p id="pickError"></p><p>也可以把视频与字幕一起拖入工作台。</p>', '浏览文件', () => {
            dlg.close();
            $('media').click()
        });
        $('pickError').textContent = e.message;
        return
    } finally {
        loadingMedia = false;
        updateMovieControls()
    }
    if (selected.id) await openFiles([], selected)
}

async function openFiles(files, selected = null) {
    if ((!files.length && !selected) || dlg.open || loadingMedia) return;
    const docs = files.filter(f => ['srt','vtt','ass','ssa','json'].includes(ext(f)));
    const media = files.filter(f => !docs.includes(f));
    if (docs.length > 1 || media.length > 1) throw Error('一次请选择一个视频和一份字幕或项目。');
    const doc = docs[0], track = media[0];
    const attachExisting = !doc && !sample && cues.length && !activeClip;
    if (dirty && !attachExisting && !canLeave()) return;
    loadingMedia = true;
    pause();
    updateMovieControls();
    try {
        let parsed, project;
        if (doc) {
            if (doc.size > 32 * 1024 ** 2) throw Error('字幕文件超过 32 MB。');
            if (ext(doc) === 'json') {
                project = JSON.parse((await doc.text()).replace(/^\uFEFF/, ''));
                parsed = (await post('project', {cues: project.cues})).cues
            } else parsed = (await post('parse?ext=' + ext(doc), doc)).cues;
            if (!parsed.length) throw Error('文件中没有字幕。')
        }
        if (track) {
            if (track.size > 2048 * 1024 ** 2) throw Error('拖入文件上限 2 GB，请通过「导入视频」打开。');
            toast('正在本机读取媒体信息…');
            selected = await post('attach?ext=' + encodeURIComponent(ext(track)), track);
            selected.filename = track.name
        }
        if (sample || (selected && !attachExisting)) reset();
        if (selected) {
            activeClip = selected;
            name = selected.filename.replace(/\.[^.]*$/, '');
            file = track || {name:selected.filename, type:selected.video ? 'video/mp4' : 'audio/wav'};
            setSource(track ? URL.createObjectURL(track) : '/file/' + selected.id)
        }
        if (parsed) {
            cues = parsed;
            idx = 0;
            if (project && typeof project.name === 'string') name = project.name.slice(0,160);
            else if (!activeClip) name = doc.name.replace(/\.[^.]*$/, '');
            historyBack = [];
            historyNext = [];
            dirty = false;
            movieLayout = projectLayout(project?.layout ?? (activeClip && project ? movieLayout : null));
            setLanguagePair(project?.sourceLang, project?.targetLang);
            resetTranslationChoice()
        }
        sample = false;
        setMode('bilingual');
        changed(true, dirty);
        seek(cues[0]?.start || 0);
        if (selected && !cues.length) {
            sourceDialog()
        } else if (activeClip?.video && parsed && !project) {
            chooseOriginal()
        } else if (cues.length) {
            toast(activeClip ? '已关联视频。请检查字幕位置和时间。' : '已导入字幕，可继续导入视频或选择联网翻译。')
        }
    } finally {
        loadingMedia = false;
        updateMovieControls()
    }
}

function chooseOriginal() {
    dialog('原字幕在画面里吗？',
        '<p>如果原文已经印在画面中，幕语只会添加译文。</p>' +
        '<label><input id="visibleText" type="checkbox">画面中已有原文</label>', '选择翻译语言', () => {
        movieLayout = layoutDefaults($('visibleText').checked);
        updateSubs();
        onlineDialog();
        return false
    })
}

function sourceDialog(prefer) {
    if (!activeClip) return;
    const clip = activeClip;
    const entries = [];
    clip.sidecars.forEach((name,index) => entries.push({method:'sidecar', index, label:'同名字幕 · ' + name}));
    clip.tracks.forEach(t => entries.push({method:'track', index:t.index,
        label:'视频字幕轨 ' + t.index + ' · ' + [t.language, t.title].filter(Boolean).join(' ') }));
    if (clip.video && info.ocr && clip.width)
        entries.push({method:'ocr', label:'识别画面字幕（OCR） · 中文'});
    entries.push({method:'manual', label:'另选字幕文件或幕语项目'});
    if (info.whisper && info.ffmpeg)
        entries.push({method:'speech',label:'从声音识别原文（备用）'});
    if (!clip.video && !prefer) prefer = 'speech';
    dialog('读取原字幕',
        '<p class="fileSummary" id="clipMeta"></p>' +
        (clip.video ? '<div class="scanFrame" id="scanFrame"><video id="inspect" muted playsinline preload="metadata"></video>' +
        '<div id="scanBand" hidden></div></div><input aria-label="查看原视频" type="range" id="inspectTime" min="0" max="1000" value="350">' : '') +
        '<label>字幕来源<select id="sourceKind"></select></label>' +
        '<div id="ocrSettings"><p>从视频画面读取文字。设定字幕区域能减少误识别，请在翻译前检查结果。</p>' +
        '<div class="pairFields"><label>区域上沿（%）<input type="number" id="cropTop" min="0" max="96" value="80"></label>' +
        '<label>区域下沿（%）<input type="number" id="cropBottom" min="4" max="100" value="98"></label></div></div>' +
        '<label id="speechSetting">录音语言<select id="speechLang"><option value="auto">自动检测</option>' +
        '<option value="zh">中文</option><option value="en">英语</option><option value="ja">日语</option><option value="ko">韩语</option></select></label>' +
        '<label id="burnSetting"><input type="checkbox" id="hasText">原文已印在画面上，只添加译文</label>' +
        '<p id="sourceTip" class="note"></p>', '读取字幕', async () => {
            const entry = entries[$('sourceKind').selectedIndex];
            if (entry.method === 'manual') {
                dlg.close();
                $('subtitle').click();
                return false
            }
            const burned = $('hasText').checked;
            const params = {id:clip.id, method:entry.method, index:entry.index,
                top:+$('cropTop').value, bottom:+$('cropBottom').value, language:$('speechLang').value};
            if (entry.method === 'ocr' && !(Number.isInteger(params.top) && Number.isInteger(params.bottom) &&
                params.top >= 0 && params.bottom <= 100 && params.bottom - params.top >= 4)) {
                throw Error('请用 0–100 的整数设置识别区域，上下沿至少相差 4%。')
            }
            if (cues.length && !confirm('读取后会替换目前的字幕与译文，可撤销。继续吗？')) return false;
            const result = await movieJob('read-track', params, entry.method === 'ocr' ?
                '正在识别画面字幕' : '正在读取原文', entry.method === 'ocr');
            if (!result.cues?.length) throw Error('没有读到文字，请改用其他字幕来源。');
            commit(result.cues, 0);
            movieLayout = layoutDefaults(burned);
            setMode('bilingual');
            const first = cues[0];
            seek(Math.round((first.start + first.end) / 2));
            if (entry.method === 'ocr' || entry.method === 'speech') {
                toast('已识别 ' + cues.length + ' 条。核对原文后，点「联网翻译」。');
                return
            }
            onlineDialog();
            return false
        });
    $('clipMeta').textContent = clip.filename + (clip.width ? ' · ' + clip.width + ' × ' + clip.height : '');
    const kind = $('sourceKind');
    function band() {
        const frame = $('scanBand');
        if (!frame) return;
        frame.hidden = kind.value !== 'ocr';
        frame.style.top = Math.max(0, Math.min(100, +$('cropTop').value)) + '%';
        frame.style.bottom = Math.max(0, Math.min(100, 100 - $('cropBottom').value)) + '%'
    }
    if (clip.video) {
        const inspect = $('inspect'), range = $('inspectTime'), frame = $('scanFrame');
        const ratio = clip.aspect || 16 / 9;
        frame.style.aspectRatio = String(ratio);
        frame.style.maxWidth = Math.round(ratio * 164) + 'px';
        inspect.onloadedmetadata = range.oninput = () => {
            if (Number.isFinite(inspect.duration)) inspect.currentTime = inspect.duration * (range.value / 1000)
        };
        inspect.onerror = () => {frame.hidden = true; range.hidden = true};
        inspect.src = src;
        $('cropTop').oninput = $('cropBottom').oninput = band
    }
    entries.forEach(item => kind.add(new Option(item.label, item.method)));
    kind.selectedIndex = Math.max(0,entries.findIndex(item => item.method === prefer));
    function showOptions() {
        const selected = kind.value;
        band();
        $('ocrSettings').hidden = selected !== 'ocr';
        $('speechSetting').hidden = selected !== 'speech';
        $('burnSetting').hidden = !clip.video || selected === 'manual';
        $('hasText').checked = selected === 'ocr' || (selected === 'sidecar' && clip.video);
        $('hasText').disabled = selected === 'ocr';
        $('apply').textContent = selected === 'manual' ? '选择文件' : selected === 'ocr' ? '开始识别' : '读取字幕';
        $('sourceTip').textContent = ({
            sidecar: '已找到同名字幕。若视频画面没有原文，请取消勾选，导出时将同时添加两种语言。',
            track: '从所选文字轨提取原文和时间码。若画面中另有固定字幕，请勾选上方选项。',
            ocr: '使用 Windows 简体中文 OCR 在本机识别。上下沿从画面顶部起算，默认读取底部区域。',
            speech: '语音识别根据对白重新生成时间与文字，结果可能和画面原字幕有差异。',
            manual: '可选择 SRT、VTT、ASS、SSA 或 .muyu.json 文件。'
        })[selected];
        if (!info.movie && clip.video) $('sourceTip').textContent += ' 若需读取视频字幕轨、识别画面文字或导出 MP4，请先双击 Get-FFmpeg.cmd，按 Y 下载视频工具后重启。'
    }
    kind.onchange = showOptions;
    showOptions()
}

async function movieJob(endpoint, body, label, canStop) {
    $('error').textContent = '';
    $('body').innerHTML = '<p id="stageStatus" role="status"></p><progress max="100"></progress>' +
        '<p class="note">任务在本机进行，请保持工作台开启。原视频不会被覆盖。</p>' +
        (canStop ? '<button id="jobStop" disabled>停止</button>' : '');
    $('stageStatus').textContent = label + '…';
    $('apply').hidden = true;
    $('cancel').disabled = $('dismiss').disabled = true;
    try {
        const {id} = await post(endpoint, body);
        let stopping = false;
        if (canStop) {
            $('jobStop').disabled = false;
            on('jobStop', async () => {
                $('jobStop').disabled = true;
                stopping = true;
                $('stageStatus').textContent = '正在停止…';
                await post('cancel',{id})
            })
        }
        for (;;) {
            const result = await post('job',{id});
            if (result.state === 'error') throw Error(result.error);
            if (result.state === 'done') return result;
            if (!stopping) $('stageStatus').textContent = label + ' · ' + result.progress + '%';
            $('body').querySelector('progress').value = result.progress;
            await wait(400)
        }
    } catch (e) {
        $('body').innerHTML = '<p>原视频和编辑内容已保留。</p>';
        $('dismiss').textContent = '关闭';
        throw e
    } finally {
        $('cancel').disabled = $('dismiss').disabled = false
    }
}

function layoutDialog(exporting) {
    if (!info.movie) return videoToolsHelp();
    if (!activeClip?.video || !info.movie || !activeClip.width) {
        return toast('请确认 FFmpeg 和 FFprobe 可用，然后导入视频。')
    }
    const clip = activeClip;
    const inRange = q => q.start >= 0 && q.start < clip.duration * 1000 && q.end > q.start;
    const valid = cues.map((q,i) => i).filter(i => inRange(cues[i]) && cues[i].translation.trim());
    const missing = cues.filter(q => inRange(q) && q.text.trim() && !q.translation.trim()).length;
    if (!valid.length && exporting) return toast('视频时间范围内还没有译文，请先核对时间轴或翻译。');
    if (!valid.length) return onlineDialog();
    let selected = Math.max(valid.indexOf(idx), 0);
    const options = {...movieLayout};
    const markup =
        '<div class="filmSettings"><div class="proofFrame">' +
        '<img id="proofImage" alt="实际视频字幕位置预览" hidden>' +
        '<span id="proofMessage" role="status">正在生成预览…</span></div>' +
        '<div class="frameSelection"><button id="prevProof" class="small">上一条</button>' +
        '<span id="proofTime"></span><button id="nextProof" class="small">下一条</button></div>' +
        '<div class="dualSettings"><label>画面原文<select id="drawMode">' +
        '<option value="burned">画面已有原文 · 只加译文</option>' +
        '<option value="both">同时添加原文和译文</option></select></label>' +
        '<label>译文位置<select id="trPosition"><option value="below">原文下方</option>' +
        '<option value="above">原文上方</option></select></label></div>' +
        '<div class="pairFields sliders"><label>字号 <output id="sizeCaption"></output>' +
        '<input type="range" id="trSize" min="2" max="8" step=".1"></label>' +
        '<label>距底边 <output id="bottomCaption"></output>' +
        '<input type="range" id="trBottom" min="1" max="40" step=".5"></label></div>' +
        '<div class="movieNote" id="filmInfo"></div></div>';
    dialog(exporting ? '导出双语视频' : '字幕位置', markup, exporting ? '生成 MP4' : '应用位置', async () => {
        if (exporting && missing && !confirm('还有 ' + missing + ' 条字幕缺少译文，这些位置只会显示原文。仍要导出吗？')) return false;
        if (Object.keys(options).some(k => movieLayout[k] !== options[k])) dirty = true;
        movieLayout = options;
        setMode('bilingual');
        heads();
        if (!exporting) {
            const q = cues[valid[selected]];
            seek((q.start + q.end)/2);
            return
        }
        const result = await movieJob('render',{id:clip.id, name, cues, options},'正在生成双语视频',true);
        dialog('双语视频已生成', '<p class="estimate" id="completedName"></p>' +
            '<p>请在关闭工作台前保存视频。原文件没有改动。</p>' +
            '<a class="saveFilm" id="saveFilm" download>保存 MP4</a>');
        $('completedName').textContent = name + '-双语.mp4';
        $('saveFilm').href = '/file/' + result.download;
        $('saveFilm').download = name + '-双语.mp4';
        return false
    });
    $('filmInfo').textContent = clip.width + ' × ' + clip.height + '　·　' + valid.length + ' 条译文' +
        (missing ? '　·　' + missing + ' 条缺少译文' : '　·　' + (exporting ? '原视频保持不变' : '设置将用于 MP4 导出'));
    $('drawMode').value = options.mode;
    $('trPosition').value = options.position;
    $('trSize').value = options.size;
    $('trBottom').value = options.bottom;
    const picture = $('proofImage'), message = $('proofMessage');
    let timer, seq = 0;
    function refresh() {
        options.size = +$('trSize').value;
        options.bottom = +$('trBottom').value;
        $('bottomCaption').textContent = options.bottom + '%';
        $('sizeCaption').textContent = options.size + '%';
        const index = valid[selected], q = cues[index];
        $('proofTime').textContent = '第 ' + (index + 1) + ' 条　' + stamp((q.start + q.end)/2);
        $('prevProof').disabled = selected === 0;
        $('nextProof').disabled = selected === valid.length - 1;
        clearTimeout(timer);
        const request = ++seq;
        message.textContent = '正在生成预览…';
        message.hidden = false;
        timer = setTimeout(async () => {
            if (!picture.isConnected || !dlg.open) return;
            try {
                const result = await post('preview',{id:clip.id,options,cues:[q]});
                if (request !== seq || !picture.isConnected) return;
                picture.src = 'data:image/jpeg;base64,' + result.jpeg;
                picture.hidden = false;
                message.hidden = true
            } catch (e) {
                if (request !== seq) return;
                message.textContent = e.message;
                picture.hidden = true
            }
        }, 150)
    }
    $('drawMode').onchange = $('trPosition').onchange = () => {
        options.mode = $('drawMode').value;
        options.position = $('trPosition').value;
        $('trBottom').value = options.mode === 'burned' ? (options.position === 'below' ? 3 : 18) : 5;
        refresh()
    };
    $('trSize').oninput = $('trBottom').oninput = refresh;
    on('prevProof', () => {selected--; refresh()});
    on('nextProof', () => {selected++; refresh()});
    refresh()
}
