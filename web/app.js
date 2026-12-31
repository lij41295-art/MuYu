'use strict';
const $ = id => document.getElementById(id),
    on = (id, fn) => $(id).onclick = fn;
const icons = {
    movie: 'M3 5h13v14H3z M16 10l5-3v10l-5-3',
    file: 'M6 2h8l5 5v15H5V2h1 M14 2v6h5 M9 12h6 M9 16h5',
    download: 'M12 3v12m-5-5 5 5 5-5M4 15v6h16v-6',
    more: 'M4 12h.5M12 12h.5M20 12h.5',
    play: 'M6 4l13 8-13 8z',
    pause: 'M8 5v14M16 5v14',
    back: 'M5 5v14M19 5 8 12l11 7z',
    forward: 'M19 5v14M5 5l11 7-11 7z',
    sound: 'M3 9v6h4l5 4V5L7 9H3 M16 8a6 6 0 0 1 0 8M19 5a10 10 0 0 1 0 14',
    muted: 'M3 9v6h4l5 4V5L7 9H3 M16 9l6 6M16 15l6-6',
    expand: 'M9 4H4v5M15 4h5v5M4 15v5h5M15 20h5v-5',
    wave: 'M3 10v4M7 6v12M12 3v18M17 6v12M21 10v4',
    translate: 'M2 6h13M8 3v3m-3 3c2 4 5 6 7 7M12 6c-1 6-5 10-10 12M13 21l5-12 4 12m-7-4h6',
    stars: 'M10 4c0 5 3 8 8 8-5 0-8 3-8 8 0-5-3-8-8-8 5 0 8-3 8-8zM19 2v6m-3-3h6m-3 12v4m-2-2h4',
    check: 'M12 2 3 6v6q0 6 9 10 9-4 9-10V6zM8 12l3 3 5-6',
    undo: 'M3 10l5-5M3 10l5 5M4 10h11a5 5 0 0 1 0 10h-3',
    redo: 'M21 10l-5-5M21 10l-5 5M20 10H9a5 5 0 0 0 0 10h3',
    plus: 'M4 12h16M12 4v16',
    search: 'M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0m-2 6 6 6',
    trash: 'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
    time: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
    cut: 'M9 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0m0 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0M8 8l13 13M8 16 21 3',
    merge: 'M4 3v2a7 7 0 0 0 7 7h10m-5-5 5 5-5 5M4 21v-2q0-7 7-7',
    save: 'M4 3h12l5 5v13H3V3h1 M8 3v6h8V3M8 21v-8h8v8',
    help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2l-2 2v1m0 3v.3',
    close: 'M5 5l14 14M5 19 19 5'
};

function icon(id) {
    return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="' + (id === 'play' ? 'currentColor' : 'none') + '" stroke="currentColor" stroke-width="' + (['pause', 'more'].includes(id) ? 3.3 : 1.85) + '" stroke-linecap="round" stroke-linejoin="round"><path d="' + icons[id] + '"/></svg>'
}
document.querySelectorAll('[data-i]').forEach(el => el.insertAdjacentHTML('afterbegin', icon(el.dataset.i)));
const token = document.querySelector('meta[name=token]').content,
    video = $('video'),
    dlg = $('dialog');
let cues = [],
    idx = -1,
    problems = [],
    info = {},
    name = '未命名',
    sample = false,
    dirty = false,
    mode = 'bilingual';
let file = null,
    src = '',
    clock = 0,
    total = 24000,
    sim = false,
    previous = 0,
    historyBack = [],
    historyNext = [],
    lintTimer, rev = 0,
    toastTimer, locked = false;
const wait = ms => new Promise(r => setTimeout(r, ms));
async function post(url, body = {}) {
    const raw = body instanceof Blob;
    let r;
    try {
        r = await fetch('/' + url, {
            method: 'POST',
            headers: {
                'X-MuYu': token,
                'Content-Type': raw ? 'application/octet-stream' : 'application/json'
            },
            body: raw ? body : JSON.stringify(body)
        })
    } catch {
        throw Error('本地工作台连接中断，请确认启动窗口仍在运行。')
    }
    const data = await r.json();
    if (!r.ok) throw Error(data.error || '请求失败');
    return data;
}

function toast(msg) {
    $('toast').textContent = msg;
    $('toast').hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => $('toast').hidden = true, 3500)
}

function error(e) {
    if (dlg.open) $('error').textContent = e.message;
    else toast(e.message)
}
window.addEventListener('unhandledrejection', e => {
    e.preventDefault();
    error(e.reason)
});

function dialog(title, html, apply, action) {
    pause();
    $('title').textContent = title;
    $('body').innerHTML = html;
    $('error').textContent = '';
    $('apply').hidden = !apply;
    $('apply').disabled = false;
    $('dismiss').textContent = apply ? '取消' : '关闭';
    $('apply').textContent = apply || '';
    if (!dlg.open) dlg.showModal();
    $('apply').onclick = async function submitDialog() {
        if (locked) return;
        locked = true;
        $('apply').disabled = true;
        try {
            if ((await action()) !== false) dlg.close()
        } catch (e) {
            error(e)
        } finally {
            locked = false;
            if ($('apply').onclick === submitDialog) $('apply').disabled = false
        }
    }
}

function dismiss() {
    if (!locked) dlg.close()
}
on('cancel', dismiss);
on('dismiss', dismiss);
dlg.oncancel = e => {
    if (locked) e.preventDefault()
};
dlg.onclose = () => {
    if (!dlg.open) $('body').replaceChildren()
};
const pad = n => ('0' + n).slice(-2);

function stamp(t, fine = true) {
    const sign = t < 0 ? '-' : '';
    t = Math.abs(Math.round(t));
    let s = Math.floor(t / 1000);
    return sign + (s >= 3600 ? pad(Math.floor(s / 3600)) + ':' : '') + pad(Math.floor(s / 60) % 60) + ':' + pad(s % 60) + (fine ? '.' + String(t % 1000).padStart(3, '0') : '')
}

function parseTime(str) {
    const m = str.trim().match(/^(?:(\d{1,2}):)?([0-5]?\d):([0-5]?\d)(?:[.,](\d{1,3}))?$/);
    if (!m) return null;
    return ((+(m[1] || 0) * 60 + +m[2]) * 60 + +m[3]) * 1000 + Number((m[4] || '').padEnd(3, '0'))
}

function snapshot() {
    return {
        cues: structuredClone(cues),
        idx,
        name,
        sourceLang, targetLang,
        movieLayout: {...movieLayout},
        sample
    }
}

function record() {
    historyBack.push(snapshot());
    if (historyBack.length > 45 || historyBack.length > 4 && cues.length > 2000) historyBack.shift();
    historyNext = []
}

function restore(a, b) {
    if (!a.length) return;
    pause();
    b.push(snapshot());
    const r = a.pop();
    cues = r.cues;
    idx = r.idx;
    name = r.name;
    sample = r.sample;
    movieLayout = projectLayout(r.movieLayout);
    setLanguagePair(r.sourceLang, r.targetLang);
    resetTranslationChoice();
    changed(true);
    if (cues[idx]) seek(cues[idx].start)
}
on('undo', () => restore(historyBack, historyNext));
on('redo', () => restore(historyNext, historyBack));

function heads() {
    $('undo').disabled = !historyBack.length;
    $('redo').disabled = !historyNext.length;
    $('state').textContent = dirty ? '有修改，建议保存项目' : sample ? '示例视频无声，可直接编辑' : '编辑仅保留在本页';
    $('count').textContent = cues.length + ' 条';
    $('name').textContent = name;
    $('name').title = name;
    $('demo').hidden = !sample;
    for (let key of ['proof', 'translate', 'export', 'qa', 'time', 'save']) $(key).disabled = !cues.length;
    $('remove').disabled = $('cut').disabled = !cues[idx];
    $('join').disabled = !cues[idx + 1] || idx < 0;
    updateMovieControls();
}

function changed(reset = false, edited = true) {
    rev++;
    dirty = edited;
    if (reset) {
        $('search').value = '';
        $('filter').value = 'all'
    }
    cues.forEach((q, i) => q.id = i + 1);
    idx = Math.min(Math.max(0, idx), cues.length - 1);
    problems = [];
    heads();
    drawRows();
    timeline();
    frame();
    checkLater()
}
async function lint() {
    const version = rev;
    const r = await post('lint', {
        cues
    });
    if (version === rev) {
        problems = r.issues;
        markIssues()
    }
}

function checkLater() {
    clearTimeout(lintTimer);
    lintTimer = setTimeout(() => lint().catch(error), 380)
}

function markIssues() {
    const byId = new Map();
    for (const item of problems) {
        if (!byId.has(item.index)) byId.set(item.index, []);
        byId.get(item.index).push(item.message)
    }
    document.querySelectorAll('.cue .warning').forEach(el => {
        const a = byId.get(+el.parentElement.dataset.idx);
        el.hidden = !a;
        el.textContent = a?.join(' · ') || ''
    });
    $('filter').options[1].textContent = '需检查' + (byId.size ? ' (' + byId.size + ')' : '')
}

function resize(el) {
    if (!CSS.supports('field-sizing', 'content')) {
        el.style.height = 'auto';
        el.style.height = el.scrollHeight + 3 + 'px'
    }
}

function drawRows() {
    const box = $('rows'),
        sc = box.scrollTop,
        query = $('search').value.toLowerCase(),
        filter = $('filter').value;
    const frag = document.createDocumentFragment(),
        flag = new Set(problems.map(x => x.index));
    cues.forEach((q, i) => {
        if (query && !(q.text + ' ' + q.translation).toLowerCase().includes(query)) return;
        if (filter === 'issues' && !flag.has(i) || filter === 'missing' && q.translation.trim()) return;
        const row = document.createElement('div');
        row.className = 'cue' + (i === idx ? ' active' : '');
        row.dataset.idx = i;
        row.id = 'r' + i;
        row.innerHTML = '<button class="idx" title="跳到此条"></button><div class="times"><input aria-label="开始时间" spellcheck="false"><input aria-label="结束时间" spellcheck="false"></div><div class="words"><textarea rows="1" placeholder="输入原文" aria-label="字幕原文"></textarea><textarea class="tr" rows="1" placeholder="添加译文" aria-label="字幕译文"></textarea></div><div class="warning" hidden></div>';
        row.querySelector('button').textContent = String(i + 1).padStart(2, '0');
        row.onclick = e => {
            if (e.target.closest('textarea,input') && i === idx) return;
            select(i, true)
        };
        row.querySelectorAll('input').forEach((el, j) => {
            const k = j ? 'end' : 'start';
            el.value = stamp(q[k]);
            el.onfocus = () => focusRow(i);
            el.onkeydown = e => {
                if (e.key === 'Enter') el.blur()
            };
            el.onchange = () => {
                let v = parseTime(el.value);
                if (v === null) {
                    el.value = stamp(q[k]);
                    return toast('时间格式示例 00:03.500 或 01:02:03.500')
                }
                record();
                q[k] = v;
                el.value = stamp(v);
                rev++;
                dirty = true;
                heads();
                timeline();
                checkLater();
                seek(q.start)
            }
        });
        row.querySelectorAll('textarea').forEach((el, j) => {
            const k = j ? 'translation' : 'text';
            el.value = q[k];
            let started = false;
            el.onfocus = () => focusRow(i);
            el.onblur = () => {
                started = false
            };
            el.oninput = () => {
                if (!started) {
                    record();
                    started = true
                }
                q[k] = el.value;
                dirty = true;
                rev++;
                resize(el);
                heads();
                updateSubs();
                checkLater()
            };
        });
        frag.append(row)
    });
    if (!frag.childElementCount) {
        let empty = document.createElement('div');
        empty.className = 'empty';
        empty.textContent = cues.length ? '没有匹配的字幕' : '导入字幕，或从音视频识别人声。';
        frag.append(empty)
    }
    box.replaceChildren(frag);
    if (!CSS.supports('field-sizing', 'content')) box.querySelectorAll('textarea').forEach(resize);
    box.scrollTop = sc;
    markIssues()
}

function focusRow(i) {
    pause();
    if (i !== idx) select(i, true)
}

function select(i, move = false, follow = false) {
    if (!cues[i]) return;
    $('r' + idx)?.classList.remove('active');
    idx = i;
    const row = $('r' + idx);
    row?.classList.add('active');
    if (move) {
        pause();
        seek(cues[i].start)
    }
    if (follow) row?.scrollIntoView({
        block: 'nearest'
    });
    heads();
    strip()
}
$('search').oninput = drawRows;
$('filter').onchange = async () => {
    if ($('filter').value === 'issues') await lint();
    drawRows()
};

function strip() {
    const canvas = $('strip'),
        w = canvas.clientWidth,
        h = canvas.clientHeight,
        k = devicePixelRatio || 1;
    if (!w) return;
    canvas.width = Math.round(w * k);
    canvas.height = Math.round(h * k);
    const g = canvas.getContext('2d');
    g.scale(k, k);
    g.fillStyle = '#f3f5f9';
    g.fillRect(0, 0, w, h);
    for (let i = 0; i < cues.length; i++) {
        const q = cues[i],
            x = q.start / total * w,
            len = Math.max(.8, ((q.end - q.start) / total * w) - 2);
        g.fillStyle = i === idx ? '#4366fa' : '#dce5fc';
        g.beginPath();
        g.roundRect(x, 1, len, h - 2, Math.min(4, len / 2));
        g.fill();
        if (len > 25) {
            g.fillStyle = i === idx ? '#fff' : '#6176ac';
            g.font = '12px Consolas,monospace';
            g.fillText(String(i + 1).padStart(2, '0'), x + 7, h / 2 + 4)
        }
    }
}

function timeline() {
    total = Math.max(1000, Math.round((Number.isFinite(video.duration) && src ? video.duration : 0) * 1000), ...cues.map(q => q.end));
    $('duration').textContent = stamp(total, false);
    $('seek').max = total;
    $('scale').replaceChildren();
    for (let i = 0; i <= 4; i++) {
        let n = document.createElement('span');
        n.textContent = stamp(total * i / 4, false);
        $('scale').append(n)
    }
    strip()
}
const playing = () => sim || !video.paused;

function pause() {
    sim = false;
    video.pause();
    $('play').innerHTML = icon('play')
}

function seek(ms) {
    clock = Math.min(total, Math.max(0, ms));
    if (src && Number.isFinite(video.duration)) video.currentTime = Math.min(clock / 1000, video.duration);
    frame()
}

function frame() {
    $('now').textContent = stamp(clock);
    $('seek').value = clock;
    $('needle').style.left = Math.min(100, clock / total * 100) + '%';
    updateSubs()
}

function updateSubs() {
    const i = cues.findIndex(q => q.start <= clock && q.end > clock),
        q = cues[i];
    if (playing() && i !== idx && i >= 0) select(i, false, true);
    previewCaption(q);
}

function tick(t) {
    if (!playing()) return;
    if (sim) clock += Math.max(0, t - previous) * Number($('rate').value);
    else clock = video.currentTime * 1000;
    previous = t;
    if (clock >= total) {
        clock = total;
        pause()
    }
    frame();
    if (playing()) requestAnimationFrame(tick)
}
async function toggle() {
    if (playing()) {
        pause();
        return
    }
    if (clock >= total - 20) seek(0);
    if (src && !video.error && (!video.ended || clock < video.duration * 1000 - 50)) {
        try {
            await video.play()
        } catch {
            return toast('浏览器无法播放此文件，可尝试 MP4 或 MP3。')
        }
    } else sim = true;
    $('play').innerHTML = icon('pause');
    previous = performance.now();
    requestAnimationFrame(tick)
}
video.onended = () => {
    clock = video.duration * 1000;
    pause();
    frame()
};
video.onloadedmetadata = () => {
    timeline();
    video.playbackRate = Number($('rate').value);
    seek(clock)
};
video.onerror = () => {
    if (src) {
        $('audioplace').hidden = false;
        $('audioplace').textContent = '预览不可用，可尝试本地语音识别'
    }
};
on('play', toggle);
on('stage', toggle);
on('back', () => select(idx - 1, true, true));
on('forward', () => select(idx + 1, true, true));
$('seek').oninput = () => {
    seek(+$('seek').value);
    const i = cues.findIndex(q => q.start <= clock && q.end > clock);
    if (i >= 0 && i !== idx) select(i, false, true)
};
$('rate').onchange = () => video.playbackRate = Number($('rate').value);
on('sound', () => {
    video.muted = !video.muted;
    $('sound').innerHTML = icon(video.muted ? 'muted' : 'sound')
});
on('fullscreen', () => document.fullscreenElement ? document.exitFullscreen() : $('stage').requestFullscreen());
new ResizeObserver(strip).observe($('scrub'));

function setMode(m) {
    mode = m;
    document.querySelectorAll('[data-mode]').forEach(el => el.classList.toggle('chosen', el.dataset.mode === mode));
    updateSubs()
}
document.querySelectorAll('[data-mode]').forEach(el => el.onclick = () => setMode(el.dataset.mode));


function commit(next, i = idx) {
    record();
    pause();
    cues = next;
    idx = i;
    changed(true);
    if (cues[idx]) select(idx, true, true)
}
on('add', () => {
    let at = idx + 1,
        begin = Math.round(clock);
    if (cues[idx] && clock >= cues[idx].start) begin = Math.max(begin, cues[idx].end);
    else if (cues[idx]) at = idx;
    const stop = cues[at]?.start > begin ? Math.min(begin + 2000, cues[at].start) : begin + 2000;
    const next = cues.slice();
    next.splice(at, 0, {
        start: begin,
        end: stop,
        text: '',
        translation: ''
    });
    commit(next, at);
    $('r' + at)?.querySelector('textarea').focus()
});
on('remove', () => {
    if (cues[idx]) {
        commit(cues.filter((_, i) => i !== idx));
        toast('已删除，可撤销')
    }
});
on('join', () => {
    const q = cues[idx],
        a = cues[idx + 1];
    if (!q || !a) return;
    const next = cues.slice(),
        combine = k => [q[k], a[k]].filter(Boolean).join('\n');
    next.splice(idx, 2, {
        ...q,
        end: Math.max(q.end, a.end),
        text: combine('text'),
        translation: combine('translation')
    });
    commit(next)
});
let splitHint = null;
$('rows').addEventListener('focusout', e => {
    if (e.target.tagName === 'TEXTAREA') splitHint = {
        el: e.target,
        pos: e.target.selectionStart
    }
});
on('cut', () => {
    const q = cues[idx];
    if (!q) return;
    if (q.end - q.start < 200) return toast('此条字幕过短，无法拆分。');
    let t = Math.round(clock);
    if (t <= q.start || t >= q.end) t = Math.round((q.start + q.end) / 2);
    const a = {
            ...q,
            end: t
        },
        b = {
            ...q,
            start: t
        };
    for (const key of ['text', 'translation']) {
        const el = $('r' + idx)?.querySelector(key === 'text' ? 'textarea' : '.tr'),
            s = Array.from(q[key]);
        let n = Math.round(s.length * (t - q.start) / (q.end - q.start));
        if (el && splitHint?.el === el && splitHint.pos > 0 && splitHint.pos < q[key].length) n = Array.from(q[key].slice(0, splitHint.pos)).length;
        n = Math.min(s.length, Math.max(1, Math.min(s.length - 1, n)));
        a[key] = s.slice(0, n).join('').trim();
        b[key] = s.slice(n).join('').trim()
    }
    const next = cues.slice();
    next.splice(idx, 1, a, b);
    commit(next, idx + 1)
});
on('time', () => dialog('时间偏移', '<label>整体移动（毫秒）<input id="offset" type="number" value="500" step="100"></label><p>正数延后，负数提前。1 秒等于 1000 毫秒。</p><label>应用范围<select id="scope"><option>全部字幕</option><option>仅当前条</option><option>当前条及之后</option></select></label>', '应用', () => {
    const d = +$('offset').value,
        j = $('scope').selectedIndex;
    if (!Number.isInteger(d) || !d) throw Error('请填写非零整数。');
    const next = cues.map((q, i) => j === 0 || i === idx || j === 2 && i > idx ? {
        ...q,
        start: q.start + d,
        end: q.end + d
    } : q);
    if (next.some(q => q.start < 0 || q.end >= 360000000)) throw Error('移动后有字幕超出 0 到 100 小时的范围。');
    commit(next)
}));
on('qa', async () => {
    await lint();
    const hard = problems.filter(p => ['negative', 'duration', 'order', 'overlap'].includes(p.code));
    if (!problems.length) return dialog('字幕检查', '<p class="note">本次检查未发现时间异常、空行或长度问题。</p><p>自动检查不能判断内容是否准确，请对照音频核对人名和数字。</p>');
    dialog('字幕检查', '<p id="report"></p><div id="issues"></div><p class="note">修复会按起点排序，调整无效时长和重叠。文字与译文保持原样，操作可撤销。</p><button id="issuesOnly">查看问题字幕</button>', hard.length ? '修复时间轴' : null, async () => {
        const r = await post('fix', {
            cues
        });
        commit(r.cues);
        toast('已调整时间轴。请复核字幕边界。')
    });
    $('report').textContent = '共 ' + problems.length + ' 个提示，其中 ' + hard.length + ' 个时间问题。';
    problems.slice(0, 6).forEach(e => {
        let p = document.createElement('p');
        p.textContent = '第 ' + (e.index + 1) + ' 条 · ' + e.message;
        $('issues').append(p)
    });
    on('issuesOnly', () => {
        dlg.close();
        $('filter').value = 'issues';
        $('search').value = '';
        drawRows();
        select(problems[0].index, true, true)
    })
});

function download(data, ext, mime = 'text/plain') {
    const url = URL.createObjectURL(new Blob([data], {
            type: mime + ';charset=utf-8'
        })),
        a = document.createElement('a');
    a.href = url;
    a.download = (name || '字幕').replace(/[\\/:*?"<>|]/g, '_') + '.' + ext;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 60000)
}
on('save', () => {
    download(JSON.stringify({
        version: 1,
        name,
        cues, sourceLang, targetLang, layout: movieLayout
    }, null, 2), 'muyu.json', 'application/json');
    dirty = false;
    heads();
    toast('已生成项目文件，音视频请另行保留。')
});
on('export', () => {
    dialog('导出字幕', '<label>文件格式<select id="fmt"><option value="srt">SRT · 通用字幕</option><option value="vtt">WebVTT · 网页字幕</option><option value="ass">ASS · 标准样式</option><option value="txt">TXT · 纯文本</option></select></label><label>导出内容<select id="outmode"><option value="original">原文</option><option value="bilingual">双语 · 原文在上</option><option value="translation">译文</option></select></label><p class="note">未翻译的字幕会保留原文。需要下次继续编辑双语内容时，请另存项目。</p>', '下载文件', async () => {
        const format = $('fmt').value,
            outmode = $('outmode').value;
        const r = await post('export', {
            cues,
            format,
            mode: outmode
        });
        download(r.body, format);
        toast('已生成 ' + format.toUpperCase() + ' 文件')
    });
    $('outmode').value = mode
});

function setSource(url, label = '仅字幕预览') {
    pause();
    if (src.startsWith('blob:')) URL.revokeObjectURL(src);
    src = url;
    clock = 0;
    if (src) video.src = src;
    else video.removeAttribute('src');
    video.load();
    const audio = !src || file?.type.startsWith('audio/') || /\.(wav|m4a|aac|mp3|flac|ogg|opus|wma)$/i.test(file?.name || '');
    $('audioplace').hidden = !audio;
    $('audioplace').innerHTML = icon('wave');
    $('audioplace').append(document.createTextNode(audio && src ? '音频预览' : label))
}
async function loadSample() {
    const d = await (await fetch('/demo.json')).json();
    clearMovie();
    file = null;
    name = d.name;
    sample = true;
    cues = d.cues;
    idx = 0;
    historyBack = [];
    historyNext = [];
    setSource('/demo.mp4');
    setMode('bilingual');
    changed(true, false)
}

function reset() {
    clearMovie();
    file = null;
    sample = false;
    name = '新建项目';
    cues = [];
    idx = -1;
    historyBack = [];
    historyNext = [];
    setSource('');
    changed(true, false)
}
const ext = f => f.name.split('.').pop().toLowerCase();
on('openMedia', chooseMovie);
on('openSubs', () => $('subtitle').click());
for (const id of ['media', 'subtitle']) $(id).onchange = e => {
    const files = Array.from(e.target.files);
    e.target.value = '';
    openFiles(files).catch(error)
};
window.addEventListener('dragover', e => {
    e.preventDefault();
    if (!dlg.open && e.dataTransfer.types.includes('Files')) $('drop').hidden = false
});
window.addEventListener('dragleave', e => {
    if (!e.relatedTarget) $('drop').hidden = true
});
window.addEventListener('drop', e => {
    e.preventDefault();
    $('drop').hidden = true;
    openFiles(Array.from(e.dataTransfer.files)).catch(error)
});
async function decodeWav(f) {
    if (f.size > 128 * 1024 ** 2) throw Error('浏览器直读上限 128 MB。请安装 FFmpeg 并重启，或导入较小的文件。');
    const ctx = new AudioContext({
        sampleRate: 16000
    });
    let buf;
    try {
        buf = await ctx.decodeAudioData(await f.arrayBuffer())
    } catch {
        throw Error('浏览器无法解码。请换用 WAV、MP3，或安装 FFmpeg 后重启。')
    } finally {
        await ctx.close()
    }
    const n = buf.length,
        bytes = new ArrayBuffer(44 + n * 2),
        v = new DataView(bytes),
        channels = [];
    for (let c = 0; c < buf.numberOfChannels; c++) channels.push(buf.getChannelData(c));
    const put = (i, x) => v.setUint32(i, x, true),
        str = (i, s) => [...s].forEach((x, j) => v.setUint8(i + j, x.charCodeAt(0)));
    str(0, 'RIFF');
    put(4, n * 2 + 36);
    str(8, 'WAVEfmt ');
    put(16, 16);
    put(20, 65537);
    put(24, 16000);
    put(28, 32000);
    put(32, 1048578);
    str(36, 'data');
    put(40, n * 2);
    for (let i = 0; i < n; i++) {
        let x = 0;
        for (const channel of channels) x += channel[i];
        v.setInt16(44 + 2 * i, Math.max(-1, Math.min(1, x / channels.length)) * 32767, true)
    }
    return new Blob([bytes], {
        type: 'audio/wav'
    })
}
async function runJob(send, kind) {
    $('body').innerHTML = '<p id="status">正在准备…</p><progress max="100"></progress><p>请保持本地工作台开启。</p>';
    $('apply').hidden = true;
    $('dismiss').disabled = true;
    $('cancel').disabled = true;
    try {
        const {
            id
        } = await send();
        for (;;) {
            await wait(500);
            const r = await post('job', {
                id
            });
            if (r.state === 'error') throw Error(r.error);
            if (r.state === 'done') {
                commit(r.cues, 0);
                setMode(kind === 'translate' ? 'bilingual' : kind === 'proofread' ? mode : 'original');
                toast('处理完成，共 ' + r.cues.length + ' 条，请复核结果。');
                break
            }
            $('status').textContent = '处理中 · ' + r.progress + '%';
            document.querySelector('progress').value = r.progress
        }
    } catch (e) {
        $('body').innerHTML = '<p>未更改原字幕。</p>';
        $('dismiss').textContent = '关闭';
        throw e
    } finally {
        $('dismiss').disabled = false;
        $('cancel').disabled = false
    }
}
on('recognize', () => {
    if (activeClip && info.ffmpeg) return sourceDialog('speech');
    if (!file) {
        dialog('先导入音视频', '<p>请选一段带有人声的录音或视频。导入后点击「语音识别」，选择语言，再开始转录。</p><p class="note">内置示例为无声画面，已配好双语字幕。</p>', '导入音视频', () => {
            dlg.close();
            $('media').click()
        });
        return
    }
    const opt = info.ffmpeg ? '<option value="extract">提取首个内嵌文字字幕轨</option>' : '';
    dialog('本地语音识别', '<label>处理方式<select id="method"><option value="recognize">Whisper 离线转录</option>' + opt + '</select></label><label id="langLabel">音频语言<select id="lang"><option value="zh">中文</option><option value="auto">自动检测</option><option value="en">英语</option><option value="ja">日语</option><option value="ko">韩语</option><option value="fr">法语</option><option value="de">德语</option><option value="es">西班牙语</option></select></label><p class="note">音视频仅在本机处理。' + (info.ffmpeg ? '已检测到 FFmpeg。' : '浏览器本地解码，文件上限 128 MB。') + (cues.length ? '结果将替换当前字幕，可撤销。' : '') + '</p>', '开始处理', async () => {
        const op = $('method').value,
            lang = $('lang').value;
        if (!info.whisper && op === 'recognize') throw Error('未找到离线语音引擎。请使用完整便携版，或参考 docs/whisper.md。');
        if (file.size > 2048 * 1024 ** 2) throw Error('请选择小于 2 GB 的音视频。');
        await runJob(async () => {
            let source = file;
            if (!info.ffmpeg && !(source instanceof Blob)) {
                const response = await fetch(src);
                if (!response.ok) throw Error('请重新导入本地文件。');
                if (Number(response.headers.get('Content-Length')) > 128 * 1024 ** 2)
                    throw Error('文件超过 128 MB，请先运行 Get-FFmpeg.cmd 配置视频工具并重启。');
                source = await response.blob()
            }
            const f = info.ffmpeg ? source : await decodeWav(source);
            return post('media?op=' + op + '&lang=' + lang + '&ext=' + (info.ffmpeg ? encodeURIComponent(ext(file)) : 'wav'), f)
        }, op)
    });
    $('method').onchange = () => $('langLabel').hidden = $('method').value === 'extract'
});

// Keep dialog preferences for this tab only. A new request always needs fresh consent.
let translationProvider = 'libre', pendingPair = null;
const languageLabels = OnlineTranslation.languages;
const languageChoices = Object.entries(languageLabels)
    .map(([code, label]) => '<option value="' + code + '">' + label + '</option>').join('');
const directionFields = '<div style="display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:end;gap:10px">' +
    '<label>原文语言<select id="sourceLanguage">' + languageChoices + '</select></label>' +
    '<button type="button" id="swapLanguages" title="交换语言" aria-label="交换语言" style="margin-bottom:5px;padding:0 12px;height:42px">⇄</button>' +
    '<label>翻译成<select id="target">' + languageChoices + '</select></label></div>';

function resetTranslationChoice() {
    pendingPair = null
}

function bindDirection(refresh) {
    const source = $('sourceLanguage'), target = $('target');
    const previous = pendingPair || {source: sourceLang, target: targetLang};
    source.value = Object.hasOwn(languageLabels, previous.source) ? previous.source : 'zh';
    target.value = Object.hasOwn(languageLabels, previous.target) && previous.target !== source.value ?
        previous.target : (source.value === 'en' ? 'zh' : 'en');
    const update = () => {
        pendingPair = {source: source.value, target: target.value};
        $('consent').checked = false;
        $('error').textContent = '';
        refresh()
    };
    source.onchange = () => {
        if (source.value === target.value) target.value = pendingPair.source;
        update()
    };
    target.onchange = () => {
        if (target.value === source.value) source.value = pendingPair.target;
        update()
    };
    on('swapLanguages', () => {
        [source.value, target.value] = [target.value, source.value];
        update()
    });
    update()
}

function directionLabel({source, target}) {
    return languageLabels[source] + ' → ' + languageLabels[target]
}

function onlineDialog(service = translationProvider) {
    if (service === 'openai') return ai('translate');
    const myMemory = service === 'mymemory';
    const label = myMemory ? 'MyMemory' : 'LibreTranslate · adminForge';
    const privacy = myMemory ?
        '匿名免费额度每天 5,000 字符。服务方会长期保存提交的文字，并可能与合作方共享。' +
        ' <a href="https://mymemory.translated.net/terms-and-conditions" target="_blank" rel="noreferrer">服务条款</a>' :
        '每批最多 12 段，繁忙时可能限流。' +
        ' <a href="https://adminforge.de/nutzungsbestimmungen" target="_blank" rel="noreferrer">使用条款</a>' +
        ' · <a href="https://adminforge.de/datenschutz" target="_blank" rel="noreferrer">隐私说明</a>';
    const fields = '<label>翻译范围<select id="onlineScope">' +
        '<option value="missing">仅未翻译的字幕</option>' +
        '<option value="current">仅当前一条（第 ' + (idx + 1) + ' 条）</option>' +
        '<option value="all">全部字幕</option></select></label>' +
        '<p class="estimate" id="estimate" aria-live="polite"></p>' +
        '<p class="note">只发送所选字幕的原文和翻译方向，保留原时间轴。请勿发送敏感内容。<br>' + privacy + '</p>' +
        '<label><input type="checkbox" id="consent">同意将原文发送给 ' + label + '</label>';
    let plan;
    dialog('联网翻译', translationService + directionFields + fields, '开始翻译', async () => {
        if (!plan.rows.length) throw Error('当前范围没有可翻译的字幕。');
        if (!$('consent').checked) throw Error('请先确认发送范围并勾选同意。');
        await translateOnline(service, label, plan)
    });
    bindTranslationService(service);
    const refresh = () => {
        const scope = $('onlineScope').value;
        const {source, target} = pendingPair;
        plan = OnlineTranslation.plan(cues, scope, idx, source, target);
        $('consent').checked = false;
        $('error').textContent = '';
        const count = plan.rows.length;
        let summary = directionLabel(plan) + '　' + count + ' 条 · 去重后约 ' + plan.characters + ' 字符';
        if (!count) summary = scope === 'missing' ?
            '没有待补译的' + languageLabels[source] + '字幕。请核对原文语言，或选「全部字幕」重新翻译。' :
            '没有匹配的字幕，请核对原文语言和翻译范围。';
        if (plan.overwritten) summary += '，将更新 ' + plan.overwritten + ' 条已有译文';
        if (count && targetLang !== target && scope !== 'all' && cues.some(c => c.translation.trim()))
            summary += '。如需整片更换语种，请选「全部字幕」。';
        if (myMemory && plan.characters > 5000) summary += '。超过一天的匿名额度，可改选 LibreTranslate。';
        $('estimate').textContent = summary;
        $('apply').disabled = !count
    };
    $('onlineScope').onchange = refresh;
    bindDirection(refresh)
}

async function translateOnline(service, label, plan) {
    let stopping = false;
    $('body').innerHTML = '<p id="status" role="status"></p><progress></progress>' +
        '<p class="note">停止后将保留已完成的译文。请保持工作台开启。</p>' +
        '<button id="stopTranslation">停止</button>';
    $('error').textContent = '';
    $('apply').hidden = true;
    $('cancel').disabled = $('dismiss').disabled = true;
    const bar = $('body').querySelector('progress');
    bar.max = plan.texts.length;
    const progress = done => {
        bar.value = done;
        $('status').textContent = (stopping ? '正在停止' : label + ' · ' + directionLabel(plan)) +
            '　' + done + ' / ' + plan.texts.length + ' 段'
    };
    progress(0);
    on('stopTranslation', () => {
        stopping = true;
        $('stopTranslation').disabled = true;
        $('status').textContent = '正在停止，等待当前请求完成…'
    });
    try {
        const {updates, failure} = await OnlineTranslation.run(plan, service,
            data => post('online', data), () => stopping, progress);
        if (updates.size) {
            commit(cues.map((cue, index) => updates.has(index) ?
                {...cue, translation: updates.get(index)} : cue));
            setLanguagePair(plan.source, plan.target);
            resetTranslationChoice();
            setMode('bilingual')
        }
        const summary = '已翻译 ' + updates.size + ' / ' + plan.rows.length + ' 条字幕。';
        if (failure || updates.size < plan.rows.length) {
            $('body').innerHTML = '<p id="outcome"></p><p class="note">已完成的译文会保留。可先保存项目，稍后选择「仅未翻译的字幕」继续补译。</p>';
            $('outcome').textContent = summary + '其余字幕未改动。';
            $('dismiss').textContent = '关闭';
            throw Error(failure || '已停止翻译。')
        }
        toast(summary + '请核对人名和数字。')
    } finally {
        $('cancel').disabled = $('dismiss').disabled = false
    }
}

const translationService = '<label>翻译服务<select id="service">' +
    '<option value="mymemory">MyMemory · 多语言（免密钥）</option>' +
    '<option value="libre">LibreTranslate · adminForge（免密钥）</option>' +
    '<option value="openai">OpenAI · 多语言（自备密钥，单独计费）</option></select></label>';

function bindTranslationService(service) {
    translationProvider = service;
    $('service').value = service;
    $('service').onchange = e => {
        onlineDialog(e.target.value);
        $('service').focus()
    }
}

function ai(task) {
    const translate = task === 'translate';
    const languages = translate ? translationService + directionFields : '';
    dialog(translate ? '联网翻译' : 'AI 校对', languages + '<label>OpenAI 模型<input id="model" autocomplete="off"></label><label>OpenAI API 密钥<input id="key" type="password" placeholder="仅用于本次请求" autocomplete="off"></label><p class="note">将分批发送 ' + cues.length + ' 条字幕的原文给 OpenAI，不发送音视频。API 单独计费。处理完成后' + (translate ? '覆盖当前译文。' : '更新原文，保留现有译文。') + '可撤销。</p><label><input type="checkbox" id="consent">同意发送字幕并使用我的 API 额度</label>', '开始处理', async () => {
        if (!$('consent').checked) throw Error('请确认授权后再继续。');
        const key = $('key').value.trim();
        if (!key) throw Error('请先输入密钥。');
        const pair = translate ? pendingPair : null;
        const target = pair ? languageLabels[pair.target] : '',
            model = $('model').value.trim();
        if (!model) throw Error('请输入模型名。');
        $('key').value = '';
        await runJob(() => post('ai', {
            cues,
            task,
            target,
            model,
            key,
            consent: true
        }), task);
        if (pair) {
            setLanguagePair(pair.source, pair.target);
            resetTranslationChoice()
        }
    });
    if (translate) {
        bindTranslationService('openai');
        bindDirection(() => {})
    }
    $('model').value = info.model || ''
}
on('translate', () => onlineDialog());
on('proof', () => ai('proofread'));

function canLeave() {
    return !dirty || confirm('未保存的编辑会丢失，确认继续吗？')
}
on('more', () => {
    dialog('项目与工作台', '<div class="menu"><button id="new">新建空白项目</button><button id="example">载入双语示例</button><button id="load">打开已存项目</button><button id="exit">关闭本地工作台</button></div>');
    on('new', () => {
        if (canLeave()) {
            dlg.close();
            reset()
        }
    });
    on('example', async () => {
        if (canLeave()) {
            dlg.close();
            await loadSample()
        }
    });
    on('load', () => {
        dlg.close();
        $('subtitle').click()
    });
    on('exit', async () => {
        if (canLeave()) {
            await post('close');
            dirty = false;
            dlg.close();
            document.body.innerHTML = '<div class="empty">幕语已关闭。可安全关闭此页面。</div>';
            clearInterval(heartbeat)
        }
    })
});
on('help', () => dialog('使用帮助', '<p><b>1　导入视频</b><br>选择同名字幕或视频内的文字轨。只有画面上能看见文字时，选择「识别画面字幕」。也可直接拖入视频和字幕。</p><p><b>2　联网翻译</b><br>选择原文语言和目标语言，核对后确认发送。MyMemory 和 LibreTranslate 免密钥，OpenAI 翻译与校对需自备密钥。请勿发送敏感信息。</p><p><b>3　预览与导出</b><br>用「字幕位置」调节字号和上下顺序。原文已经印在画面上时只叠加译文。点「导出双语视频」生成 MP4，也可以单独导出字幕。</p><p class="note">快捷键　空格播放或暂停，Ctrl+Z 撤销，Ctrl+S 保存项目。项目不含视频。</p>'));
window.addEventListener('keydown', e => {
    if (dlg.open || ['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName)) return;
    if (e.code === 'Space' && e.target.tagName !== 'BUTTON') {
        e.preventDefault();
        toggle()
    }
    if (e.ctrlKey || e.metaKey) {
        const id = ({
            s: 'save',
            z: e.shiftKey ? 'redo' : 'undo',
            y: 'redo'
        })[e.key.toLowerCase()];
        if (id) {
            e.preventDefault();
            $(id).click()
        }
    }
});
window.addEventListener('beforeunload', e => {
    if (dirty || locked) {
        e.preventDefault();
        e.returnValue = ''
    }
});
const heartbeat = setInterval(() => post('ping', {id:activeClip?.id}).catch(() => toast('本地服务已断开，请先保存项目。')), 60000);
(async () => {
    info = await post('info');
    initMovie();
    if (info.initial) await openFiles([], info.initial);
    else await loadSample()
})();
