/* Offline signal studio: one live socket, time-based canvases, page-owned components. */
const $ = id => document.getElementById(id);
const colors = ['#E69F00', '#56B4E9', '#009E73', '#CC79A7', '#F0E442'];
const channelNames = ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky', 'Ax', 'Ay', 'Az', 'Gx', 'Gy', 'Gz'];
const pages = ['home', 'monitor', 'train', 'interpret'];
let current = 0,
    state = {},
    samples = [],
    paused = false,
    pauseTime = 0;
let actionType = 'speak',
    gestures = [],
    processing = false,
    redoMode = false;
let toastTimer, lastCalibration = null,
    lastSessionKey = '',
    lastHistoryKey = '',
    lastWord = '',
    lastError = '';
const enabled = Array(11).fill(true),
    flexDisplay = Array(5).fill(0);
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');

function el(tag, text, parent, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    parent?.append(node);
    return node;
}

function showToast(message) {
    $('toast').textContent = message;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => $('toast').textContent = '', 6000);
}
async function request(path, method = 'GET', body) {
    try {
        const response = await fetch('/api' + path, {
            method,
            headers: {
                'Content-Type': 'application/json'
            },
            body: body === undefined ? undefined : JSON.stringify(body)
        });
        const result = await response.json();
        if (!response.ok) throw Error(typeof result.detail === 'string' ? result.detail : 'Please check the entered values.');
        return result;
    } catch (error) {
        showToast(error.message);
        return null;
    }
}
const api = (path, body) => request(path, 'POST', body);
pages.forEach((name, i) => {
    const button = el('button', `0${i + 1}  ${name[0].toUpperCase() + name.slice(1)}`, document.querySelector('nav'));
    button.onclick = () => page(i);
});

function page(i) {
    current = i;
    pages.forEach((id, j) => $(id).hidden = i !== j);
    document.querySelectorAll('nav button').forEach((button, j) => {
        button.classList.toggle('active', i === j);
        if (i === j) button.setAttribute('aria-current', 'page');
        else button.removeAttribute('aria-current');
    });
    $('title').textContent = ['Your hands. Your voice.', 'Inside the signal.', 'Teach a new meaning.', 'Let your hands speak.'][i];
}
/* Custom keyboard-accessible selects. No platform popup or hidden native select. */
const selects = new Map();

function makeSelect(id, options, initial) {
    const host = $(id);
    host.classList.add('select');
    const trigger = el('button', '', host, 'select-trigger');
    trigger.type = 'button';
    trigger.setAttribute('role', 'combobox');
    trigger.setAttribute('aria-label', host.getAttribute('aria-label') || host.getAttribute('aria-labelledby') || id);
    trigger.setAttribute('aria-expanded', 'false');
    trigger.setAttribute('aria-haspopup', 'listbox');
    const label = el('span', '', trigger);
    const list = el('div', '', host, 'select-list');
    list.id = id + '-list';
    list.setAttribute('role', 'listbox');
    list.hidden = true;
    trigger.setAttribute('aria-controls', list.id);
    let value = initial;
    const control = {
        get value() {
            return value;
        },
        set value(next) {
            value = String(next);
            const match = control.options.find(option => option[0] === value);
            label.textContent = match?.[1] || value || 'Auto-detect';
            list.querySelectorAll('button').forEach(button => button.setAttribute('aria-selected', String(button.dataset.value === value)));
        },
        options: [],
        close() {
            list.hidden = true;
            trigger.setAttribute('aria-expanded', 'false');
        },
        open() {
            selects.forEach(other => other.close());
            list.hidden = false;
            trigger.setAttribute('aria-expanded', 'true');
            (list.querySelector('[aria-selected=true]') || list.firstChild)?.focus();
        },
        setOptions(next) {
            control.options = next;
            list.replaceChildren();
            next.forEach(([key, text]) => {
                const button = el('button', text, list);
                button.type = 'button';
                button.dataset.value = key;
                button.setAttribute('role', 'option');
                button.tabIndex = -1;
                button.onclick = () => {
                    control.value = key;
                    control.close();
                    trigger.focus();
                    host.dispatchEvent(new Event('change'));
                };
            });
            control.value = value;
        }
    };
    trigger.onclick = () => list.hidden ? control.open() : control.close();
    host.onkeydown = event => {
        if (event.key === 'Escape') {
            control.close();
            trigger.focus();
            event.stopPropagation();
        }
        if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) {
            event.preventDefault();
            if (list.hidden) {
                control.open();
                return;
            }
            const options = [...list.children],
                index = options.indexOf(document.activeElement);
            const next = event.key === 'Home' ? 0 : event.key === 'End' ? options.length - 1 : (index + (event.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
            options[next]?.focus();
        }
        if (event.key === 'Tab') control.close();
    };
    control.setOptions(options);
    selects.set(id, control);
    return control;
}
document.addEventListener('click', event => {
    if (!event.target.closest('.select')) selects.forEach(control => control.close());
});
const outputOptions = [
    ['speakers', 'Computer speakers'],
    ['mic', 'Virtual microphone']
];
makeSelect('laptop', [
    ['scroll_down', 'Scroll down'],
    ['scroll_up', 'Scroll up'],
    ['ctrl+tab', 'Next tab'],
    ['alt+f4', 'Close window'],
    ['space', 'Play / pause']
], 'scroll_down');
makeSelect('speech-mode', outputOptions, 'speakers');
makeSelect('mode-setting', outputOptions, 'speakers');
makeSelect('source-setting', [
    ['fake', 'Fake glove'],
    ['serial', 'Serial glove']
], 'fake');
makeSelect('port-setting', [
    ['', 'Auto-detect']
], '');
const switchOn = id => $(id).getAttribute('aria-checked') === 'true';

function setSwitch(id, on) {
    $(id).setAttribute('aria-checked', String(on));
}
$('confirm-action').onclick = () => setSwitch('confirm-action', !switchOn('confirm-action'));
$('speaker').onclick = async () => {
    const result = await api('/speech', {
        enabled: !switchOn('speaker')
    });
    if (result) setSwitch('speaker', result.enabled);
};
$('speech-mode').onchange = () => api('/speech', {
    mode: selects.get('speech-mode').value
});

function setAction(type) {
    actionType = type;
    $('phrase-field').hidden = type !== 'speak';
    $('laptop-field').hidden = type !== 'laptop';
    $('speak-choice').setAttribute('aria-pressed', String(type === 'speak'));
    $('laptop-choice').setAttribute('aria-pressed', String(type === 'laptop'));
}
async function library() {
    const result = await request('/gestures');
    if (!result) return;
    gestures = result;
    document.querySelectorAll('.library-count').forEach(node => node.textContent = `${gestures.length} taught`);
    document.querySelectorAll('.library').forEach(container => {
        container.replaceChildren();
        if (!gestures.some(g => g.name === 'idle')) el('p', 'Teach idle first to recognize relaxed, natural movement.', container);
        if (!gestures.length) el('p', 'Your library starts with a movement. Calibrate, then teach your first gesture.', container);
        gestures.forEach(g => {
            const row = el('div', '', container, 'library-row');
            el('strong', g.name, row);
            el('span', `${g.examples} examples · radius ${g.radius.toFixed(3)} · ${g.action?.phrase || g.action?.action || 'No linked action'}`, row, 'description');
            const retrain = el('button', 'Retrain', row);
            retrain.onclick = () => {
                page(2);
                $('word').value = g.name;
                $('word').focus();
            };
            const remove = el('button', 'Delete', row, 'destructive');
            remove.onclick = async () => {
                if (confirm(`Delete ${g.name} from the model?`)) {
                    await request('/gestures/' + g.name, 'DELETE');
                    library();
                }
            };
        });
    });
    $('simulate').replaceChildren();
    [...new Set([...gestures.map(g => g.name), 'idle'])].forEach(name => {
        const button = el('button', name, $('simulate'));
        button.onclick = async () => {
            if (await api('/fake/hand', {
                    gesture: name
                })) $('simulate').querySelectorAll('button').forEach(b => b.classList.toggle('active', b === button));
        };
    });
}
$('training').onsubmit = async event => {
    event.preventDefault();
    const button = $('start-training');
    button.disabled = true;
    try {
        const word = $('word').value;
        const result = await api('/train/start', {
            word,
            reps: state.settings?.reps || 7
        });
        if (!result) return;
        $('result').hidden = true;
        redoMode = false;
        await request('/gestures/' + word + '/action', 'PUT', actionType === 'speak' ? {
            type: 'speak',
            phrase: $('phrase').value || word
        } : {
            type: 'laptop',
            action: selects.get('laptop').value,
            needs_confirm: switchOn('confirm-action')
        });
    } finally {
        button.disabled = false;
    }
};

function chooseRedo() {
    redoMode = !redoMode;
    $('redo-hint').hidden = !redoMode;
    $('segments').classList.toggle('redo-mode', redoMode);
    $('segments').querySelector('button')?.focus();
}
async function discardSession() {
    if (await api('/train/discard')) {
        $('result').hidden = true;
        redoMode = false;
        $('redo-hint').hidden = true;
    }
}

function trainingState() {
    const session = state.session?.word ? state.session : null;
    const capturing = state.mode === 'train';
    $('capture').hidden = !session;
    $('form-note').hidden = !capturing;
    $('start-training').hidden = capturing;
    $('start-training').textContent = `Start training (${state.settings?.reps || 7} reps)`;
    $('training').querySelectorAll('input,button').forEach(node => node.disabled = capturing);
    $('start-training').classList.toggle('primary', !session);
    if (!session) {
        lastSessionKey = '';
        return;
    }
    $('capture').classList.toggle('capturing', capturing);
    $('capture').classList.toggle('finished', !capturing);
    $('phase').textContent = capturing ? state.state.phase || 'Rest' : state.state.phase === 'FINISHED' ? 'FINISHED' : 'PAUSED';
    $('rep').textContent = `Rep ${state.state.rep || 1} of ${session.reps.length}`;
    $('capture-summary').textContent = capturing ? session.word : `${session.reps.filter(r => r.status === 'done').length} saved · ${session.reps.filter(r => r.status === 'failed').length} failed`;
    $('cancel-capture').hidden = !capturing;
    for (const id of ['redo', 'discard', 'process']) $(id).hidden = capturing;
    $('process').disabled = processing || !session.reps.some(rep => rep.status === 'done');
    const key = JSON.stringify(session.reps) + capturing;
    if (key !== lastSessionKey) {
        lastSessionKey = key;
        $('segments').replaceChildren();
        $('segments').style.setProperty('--reps', session.reps.length);
        session.reps.forEach((rep, index) => {
            const button = el('button', rep.status === 'failed' ? '↻' : '', $('segments'), rep.status);
            button.disabled = capturing;
            button.setAttribute('aria-label', `Redo repetition ${index + 1}: ${rep.status}${rep.drops ? `, ${rep.drops} dropped samples` : ''}`);
            button.title = button.getAttribute('aria-label');
            button.onclick = async () => {
                if (await api('/train/redo', {
                        rep: index
                    })) {
                    redoMode = false;
                    $('redo-hint').hidden = true;
                    $('segments').classList.remove('redo-mode');
                }
            };
        });
    }
}
async function process() {
    if (processing) return;
    processing = true;
    $('result').hidden = false;
    $('result').textContent = 'Processing recordings…';
    try {
        const result = await api('/process');
        if (!result) {
            $('result').textContent = 'Processing could not complete. Check the message and try again.';
            return;
        }
        $('result').replaceChildren();
        for (const stage of result.stages) {
            el('p', `✓ ${stage.name} · ${stage.ms.toFixed(2)} ms`, $('result'), 'stage');
            if (!reducedMotion.matches) await new Promise(resolve => setTimeout(resolve, 100));
        }
        el('h2', 'Self-test on your own recordings', $('result'));
        result.gestures.forEach(g => {
            const block = el('div', '', $('result'), 'result-gesture'),
                label = el('div', '', block, 'result-label');
            el('strong', g.name, label);
            el('small', `${g.examples} examples · radius ${g.radius.toFixed(3)}`, label);
            el('span', g.accuracy === null ? 'Needs 2 examples' : `${(g.accuracy * 100).toFixed(1)}%`, label);
            const progress = el('progress', '', block);
            progress.max = 1;
            progress.value = 1 / (1 + g.radius);
            progress.setAttribute('aria-label', g.name + ' consistency');
            if (g.warning) el('p', g.warning, block, 'warning');
        });
        library();
    } finally {
        processing = false;
    }
}
/* Each hand owns its SVG. Finger paths share palm attachment points; each has two
   articulated segments, including the side-mounted thumb. Animation uses flex interpolation. */
const svgNS = 'http://www.w3.org/2000/svg';

function svgEl(tag, attrs, parent) {
    const node = document.createElementNS(svgNS, tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    parent.append(node);
    return node;
}
const hands = [...document.querySelectorAll('[data-hand]')].map(host => {
    const svg = svgEl('svg', {
        viewBox: '0 0 280 275',
        class: 'hand-glyph',
        role: 'img',
        'aria-label': 'Live hand: thumb, index, middle, ring and pinky'
    }, host);
    svgEl('path', {
        d: 'M86 135 Q83 126 105 126 L181 130 Q199 131 201 152 L198 192 Q195 220 166 227 L161 240 L113 240 L109 222 Q83 217 80 189 Z',
        class: 'hand-palm'
    }, svg);
    const fingerPaths = colors.map(color => svgEl('path', {
        fill: 'none',
        stroke: color,
        'stroke-width': 19,
        'stroke-linecap': 'round',
        'stroke-linejoin': 'round'
    }, svg));
    const joints = colors.map(() => svgEl('circle', {
        r: 3,
        class: 'joint'
    }, svg));
    svgEl('line', {
        x1: 104,
        y1: 259,
        x2: 176,
        y2: 259,
        class: 'hand-horizon'
    }, svg);
    const tilt = svgEl('circle', {
        cx: 140,
        cy: 259,
        r: 4,
        class: 'tilt-dot'
    }, svg);
    return {
        host,
        paths: fingerPaths,
        joints,
        tilt
    };
});
const fingerGeometry = [
    [88, 181, 33, 27, -57],
    [103, 143, 45, 32, -5],
    [132, 134, 52, 35, 0],
    [161, 140, 46, 32, 4],
    [188, 154, 34, 26, 12]
];

function drawHands() {
    const target = state.flex || [0, 0, 0, 0, 0];
    target.forEach((value, i) => flexDisplay[i] += (Math.max(0, Math.min(1, value)) - flexDisplay[i]) * (reducedMotion.matches ? 1 : .22));
    hands.forEach(hand => {
        if (!hand.host.getClientRects().length) return;
        fingerGeometry.forEach(([x, y, l1, l2, angle], i) => {
            const flex = flexDisplay[i],
                a = (angle + flex * (i === 0 ? 12 : -8)) * Math.PI / 180;
            const first = l1 * (1 - .48 * flex),
                second = l2 * (1 - .18 * flex);
            const x1 = x + Math.sin(a) * first,
                y1 = y - Math.cos(a) * first;
            const bend = a + flex * 150 * Math.PI / 180;
            const x2 = x1 + Math.sin(bend) * second,
                y2 = y1 - Math.cos(bend) * second;
            hand.paths[i].setAttribute('d', `M${x},${y} L${x1},${y1} L${x2},${y2}`);
            hand.joints[i].setAttribute('cx', x1);
            hand.joints[i].setAttribute('cy', y1);
        });
        const raw = state.accel ? [0, 0, 0, 0, 0, ...state.accel] : state.raw || Array(11).fill(0);
        hand.tilt.setAttribute('cx', 140 + Math.max(-32, Math.min(32, Math.atan2(raw[5], raw[7] || 8192) * 38)));
        hand.tilt.setAttribute('cy', 259 + Math.max(-7, Math.min(7, raw[6] / 8192 * 10)));
    });
}
/* Canvas viewport is [now - 5s, now]; timestamps, not sample count, determine x.
   Holding the latest value to the edge avoids a blank tail between socket frames. */
const chartGroups = [
    [0, 1, 2, 3, 4],
    [5, 6, 7],
    [8, 9, 10]
];
chartGroups.forEach((channels, i) => {
    const card = el('article', '', $('charts'), 'chart-card'),
        heading = el('div', '', card, 'chart-heading');
    el('h2', ['Fingers', 'Accelerometer', 'Gyroscope'][i], heading);
    el('span', ['ADC', 'g', 'deg/s'][i], heading);
    const canvas = el('canvas', '', card);
    canvas.id = 'chart' + i;
    canvas.setAttribute('aria-label', ['Fingers', 'Accelerometer', 'Gyroscope'][i] + ' over five seconds');
    const chips = el('div', '', card, 'channel-chips');
    channels.forEach((channel, j) => {
        const button = el('button', '', chips);
        button.setAttribute('aria-pressed', 'true');
        const dot = el('span', '', button, 'channel-dot');
        dot.style.setProperty('--channel', colors[j]);
        button.append(document.createTextNode(channelNames[channel]));
        button.onclick = () => {
            enabled[channel] = !enabled[channel];
            button.setAttribute('aria-pressed', String(enabled[channel]));
        };
    });
});
const readingValues = channelNames.map((name, i) => {
    const tile = el('div', '', $('readout'), 'reading'),
        label = el('div', '', tile, 'reading-name');
    const dot = el('span', '', label, 'channel-dot');
    dot.style.setProperty('--channel', colors[i < 5 ? i : (i - 5) % 3]);
    label.append(document.createTextNode(name));
    const value = el('div', '—', tile, 'reading-value');
    el('div', i < 5 ? 'ADC' : i < 8 ? 'g' : 'deg/s', tile, 'reading-unit');
    return value;
});

function niceStep(range) {
    const rough = Math.max(range, .00001) / 4,
        magnitude = 10 ** Math.floor(Math.log10(rough));
    return [1, 2, 2.5, 5, 10].find(value => value * magnitude >= rough) * magnitude;
}

function drawChart(canvas, channels, now, mini = false) {
    if (!canvas.getClientRects().length) return;
    const width = canvas.clientWidth,
        height = canvas.clientHeight,
        ratio = devicePixelRatio || 1;
    if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
        canvas.width = Math.round(width * ratio);
        canvas.height = Math.round(height * ratio);
    }
    const ctx = canvas.getContext('2d');
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const active = channels.filter(ch => mini || enabled[ch]);
    const visible = samples.filter(sample => sample.t >= now - 5000 && sample.t <= now);
    const divisor = channels[0] < 5 ? 1 : channels[0] < 8 ? 8192 : 65.5;
    let min = Infinity,
        max = -Infinity;
    visible.forEach(sample => active.forEach(ch => {
        const value = sample.raw[ch] / divisor;
        min = Math.min(min, value);
        max = Math.max(max, value);
    }));
    if (!Number.isFinite(min)) {
        min = 0;
        max = 1;
    }
    const pad = Math.max((max - min) * .12, divisor === 1 ? 10 : .01);
    const step = niceStep(max - min + pad * 2),
        low = Math.floor((min - pad) / step) * step,
        high = Math.ceil((max + pad) / step) * step;
    const left = 52,
        right = width - 12,
        top = 14,
        bottom = height - 25;
    ctx.font = '10px JetBrains Mono, monospace';
    ctx.lineWidth = 1;
    for (let value = low; value <= high + step / 2; value += step) {
        const y = bottom - (value - low) / (high - low) * (bottom - top);
        ctx.strokeStyle = '#28313c';
        ctx.beginPath();
        ctx.moveTo(left, y);
        ctx.lineTo(right, y);
        ctx.stroke();
        ctx.fillStyle = '#8a93a3';
        ctx.textAlign = 'right';
        ctx.fillText(value.toFixed(Math.min(4, Math.max(0, Math.ceil(-Math.log10(step))) + (Number.isInteger(step * 10 ** Math.max(0, Math.ceil(-Math.log10(step)))) ? 0 : 1))), left - 8, y + 3);
    }
    for (let seconds = 0; seconds <= 5; seconds++) {
        const x = left + seconds / 5 * (right - left);
        ctx.strokeStyle = '#222b35';
        ctx.beginPath();
        ctx.moveTo(x, top);
        ctx.lineTo(x, bottom);
        ctx.stroke();
        ctx.fillStyle = '#8a93a3';
        ctx.textAlign = seconds === 0 ? 'left' : seconds === 5 ? 'right' : 'center';
        ctx.fillText(seconds === 5 ? 'now' : `${seconds - 5}s`, x, height - 6);
    }
    ctx.save();
    ctx.beginPath();
    ctx.rect(left, top, right - left, bottom - top);
    ctx.clip();
    active.forEach(channel => {
        ctx.beginPath();
        ctx.strokeStyle = colors[channels.indexOf(channel)];
        ctx.lineWidth = mini ? 1.8 : 1.6;
        visible.forEach((sample, i) => {
            const x = right - (now - sample.t) / 5000 * (right - left),
                y = bottom - (sample.raw[channel] / divisor - low) / (high - low) * (bottom - top);
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        });
        if (visible.length) ctx.lineTo(right, bottom - (visible.at(-1).raw[channel] / divisor - low) / (high - low) * (bottom - top));
        ctx.stroke();
    });
    ctx.restore();
}

function togglePause() {
    paused = !paused;
    pauseTime = performance.now();
    $('pause').textContent = paused ? 'Resume' : 'Pause';
}

function resetCharts() {
    samples = [];
    pauseTime = performance.now();
}

function animate(now) {
    drawHands();
    const time = paused ? pauseTime : now;
    if (current === 1) chartGroups.forEach((channels, i) => drawChart($('chart' + i), channels, time));
    if (current === 2 && !$('capture').hidden) drawChart($('mini'), chartGroups[0], time, true);
    requestAnimationFrame(animate);
}

function interpretation() {
    const listening = state.mode === 'interpret';
    $('listen').hidden = listening;
    $('stop-listen').hidden = !listening;
    const reason = state.state.reason,
        pending = state.pending;
    const word = listening && reason === 'accepted' ? state.state.best_gesture : listening ? 'Listening…' : 'Ready to listen';
    if (word !== lastWord) {
        lastWord = word;
        $('prediction').textContent = word;
        if (!reducedMotion.matches) $('prediction').animate([{
            opacity: 0
        }, {
            opacity: 1
        }], {
            duration: 200
        });
    }
    $('reason').textContent = pending ? 'Waiting for confirm' : !listening ? 'Ready' : ({
        idle: 'Idle',
        unfamiliar: 'Unfamiliar movement',
        low_confidence: 'Not confident'
    })[reason] || 'Listening';
    $('reason').className = 'status-chip ' + (pending ? 'pending' : !listening || reason === 'idle' ? 'idle' : ['unfamiliar', 'low_confidence'].includes(reason) ? 'warning' : '');
    $('candidates').replaceChildren();
    if (!listening || !state.state.candidates?.length) el('p', listening ? 'Waiting for a complete movement window…' : 'Start listening to see your closest gestures.', $('candidates'));
    else state.state.candidates.forEach(candidate => {
        const row = el('div', '', $('candidates'), 'candidate'),
            label = el('div', '', row, 'candidate-label');
        el('span', candidate.name, label);
        el('span', `${(candidate.probability * 100).toFixed(1)}%`, label, 'candidate-value');
        const meter = el('div', '', row, 'candidate-meter');
        const fill = el('div', '', meter, 'candidate-fill');
        fill.style.width = `${candidate.probability * 100}%`;
        const marker = el('i', '', meter, 'threshold-marker');
        marker.style.left = `${state.settings.threshold * 100}%`;
        marker.title = `Threshold ${Math.round(state.settings.threshold * 100)}%`;
    });
    $('confirmation').hidden = !pending;
    $('pending').textContent = pending ? pending.remaining.toFixed(1) + 's' : '';
    $('confirmation').setAttribute('aria-label', pending ? `Confirm ${pending.name}` : 'Action confirmation');
    $('pending').title = pending?.name || '';
    $('pending').style.setProperty('--remaining', `${(pending?.remaining || 0) / 5 * 360}deg`);
    setSwitch('speaker', state.settings.enabled);
    selects.get('speech-mode').value = state.settings.mode;
    $('simulation').hidden = state.source !== 'fake';
    const history = (state.history || []).slice(0, 20),
        key = JSON.stringify(history);
    if (key !== lastHistoryKey) {
        lastHistoryKey = key;
        $('feed').replaceChildren();
        if (!history.length) el('p', 'No detections yet. Your words and actions will appear here.', $('feed'));
        history.forEach(entry => {
            const row = el('div', '', $('feed'), 'history-row');
            el('time', entry.time.slice(11), row);
            el('strong', entry.word, row);
            el('span', `${Math.round(entry.confidence * 100)}%`, row, 'history-confidence');
            const outcome = el('span', '', row, 'outcome');
            el('b', /cancel|Error/i.test(entry.happened) ? '×' : /waiting/i.test(entry.happened) ? '◷' : /spoke/i.test(entry.happened) ? '♪' : '✓', outcome);
            outcome.append(document.createTextNode(entry.happened));
        });
    }
}

function connect() {
    const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
    ws.onmessage = event => {
        state = JSON.parse(event.data);
        $('user').textContent = state.user;
        $('connection').textContent = `${state.connected ? state.source === 'fake' ? '● Fake glove' : '● Glove connected' : '● Disconnected'} · ${state.rate} Hz · ${state.drops} drops`;
        $('connection').title = $('connection').textContent;
        $('connection').style.color = state.connected ? state.source === 'fake' ? 'var(--amber)' : 'var(--teal)' : 'var(--red)';
        $('home-signal').textContent = state.connected ? state.calibrated ? 'Calibrated · following your movement' : 'Connected · calibrate to see finger flex' : 'Waiting for the glove';
        $('calibration').textContent = state.calibrated ? 'Your comfortable range is saved.' : 'Capture an open hand and a fist to find your range.';
        const calibrating = state.mode === 'calibrate';
        $('calibrate').hidden = calibrating;
        $('calibrate').disabled = state.mode === 'train';
        $('calibrate').textContent = state.calibrated ? 'Recalibrate glove' : 'Calibrate glove';
        $('calibration-prompt').hidden = !calibrating;
        $('calibration-prompt').textContent = calibrating ? `${state.state.word === 'fist' ? 'Close your fist' : 'Open your hand'} · ${state.state.phase}` : '';
        if (!paused) {
            const t = performance.now();
            samples.push({
                t,
                raw: state.raw
            });
            while (samples.length && samples[0].t < t - 5100) samples.shift();
        }
        state.raw.forEach((value, i) => readingValues[i].textContent = (value / (i < 5 ? 1 : i < 8 ? 8192 : 65.5)).toFixed(i < 5 ? 0 : 2));
        $('stream-stats').textContent = `${state.rate} Hz · ${state.drops} dropped samples`;
        if (lastCalibration !== null && state.calibration_version !== lastCalibration) {
            // A new calibration was just applied: jump the hand to the new range instead of easing
            // from the old one, so the figure visibly updates the moment calibration finishes.
            (state.flex || [0, 0, 0, 0, 0]).forEach((value, i) => flexDisplay[i] = value);
            showToast('Calibration saved. The hand now follows your new range.');
        }
        lastCalibration = state.calibration_version;
        if (!state.state.error) lastError = '';
        else if (state.state.error !== lastError) {
            lastError = state.state.error;
            showToast(lastError);
        }
        trainingState();
        interpretation();
    };
    ws.onclose = () => {
        $('connection').textContent = '● Disconnected · reconnecting';
        setTimeout(connect, 1500);
    };
}
async function openSettings() {
    const settings = await request('/settings');
    if (!settings) return;
    selects.get('source-setting').value = state.source;
    $('user-setting').value = state.user;
    for (const key of ['threshold', 'reps', 'rate']) $(key + '-setting').value = settings[key];
    selects.get('mode-setting').value = settings.mode;
    $('threshold-value').value = Math.round(settings.threshold * 100) + '%';
    const ports = await request('/ports') || [];
    selects.get('port-setting').setOptions([
        ['', 'Auto-detect'], ...ports.map(port => [port.port, `${port.description} · ${port.port}`])
    ]);
    $('settings').showModal();
}
$('threshold-setting').oninput = () => $('threshold-value').value = Math.round($('threshold-setting').value * 100) + '%';
$('settings-form').onsubmit = async event => {
    event.preventDefault();
    if ($('user-setting').value !== state.user && !await api('/user', {
            user: $('user-setting').value
        })) return;
    if (!await request('/settings', 'PUT', {
            threshold: Number($('threshold-setting').value),
            reps: Number($('reps-setting').value),
            mode: selects.get('mode-setting').value,
            rate: Number($('rate-setting').value)
        })) return;
    if (!await api('/source', {
            kind: selects.get('source-setting').value,
            port: selects.get('port-setting').value || null
        })) return;
    $('settings').close();
    library();
    resetCharts();
};
document.addEventListener('keydown', event => {
    if ($('settings').open || ['INPUT', 'TEXTAREA', 'BUTTON'].includes(event.target.tagName)) return;
    if (/^[1-4]$/.test(event.key)) page(Number(event.key) - 1);
    if (event.code === 'Space') {
        event.preventDefault();
        if (current === 1) togglePause();
        if (current === 2) state.mode === 'train' ? api('/train/cancel') : $('training').requestSubmit();
        if (current === 3) api('/interpret/' + (state.mode === 'interpret' ? 'stop' : 'start'));
    }
});
page(0);
library();
connect();
requestAnimationFrame(animate);
