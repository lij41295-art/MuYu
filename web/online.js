'use strict';

// The request queue stays in the tab. Only distinct text segments are sent.
const OnlineTranslation = (() => {
    const languages = Object.freeze({
        zh: '简体中文', 'zh-Hant': '繁体中文', en: '英语', ja: '日语', ko: '韩语',
        fr: '法语', de: '德语', es: '西班牙语', it: '意大利语', pt: '葡萄牙语',
        ru: '俄语', vi: '越南语', tr: '土耳其语'
    });
    const cjk = code => code === 'zh' || code === 'zh-Hant' || code === 'ja';

    // Avoid sending unrelated standalone lines such as phone numbers, symbols
    // and an English second line in a Chinese source file.
    function script(code) {
        switch (code) {
            case 'zh':
            case 'zh-Hant': return /\p{Script=Han}/u;
            case 'ja': return /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}]/u;
            case 'ko': return /[\p{Script=Hangul}\p{Script=Han}]/u;
            case 'ru': return /\p{Script=Cyrillic}/u;
            default: return /\p{Script=Latin}/u
        }
    }
    const utf8 = new TextEncoder();

    function segments(line) {
        if (utf8.encode(line).length <= 500) return [line];
        const parts = [];
        let part = '', bytes = 0, boundary = 0;
        for (const ch of line) {
            const width = utf8.encode(ch).length;
            while (bytes + width > 500) {
                const end = boundary || part.length;
                parts.push(part.slice(0, end).trim());
                part = part.slice(end);
                bytes = utf8.encode(part).length;
                boundary = 0
            }
            part += ch;
            bytes += width;
            if (/[\s。！？；，、,.!?;…]/.test(ch)) boundary = part.length
        }
        parts.push(part.trim());
        return parts.filter(Boolean)
    }

    function plan(cues, scope, current, source = 'zh', target = 'en') {
        if (!Object.hasOwn(languages, source) || !Object.hasOwn(languages, target) || source === target) {
            throw Error('请选择两个不同的语种。')
        }
        const relevant = script(source);
        const rows = [], unique = new Set();
        let overwritten = 0;
        cues.forEach((cue, index) => {
            if (scope === 'current' && index !== current) return;
            if (scope === 'missing' && cue.translation.trim()) return;
            if (!relevant.test(cue.text)) return;
            const lines = cue.text.split(/[\r\n\u0085\u2028\u2029]+/u)
                .map(line => line.trim()).filter(Boolean).map(segments);
            for (const line of lines)
                for (const part of line)
                    if (relevant.test(part)) unique.add(part);
            rows.push({index, lines});
            if (cue.translation.trim()) overwritten++
        });
        const texts = [...unique];
        const characters = texts.reduce((total, part) => total + [...part].length, 0);
        return {rows, texts, characters, overwritten, source, target}
    }

    // A cue is replaced only after every one of its segments has succeeded.
    async function run(plan, service, send, stopping, progress) {
        const {source, target} = plan;
        const relevant = script(source);
        const batch = service === 'libre' ? 12 : 1;
        const results = new Map(), updates = new Map();
        let failure = '';
        for (let offset = 0; offset < plan.texts.length && !stopping(); offset += batch) {
            const texts = plan.texts.slice(offset, offset + batch);
            try {
                const {translations} = await send({service, source, target, texts, consent: true});
                if (!Array.isArray(translations) || translations.length !== texts.length ||
                    translations.some(t => typeof t !== 'string' || !t.trim())) {
                    throw Error('返回的译文不完整，请稍后再试。')
                }
                texts.forEach((text, i) => {
                    // Preserve full-width punctuation for Chinese and Japanese subtitles.
                    let value = translations[i].trim();
                    if (!cjk(target)) value = value.replace(/([.!?])。$/u, '$1')
                        .replace(/。$/u, '.').replace(/！$/u, '!').replace(/？$/u, '?');
                    results.set(text, value)
                });
                progress(results.size)
            } catch (e) {
                failure = e.message || '翻译中断。';
                break
            }
        }
        for (const {index, lines} of plan.rows) {
            if (lines.some(line => line.some(part => relevant.test(part) && !results.has(part)))) continue;
            const separator = cjk(target) ? '' : ' ';
            const translation = lines.map(line => line.map(part => results.get(part) ?? part).join(separator)).join('\n');
            if (translation.length >= 20000) {
                failure ||= '个别译文过长，请拆分该条字幕后再翻译。';
                continue
            }
            updates.set(index, translation)
        }
        return {updates, failure}
    }

    return {languages, plan, run}
})();

if (typeof module !== 'undefined') module.exports = OnlineTranslation;
