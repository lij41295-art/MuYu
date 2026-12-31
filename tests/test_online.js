'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {plan, run, languages} = require('../web/online.js');

const cue = (text, translation = '') => ({text, translation});
const neverStop = () => false;
const noop = () => {};

test('scope filters blanks and English while protecting existing translations', () => {
    const cues = [cue(' \n'), cue('早上好', 'Morning!'), cue('English'), cue('再见', '  ')];
    const missing = plan(cues, 'missing', 1);
    assert.deepEqual(missing.texts, ['再见']);
    assert.equal(missing.overwritten, 0);
    const current = plan(cues, 'current', 1);
    assert.deepEqual(current.texts, ['早上好']);
    assert.equal(current.overwritten, 1);
    assert.deepEqual(plan(cues, 'all', 1).rows.map(row => row.index), [1, 3]);
});

test('send repeated Chinese segments once, preserving English lines and cue indices', async () => {
    const job = plan([cue('你好。'), cue(''), cue(' Intro\r\n你好。\n\n欢迎来北京！')], 'all', 0);
    const requests = [];
    const {updates, failure} = await run(job, 'mymemory', async body => {
        requests.push(body);
        return {translations: [requests.length === 1 ? 'Hello。' : 'Welcome to Beijing！']};
    }, neverStop, noop);
    assert.equal(failure, '');
    assert.deepEqual(requests, [
        {service: 'mymemory', source: 'zh', target: 'en', texts: ['你好。'], consent: true},
        {service: 'mymemory', source: 'zh', target: 'en', texts: ['欢迎来北京！'], consent: true}
    ]);
    assert.deepEqual([...updates], [[0, 'Hello.'], [2, 'Intro\nHello.\nWelcome to Beijing!']]);
});

test('select a non-Chinese source and keep target punctuation', async () => {
    const original = [cue('Good morning!'), cue('2026'), cue('???'), cue('おはよう')];
    const job = plan(original, 'all', 0, 'en', 'ja');
    const {updates, failure} = await run(job, 'libre', async body => {
        assert.deepEqual(body, {service: 'libre', source: 'en', target: 'ja', texts: ['Good morning!'], consent: true});
        return {translations: ['おはよう！']}
    }, neverStop, noop);
    assert.equal(failure, '');
    assert.deepEqual([...updates], [[0, 'おはよう！']]);
    assert.equal(original[0].translation, '')
});

test('all listed source scripts work, including kana-only lines, and invalid directions fail before sending', () => {
    const samples = {
        zh: '早上好', 'zh-Hant': '開門', en: 'Welcome', ja: 'ありがとう', ko: '안녕하세요',
        ru: 'Спасибо', fr: 'Voilà', de: 'Über', es: '¡Hola!', it: 'Ciao', pt: 'Olá', vi: 'Cảm ơn', tr: 'İyi'
    };
    assert.deepEqual(Object.keys(samples).sort(), Object.keys(languages).sort());
    for (const [source, text] of Object.entries(samples)) {
        const job = plan([cue(text)], 'all', 0, source, source === 'en' ? 'zh' : 'en');
        assert.deepEqual(job.texts, [text]);
        assert.throws(() => plan([cue(text)], 'all', 0, source, source))
    }
    assert.throws(() => plan([cue('你好')], 'all', 0, 'zh', '__proto__'))
});

test('UTF-8 splitting preserves whole characters even after a short punctuation prefix', () => {
    for (const text of ['中'.repeat(166) + 'AB', 'a,' + '中'.repeat(166) + '𠀀', '天气晴。'.repeat(150)]) {
        const parts = plan([cue(text)], 'all', 0).rows[0].lines[0];
        assert.equal(parts.join(''), text);
        for (const part of parts) {
            assert.ok(Buffer.byteLength(part) <= 500);
            assert.equal(Buffer.from(part).toString(), part);
        }
    }
});

test('LibreTranslate batches at most 12 distinct segments and reports cumulative progress', async () => {
    const job = plan(Array.from({length: 25}, (_, i) => cue('第' + i)), 'missing', 0);
    const batches = [], progress = [];
    const {updates, failure} = await run(job, 'libre', async ({texts}) => {
        batches.push(texts.length);
        return {translations: texts.map(text => text.replace('第', 'Line '))};
    }, neverStop, count => progress.push(count));
    assert.equal(failure, '');
    assert.deepEqual(batches, [12, 12, 1]);
    assert.deepEqual(progress, [12, 24, 25]);
    assert.equal(updates.size, 25);
    assert.equal(updates.get(12), 'Line 12');
});

for (const scenario of ['network error', 'incomplete response', 'user stop']) {
    test(scenario + ' keeps only complete cues and sends no further segments', async () => {
        const job = plan([cue('你好'), cue('你好\n再见', 'Old'), cue('最后')], 'all', 0);
        let requests = 0;
        const {updates, failure} = await run(job, 'mymemory', async () => {
            if (++requests === 1) return {translations: ['Hello']};
            if (scenario === 'network error') throw new Error('offline');
            return {translations: []};
        }, () => scenario === 'user stop' && requests > 0, noop);
        assert.equal(requests, scenario === 'user stop' ? 1 : 2);
        assert.equal(Boolean(failure), scenario !== 'user stop');
        assert.deepEqual([...updates], [[0, 'Hello']]);
    });
}
