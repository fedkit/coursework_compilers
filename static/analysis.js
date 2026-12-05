const errorDialog = document.querySelector('#error-dialog');

function showError(message) {
    errorDialog.querySelector('[data-error-message]').textContent = message;
    if (!errorDialog.open) errorDialog.showModal();
}

if (errorDialog.hasAttribute('data-show')) showError(errorDialog.querySelector('[data-error-message]').textContent);

function stepper(panel, onStep) {
    const root = panel.querySelector('[data-stepper]');
    const slider = root.querySelector('input[type="range"]');
    const counter = root.querySelector('[data-step-counter]');
    const description = root.querySelector('[data-step-description]');
    const previous = root.querySelector('[data-step-change="-1"]');
    const next = root.querySelector('[data-step-change="1"]');
    let total = Number(slider.max);
    let value = Number(slider.value);
    let blocked = false;

    function update(step, maximum = total, text = description.textContent) {
        total = maximum;
        value = Math.max(0, Math.min(step, total));
        slider.max = total;
        slider.value = value;
        slider.disabled = blocked || total === 0;
        counter.textContent = `${value} / ${total}`;
        description.textContent = text;
        previous.disabled = blocked || value === 0;
        next.disabled = blocked || value === total;
    }

    function select(step, delay) {
        update(step);
        onStep(value, delay);
    }

    slider.addEventListener('input', () => select(Number(slider.value), 90));
    previous.addEventListener('click', () => select(value - 1, 0));
    next.addEventListener('click', () => select(value + 1, 0));
    return {
        update,
        block(isBlocked) {
            blocked = isBlocked;
            update(value);
        },
    };
}

function tableKey(table, row, column) {
    return JSON.stringify([table, row, column]);
}

function revealChanges(elements) {
    const regions = new Set();
    for (const cell of elements) {
        const region = cell.closest('.table-scroll');
        if (regions.has(region)) continue;
        regions.add(region);
        const bounds = region.getBoundingClientRect();
        const rect = cell.getBoundingClientRect();
        const top = bounds.top + region.querySelector('thead').offsetHeight;
        if (rect.top < top) region.scrollTop += rect.top - top;
        else if (rect.bottom > bounds.bottom) region.scrollTop += rect.bottom - bounds.bottom;
        if (rect.left < bounds.left) region.scrollLeft += rect.left - bounds.left;
        else if (rect.right > bounds.right) region.scrollLeft += rect.right - bounds.right;
    }
}

function mountLRContext(panel) {
    const contextPanel = panel.querySelector('[data-lr-context]');
    if (!contextPanel) return () => {};
    const {rules, states} = JSON.parse(panel.querySelector('[data-lr-items]').textContent);
    const rows = panel.querySelectorAll('[data-lr-row]');

    function stateCard(state, description, isActive) {
        const card = document.createElement('div');
        card.className = 'lr-state';
        const heading = document.createElement('h3');
        heading.textContent = `I${state} · ${description}`;
        const list = document.createElement('ul');
        list.tabIndex = 0;
        list.setAttribute('aria-label', heading.textContent);
        for (const [index, item] of states[state].entries()) {
            const [rule, dot, lookahead] = item;
            const [lhs, rhs] = rules[rule];
            const before = rhs.slice(0, dot).join(' ');
            const after = rhs.slice(dot).join(' ');
            const entry = document.createElement('li');
            entry.classList.toggle('lr-item-active', isActive(item, index));
            const marker = document.createElement('span');
            marker.className = 'lr-dot';
            marker.textContent = '•';
            entry.append(`[${lhs} → ${before ? before + ' ' : ''}`, marker, `${after ? ' ' + after : ''}, ${lookahead}]`);
            list.append(entry);
        }
        card.append(heading, list);
        return card;
    }

    return (context) => {
        for (const [index, row] of rows.entries()) {
            row.classList.toggle('lr-pending', index >= (context ? context.visible ?? states.length : 0));
            row.classList.toggle('lr-current', index === context?.state);
        }
        contextPanel.hidden = !context;
        if (!context) {
            contextPanel.replaceChildren();
            return;
        }
        const {state, item, symbol, target} = context;
        if (target === undefined) {
            contextPanel.replaceChildren(stateCard(state, 'текущее состояние', (_, index) => index === item));
            return;
        }
        const shifted = new Set();
        const source = stateCard(state, 'до перехода', ([rule, dot, lookahead]) => {
            if (rules[rule][1][dot] !== symbol) return false;
            shifted.add(JSON.stringify([rule, dot + 1, lookahead]));
            return true;
        });
        const destination = stateCard(target, 'после перехода', (entry) => shifted.has(JSON.stringify(entry)));
        contextPanel.replaceChildren(source, destination);
    };
}

function mountTableTimelines(root) {
    for (const panel of root.querySelectorAll('[data-timeline]')) {
        const steps = JSON.parse(panel.querySelector('[data-table-steps]').textContent);
        const cells = new Map();
        for (const element of panel.querySelectorAll('[data-table]')) {
            const {table, row, column} = element.dataset;
            cells.set(tableKey(table, row, column), {element, values: []});
        }
        let position = 0;
        let highlighted = [];
        const controls = stepper(panel, (step) => renderStep(step));
        const showLRContext = mountLRContext(panel);

        function apply(changes, forward, touched) {
            for (const [table, row, column, additions] of changes) {
                const cell = cells.get(tableKey(table, row, column));
                if (forward) cell.values.push(...additions);
                else cell.values.length -= additions.length;
                touched.add(cell);
            }
        }

        function renderStep(target, mark = true) {
            const touched = new Set();
            while (position < target) {
                apply(steps[position][1], true, touched);
                position++;
            }
            while (position > target) {
                position--;
                apply(steps[position][1], false, touched);
            }
            for (const {element, values} of touched) {
                element.textContent = values.join(' / ') || 'error';
                element.classList.toggle('table-error', values.length === 0);
                element.classList.toggle('table-rule', values.length === 1);
                element.classList.toggle('conflict', values.length > 1);
            }
            for (const element of highlighted) element.classList.remove('changed-cell');
            const current = steps[target - 1];
            highlighted = mark && current ? current[1].map(([table, row, column]) => cells.get(tableKey(table, row, column)).element) : [];
            for (const element of highlighted) element.classList.add('changed-cell');
            showLRContext(current?.[2]);
            revealChanges(highlighted);
            controls.update(target, steps.length, current?.[0] ?? '');
        }

        renderStep(steps.length, false);
    }
}

function mountTreePlayer(root) {
    const player = root.querySelector('[data-tree-player]');
    if (!player) return () => {};
    const graph = player.querySelector('[data-tree-zoom]');
    const viewport = graph.querySelector('.canvas');
    const stage = graph.querySelector('.graph-stage');
    const select = player.querySelector('#tree-select');
    const initialSize = Number(player.querySelector('input[type="range"]').max);
    const initialRule = player.querySelector('[data-step-description]').textContent;
    let displayed = {index: 0, step: initialSize, total: initialSize, rule: initialRule};
    let request = null;
    let timer;
    const controls = stepper(player, (step, delay) => showTree(displayed.index, step, delay));

    function showTree(index, step, delay = 0) {
        clearTimeout(timer);
        request?.abort();
        const pending = new AbortController();
        request = pending;
        controls.block(step === null);
        timer = setTimeout(async () => {
            const url = new URL(player.dataset.treeUrl, window.location.href);
            url.pathname = url.pathname.replace(/\d+$/, String(index));
            if (step !== null) url.searchParams.set('step', step);
            try {
                const response = await fetch(url, {signal: pending.signal});
                if (!response.ok) {
                    const detail = response.status === 422 ? (await response.json()).error : 'Этот шаг дерева недоступен. Выполни анализ заново.';
                    throw new Error(detail);
                }
                const frame = await response.json();
                if (request !== pending) return;
                const reset = index !== displayed.index;
                const offsetX = viewport.scrollLeft - (viewport.scrollWidth - viewport.clientWidth) / 2;
                const offsetY = viewport.scrollTop - (viewport.scrollHeight - viewport.clientHeight) / 2;
                displayed = {index, step: frame.step, total: frame.total, rule: frame.rule};
                stage.innerHTML = frame.svg;
                graph.dispatchEvent(new CustomEvent('tree-frame', {detail: {reset, offsetX, offsetY}}));
            } catch (error) {
                if (request !== pending) return;
                showError(error instanceof TypeError ? 'Не удалось загрузить шаг дерева.' : error.message);
            } finally {
                if (request === pending) {
                    controls.block(false);
                    controls.update(displayed.step, displayed.total, displayed.rule);
                    if (select) select.value = displayed.index;
                    request = null;
                }
            }
        }, delay);
    }

    select?.addEventListener('change', () => showTree(Number(select.value), null));
    return () => {
        clearTimeout(timer);
        request?.abort();
        request = null;
    };
}

const output = document.querySelector('#analysis-output');
const editor = document.querySelector('.editor');

function mountResults() {
    const stopZoom = mountTreeZoom(output);
    const stopTree = mountTreePlayer(output);
    const stopAmbiguity = mountAmbiguity(output);
    mountTableTimelines(output);
    return () => {
        stopZoom();
        stopTree();
        stopAmbiguity();
    };
}

let disposeResults = mountResults();
editor.addEventListener('submit', async (event) => {
    event.preventDefault();
    const submit = editor.querySelector('button[type="submit"]');
    if (submit.disabled) return;
    submit.disabled = true;
    submit.textContent = 'Выполняем анализ…';
    try {
        const response = await fetch(editor.action, {
            method: 'POST',
            body: new URLSearchParams(new FormData(editor)),
            headers: {'X-Analysis-Fragment': '1'},
        });
        const result = await response.json();
        if (typeof result.html === 'string') {
            disposeResults();
            output.innerHTML = result.html;
            disposeResults = mountResults();
        }
        if (result.error) showError(result.error);
    } catch (error) {
        showError('Не удалось получить результат анализа.');
    } finally {
        submit.disabled = false;
        submit.textContent = 'Выполнить анализ';
    }
});
