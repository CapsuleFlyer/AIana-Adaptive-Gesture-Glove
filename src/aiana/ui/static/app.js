const names = ['Home', 'Monitor', 'Train', 'Interpret'],
    ids = ['home', 'monitor', 'train', 'interpret'],
    colors = ['#E69F00', '#56B4E9', '#009E73', '#CC79A7', '#F0E442'];
let current = 0,
    paused = false,
    history = [],
    state = {};
const $ = id => document.getElementById(id);
names.forEach((n, i) => {
    const b = document.createElement('button');
    b.textContent = `0${i+1}  ${n}`;
    b.onclick = () => page(i);
    document.querySelector('nav').append(b)
});

function page(i) {
    if ($('interpret-hand')) {
        const instrument=document.querySelector('.instrument');
        if(i===3) $('interpret-hand').append(instrument);
        else if(i===2) $('train').insertBefore(instrument,$('segments'));
        else document.querySelector('main').insertBefore(instrument,$('library').parentElement);
    }
    current = i;
    ids.forEach((id, j) => $(id).hidden = i !== j);
    document.querySelectorAll('nav button').forEach((b, j) => b.classList.toggle('active', i === j));
    $('title').textContent = ['Your hands. Your voice.', 'Inside the signal.', 'Teach a new meaning.', 'Let your hands speak.'][i]
}
async function api(path, body) {
    try {
        const r = await fetch('/api' + path, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: body ? JSON.stringify(body) : undefined
        });
        const data = await r.json();
        if (!r.ok) throw Error(data.detail);
        return data
    } catch (e) {
        $('toast').textContent = e.message;
        setTimeout(() => $('toast').textContent = '', 6000)
    }
}

function el(tag, text, parent) {
    const e = document.createElement(tag);
    e.textContent = text;
    parent?.append(e);
    return e
}
async function library() {
    const data = await (await fetch('/api/gestures')).json();
    $('library').replaceChildren();
    $('simulate').replaceChildren();
    if (!data.some(g => g.name === 'idle')) el('p', 'Teach idle first to recognize relaxed, natural movement.', $('library'));
    for (const g of data) {
        const row = el('div', '', $('library'));
        row.className = 'library-row';
        el('strong', g.name, row);
        el('span', `${g.examples} examples · radius ${g.radius.toFixed(3)} · ${g.action?.phrase||g.action?.action||'No linked action'}`, row);
        const retrain = el('button', 'Retrain', row);
        retrain.onclick = () => {
            page(2);
            $('word').value = g.name
        };
        const del = el('button', 'Delete', row);
        del.onclick = async () => {
            if (confirm(`Delete ${g.name} from the model?`)) {
                await request('/gestures/' + g.name, 'DELETE');
                library()
            }
        };
        const b = el('button', g.name, $('simulate'));
        b.onclick = () => api('/fake/hand', {
            gesture: g.name
        })
    }
    const idle = el('button', 'Relax / idle', $('simulate'));
    idle.onclick = () => api('/fake/hand', {
        gesture: 'idle'
    })
}
async function request(path, method, body) {
    try {
        const r = await fetch('/api' + path, {
            method,
            headers: {
                'Content-Type': 'application/json'
            },
            body: body ? JSON.stringify(body) : undefined
        });
        const data = await r.json();
        if (!r.ok) throw Error(data.detail);
        return data
    } catch (e) {
        $('toast').textContent = e.message;
        setTimeout(() => $('toast').textContent = '', 6000)
    }
}
async function process() {
    $('result').textContent = 'Processing recordings…';
    const r = await api('/process');
    if (!r) return;
    $('result').replaceChildren();
    for (const stage of r.stages) {
        const line = el('p', `✓ ${stage.name} · ${stage.ms.toFixed(2)} ms`, $('result'));
        line.className = 'stage';
        await new Promise(resolve => setTimeout(resolve, 120))
    }
    el('h2', 'Self-test on your own recordings', $('result'));
    for (const g of r.gestures) {
        el('p', `${g.name} · ${g.examples} examples · radius ${g.radius.toFixed(3)} · accuracy ${g.accuracy===null?'needs 2 examples':(100*g.accuracy).toFixed(1)+'%'}`, $('result'));
        const bar = el('progress', '', $('result'));
        bar.max = 1;
        bar.value = 1 / (1 + g.radius);
        if (g.warning) el('p', g.warning, $('result')).className = 'warning'
    }
    library()
}
$('training').onsubmit = async e => {
    e.preventDefault();
    const word = $('word').value;
    const result = await api('/train/start', {
        word,
        reps: state.settings?.reps || 7
    });
    if (result) await request('/gestures/' + word + '/action', 'PUT', $('action-type').value === 'speak' ? {
        type: 'speak',
        phrase: $('phrase').value || word
    } : {
        type: 'laptop',
        action: $('laptop').value,
        needs_confirm: $('confirm-action').checked
    })
};

function trainingState() {
    document.body.classList.toggle('is-capturing',state.mode==='train');
    const session = state.session;
    if (!session) { $('segments').replaceChildren(); $('capture-summary').textContent=''; return; }
    $('capture-summary').textContent=state.state.phase==='FINISHED'?`FINISHED · ${session.reps.filter(r=>r.status==='done').length} saved · ${session.reps.filter(r=>r.status==='failed').length} failed. Select a segment to redo.`:'';
    const key = JSON.stringify(session);
    if ($('segments').dataset.key !== key) {
        $('segments').dataset.key = key;
        $('segments').replaceChildren();
        session.reps.forEach((r, i) => {
            const b = el('button', `${i+1} · ${r.status}${r.status==='failed'?' · '+r.drops+' drops':''}`, $('segments'));
            b.className = r.status;
            b.disabled = !!['train', 'calibrate'].includes(state.mode);
            b.onclick = () => api('/train/redo', {
                rep: i
            });
            b.title = 'Redo repetition ' + (i + 1)
        })
    }
    document.querySelector('.instrument').classList.toggle('capturing', state.mode === 'train' || state.mode === 'calibrate');
    const ctx = $('mini').getContext('2d');
    ctx.clearRect(0, 0, 1000, 130);
    colors.forEach((color, ch) => {
        ctx.beginPath();
        ctx.strokeStyle = color;
        history.forEach((v, i) => {
            const x = i / 125 * 1000,
                y = 125 - v[ch] / 4095 * 120;
            i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
        });
        ctx.stroke()
    })
}
for (let i = 0; i < 5; i++) {
    const r = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    r.id = 'finger' + i;
    r.setAttribute('x', 40 + i * 36);
    r.setAttribute('width', 25);
    r.setAttribute('rx', 12);
    r.setAttribute('fill', colors[i]);
    $('hand').append(r)
}
['Fingers / ADC', 'Accelerometer / g', 'Gyroscope / deg/s'].forEach((label, i) => {
    const a = document.createElement('article');
    const h = document.createElement('h2');
    h.textContent = label;
    const c = document.createElement('canvas');
    c.id = 'chart' + i;
    c.width = 1000;
    c.height = 180;
    a.append(h, c);
    $('charts').append(a)
});
const enabled = Array(11).fill(true),
    channelNames = ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky', 'Ax', 'Ay', 'Az', 'Gx', 'Gy', 'Gz'];
[0, 5, 8].forEach((start, g) => {
    const parent = $('chart' + g).parentElement;
    for (let ch = start; ch < start + (g ? 3 : 5); ch++) {
        const b = el('button', channelNames[ch], parent);
        b.className = 'chip active';
        b.style.color = colors[ch - start];
        b.setAttribute('aria-pressed', 'true');
        b.onclick = () => {
            enabled[ch] = !enabled[ch];
            b.classList.toggle('active', enabled[ch]);
            b.setAttribute('aria-pressed', String(enabled[ch]));
            draw()
        }
    }
});

function draw() {
    for (let g = 0; g < 3; g++) {
        const c = $('chart' + g),
            ctx = c.getContext('2d');
        ctx.clearRect(0, 0, c.width, c.height);
        const start = [0, 5, 8][g],
            count = g ? 3 : 5,
            min = g === 0 ? 0 : g === 1 ? -4 : -500,
            max = g === 0 ? 4095 : g === 1 ? 4 : 500;
        ctx.font = '12px monospace';
        ctx.fillStyle = '#8a93a3';
        for (let j = 0; j < 5; j++) {
            const y = 10 + j * 36;
            ctx.fillText((max - j * (max - min) / 4).toFixed(g === 1 ? 1 : 0), 0, y + 5);
            ctx.strokeStyle = '#262c36';
            ctx.beginPath();
            ctx.moveTo(52, y);
            ctx.lineTo(1000, y);
            ctx.stroke()
        }
        for (let ch = 0; ch < count; ch++) {
            if (!enabled[start + ch]) continue;
            ctx.beginPath();
            ctx.strokeStyle = colors[ch];
            history.forEach((v, j) => {
                const value = v[start + ch] / (g === 1 ? 8192 : g === 2 ? 65.5 : 1);
                const x = 52 + j / 125 * 948,
                    y = 10 + (max - value) / (max - min) * 144;
                j ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
            });
            ctx.stroke()
        }
        ctx.fillStyle = '#8a93a3';
        ctx.fillText('-5 seconds', 52, 178);
        ctx.fillText('now', 960, 178)
    }
}
$('speaker').onchange = () => api('/speech', {
    enabled: $('speaker').checked
});
$('speech-mode').onchange = () => api('/speech', {
    mode: $('speech-mode').value
});
let previousWord = '';

function interpretation() {
    const reason = state.state.reason;
    const word = reason === 'accepted' ? state.state.best_gesture : 'Listening…';
    if (previousWord !== word) {
        $('prediction').textContent = word;
        $('prediction').animate([{
            opacity: 0
        }, {
            opacity: 1
        }], {
            duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 200
        });
        previousWord = word
    }
    $('threshold').style.left = (state.settings.threshold * 100) + '%';
    $('reason').textContent = state.pending ? 'Waiting for confirm' : ({
        idle: 'Idle',
        unfamiliar: 'Unfamiliar movement',
        low_confidence: 'Not confident',
        accepted: 'Listening',
        no_gestures: 'Teach a gesture first'
    })[reason] || 'Listening';
    $('candidates').replaceChildren();
    for (const candidate of state.state.candidates || []) {
        el('p', `${candidate.name} · ${(candidate.probability*100).toFixed(1)}%`, $('candidates'));
        const bar = el('progress', '', $('candidates'));
        bar.max = 1;
        bar.value = candidate.probability
    }
    $('pending').textContent = state.pending ? `${state.pending.name} · ${state.pending.remaining.toFixed(1)}s to confirm` : '';
    $('pending').style.setProperty('--remaining', (state.pending?.remaining || 0) / 5 * 360 + 'deg');
    $('feed').replaceChildren();
    for (const h of state.history || []) el('p', `${h.time.slice(11)} · ${h.word} · ${(h.confidence*100).toFixed(0)}% · ${h.happened}`, $('feed'));
    $('readout').replaceChildren();
    state.raw.forEach((v, i) => {
        const row = el('tr', '', $('readout'));
        el('th', channelNames[i], row);
        el('td', (v / (i < 5 ? 1 : i < 8 ? 8192 : 65.5)).toFixed(i < 5 ? 0 : 2) + (i < 5 ? ' ADC' : i < 8 ? ' g' : ' deg/s'), row)
    });
    const tilt = Math.atan2(state.raw[5], state.raw[7]) * 180 / Math.PI;
    $('hand').style.transform = `rotate(${Math.max(-35,Math.min(35,tilt))}deg)`
}

function connect() {
    const ws = new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.host}/ws`);
    ws.onmessage = e => {
        state = JSON.parse(e.data);
        $('user').textContent = state.user;
        $('connection').textContent = `${state.connected?(state.source==='fake'?'● Fake glove':'● Glove connected'):'Disconnected'} · ${state.rate} Hz · ${state.drops} drops`;
        $('calibration').textContent = state.calibrated ? 'Calibrated · your range is ready' : 'Calibration needed';
        $('phase').textContent = state.state.error || state.state.phase || 'Signal flowing';
        $('rep').textContent = state.state.rep ? `Repetition ${state.state.rep} / ${state.state.reps}` : '';
        for (let i = 0; i < 5; i++) {
            const h = 100 - (state.flex?.[i] || 0) * 65;
            $('finger' + i).setAttribute('height', h);
            $('finger' + i).setAttribute('y', 145 - h)
        }
        $('values').textContent = state.raw.slice(0, 5).map(Math.round).join(' / ');
        if (!paused) {
            history.push(state.raw);
            if (history.length > 125) history.shift();
            draw()
        }
        $('confidence').value = state.state.confidence || 0;
        $('reason').textContent = state.state.reason || '';
        $('simulate').hidden = state.source !== 'fake';
        trainingState();
        interpretation()
    };
    ws.onclose = () => {
        $('connection').textContent = 'Disconnected · reconnecting';
        setTimeout(connect, 1500)
    }
}
document.onkeydown = e => {
    if ($('settings').open || ['INPUT', 'TEXTAREA', 'SELECT', 'BUTTON'].includes(e.target.tagName)) return;
    if ('1234'.includes(e.key)) page(Number(e.key) - 1);
    if (e.code === 'Space') {
        e.preventDefault();
        if (current === 3) api('/interpret/' + (state.mode === 'interpret' ? 'stop' : 'start'));
        if (current === 1) paused = !paused;
        if (current === 2) {
            if (state.mode === 'train') api('/train/cancel');
            else $('training').requestSubmit()
        }
    }
};
page(0);
library();
connect();

async function openSettings() {
    const settings = await (await fetch('/api/settings')).json();
    $('source-setting').value = state.source;
    $('user-setting').value = state.user;
    for (const key of ['threshold', 'reps', 'mode', 'rate']) $(key + '-setting').value = settings[key];
    $('threshold-value').value = Math.round(settings.threshold * 100) + '%';
    $('port-setting').replaceChildren();
    const auto = el('option', 'Auto-detect', $('port-setting'));
    auto.value = '';
    for (const port of await (await fetch('/api/ports')).json()) {
        const option = el('option', port.description + ' · ' + port.port, $('port-setting'));
        option.value = port.port
    }
    $('settings').showModal()
}
$('threshold-setting').oninput = () => $('threshold-value').value = Math.round($('threshold-setting').value * 100) + '%';
$('settings-form').onsubmit = async e => {
    e.preventDefault();
    const settings = {
        threshold: Number($('threshold-setting').value),
        reps: Number($('reps-setting').value),
        mode: $('mode-setting').value,
        rate: Number($('rate-setting').value)
    };
    if (!await request('/settings', 'PUT', settings)) return;
    if ($('user-setting').value !== state.user && !await api('/user', {
            user: $('user-setting').value
        })) return;
    if (!await api('/source', {
            kind: $('source-setting').value,
            port: $('port-setting').value || null
        })) return;
    $('settings').close();
    library()
};

const interpretContent=document.createElement('div');
interpretContent.className='interpret-content';
while($('interpret').firstChild)interpretContent.append($('interpret').firstChild);
const interpretHand=el('div','',$('interpret'));interpretHand.id='interpret-hand';
$('interpret').append(interpretContent);
