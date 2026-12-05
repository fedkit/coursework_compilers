function mountAmbiguity(root) {
    const panel = root.querySelector('[data-ambiguity-panel]');
    if (!panel) return () => {};

    const form = panel.querySelector('.ambiguity-form');
    const submit = form.querySelector('button[type="submit"]');
    const stop = form.querySelector('[data-stop-search]');
    const result = panel.querySelector('.ambiguity-result');
    const status = result.querySelector('[data-ambiguity-status]');
    const viewport = result.querySelector('.variant-list');
    const list = viewport.querySelector('.variant-list-content');
    const jump = result.querySelector('#ambiguity-variant-jump');
    const dialog = panel.querySelector('.variant-dialog');
    const segments = result.querySelector('.variant-segments');
    const previousSegment = segments.querySelector('[data-segment="previous"]');
    const nextSegment = segments.querySelector('[data-segment="next"]');
    const rowHeight = 40;
    const batchSize = 100;
    const segmentSize = 250000;
    let summary = null;
    let segmentStart = 0;
    let segmentEnd = 0;
    let loadedFrom = -1;
    let loadedTo = -1;
    let activeWindow = null;
    let search = null;
    let detail = null;
    let disposed = false;

    async function readJson(url, options) {
        const response = await fetch(url, options);
        if (response.status === 422) throw new Error((await response.json()).error);
        if (!response.ok) throw new Error('Не удалось получить варианты перебора.');
        return response.json();
    }

    function renderRows(offset, variants) {
        const rows = document.createElement('div');
        rows.className = 'variant-window';
        rows.style.top = `${(offset - segmentStart) * rowHeight}px`;
        for (const variant of variants) {
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'variant-row';
            button.classList.toggle('variant-witness', variant.suitable);
            const number = document.createElement('span');
            number.textContent = variant.number;
            const text = document.createElement('code');
            text.textContent = variant.form;
            button.append(number, text);
            button.addEventListener('click', () => openVariant(variant.number));
            rows.append(button);
        }
        list.replaceChildren(rows);
    }

    async function loadWindow() {
        if (disposed || !summary?.total || !viewport.clientHeight) return;
        const first = segmentStart + Math.floor(viewport.scrollTop / rowHeight);
        const last = Math.min(segmentEnd, first + Math.ceil(viewport.clientHeight / rowHeight) + 1);
        if (first >= loadedFrom && last <= loadedTo) return;
        if (activeWindow && first >= activeWindow.offset && last <= activeWindow.offset + batchSize) return;

        activeWindow?.controller.abort();
        const offset = Math.max(segmentStart, first - 20);
        const controller = new AbortController();
        const windowRequest = {offset, controller};
        activeWindow = windowRequest;
        try {
            const page = await readJson(`${summary.url}?offset=${offset}`, {signal: controller.signal});
            if (activeWindow !== windowRequest) return;
            const variants = page.variants.slice(0, segmentEnd - page.offset);
            loadedFrom = page.offset;
            loadedTo = page.offset + variants.length;
            renderRows(page.offset, variants);
        } catch (error) {
            if (activeWindow === windowRequest && !disposed) showError(error.message);
        } finally {
            if (activeWindow === windowRequest) activeWindow = null;
        }
    }

    function showSegment(index, refresh = false) {
        const start = Math.floor(index / segmentSize) * segmentSize;
        if (refresh || start !== segmentStart) {
            activeWindow?.controller.abort();
            activeWindow = null;
            loadedFrom = loadedTo = -1;
            segmentStart = start;
            segmentEnd = Math.min(start + segmentSize, summary.total);
            list.style.height = `${(segmentEnd - segmentStart) * rowHeight}px`;
            list.replaceChildren();
            const range = segments.querySelector('[data-variant-range]');
            range.textContent = `${(segmentStart + 1).toLocaleString('ru-RU')}–${segmentEnd.toLocaleString('ru-RU')}`;
            segments.hidden = summary.total <= segmentSize;
            previousSegment.disabled = segmentStart === 0;
            nextSegment.disabled = segmentEnd === summary.total;
        }
        viewport.scrollTop = (index - segmentStart) * rowHeight;
        loadWindow();
    }

    function showSummary(data) {
        summary = data;
        const conclusion = data.ambiguous ? 'Неоднозначность доказана.' : 'В просмотренных вариантах неоднозначность не найдена.';
        const limit = data.stopped ? ' Перебор остановлен.' : data.limited ? ' Достигнут лимит вариантов.' : '';
        status.className = `status ${data.ambiguous ? 'success' : 'warning'}`;
        status.textContent = `${conclusion}${limit} Просмотрено ${data.total.toLocaleString('ru-RU')} вариантов.`;
        result.hidden = false;
        jump.max = data.total;
        jump.value = data.total ? 1 : '';
        jump.disabled = !data.total;
        result.querySelector('[data-variant-jump]').disabled = !data.total;
        viewport.hidden = !data.total;
        showSegment(0, true);
    }

    async function openVariant(number) {
        detail?.abort();
        const controller = new AbortController();
        detail = controller;
        const answer = dialog.querySelector('[data-variant-result]');
        const variantForm = dialog.querySelector('[data-variant-form]');
        const reason = dialog.querySelector('[data-variant-reason]');
        const rules = dialog.querySelector('.variant-rules');
        dialog.querySelector('h2').textContent = `Вариант № ${number}`;
        answer.className = 'status';
        answer.textContent = 'Загрузка…';
        variantForm.textContent = '';
        reason.textContent = '';
        rules.hidden = true;
        rules.open = false;
        dialog.showModal();
        try {
            const variant = await readJson(`${summary.url}?variant=${number}`, {signal: controller.signal});
            if (detail !== controller || !dialog.open) return;
            answer.className = `status ${variant.suitable ? 'success' : 'warning'}`;
            answer.textContent = variant.suitable ? 'Подходит' : 'Не подходит';
            variantForm.textContent = variant.form;
            reason.textContent = variant.reason;
            rules.querySelector('ol').replaceChildren(...variant.rules.map((rule) => {
                const item = document.createElement('li');
                item.textContent = rule;
                return item;
            }));
            rules.hidden = variant.rules.length === 0;
        } catch (error) {
            if (detail === controller && dialog.open && !disposed) answer.textContent = error.message;
        }
    }

    function stopRequest() {
        return fetch(form.action + '/stop', {method: 'POST', keepalive: true});
    }

    function stopOnExit() {
        if (submit.disabled) stopRequest().catch(() => {});
    }

    window.addEventListener('pagehide', stopOnExit);
    stop.addEventListener('click', async () => {
        stop.disabled = true;
        try {
            const response = await stopRequest();
            if (!response.ok) showError('Не удалось остановить перебор.');
        } catch {
            showError('Не удалось остановить перебор.');
        } finally {
            stop.disabled = false;
        }
    });
    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        if (submit.disabled) return;
        search = new AbortController();
        submit.disabled = true;
        stop.hidden = false;
        submit.textContent = 'Идёт перебор…';
        try {
            const data = await readJson(form.action, {
                method: 'POST', body: new URLSearchParams(new FormData(form)), signal: search.signal,
            });
            if (!disposed) showSummary(data);
        } catch (error) {
            if (!disposed) showError(error.message);
        } finally {
            submit.disabled = false;
            stop.hidden = true;
            submit.textContent = 'Искать неоднозначность';
        }
    });
    viewport.addEventListener('scroll', loadWindow, {passive: true});
    const observer = new ResizeObserver(loadWindow);
    observer.observe(viewport);
    function jumpToVariant() {
        if (!jump.reportValidity() || !Number.isInteger(jump.valueAsNumber)) return;
        showSegment(jump.valueAsNumber - 1);
    }
    previousSegment.addEventListener('click', () => showSegment(segmentStart - segmentSize));
    nextSegment.addEventListener('click', () => showSegment(segmentEnd));
    result.querySelector('[data-variant-jump]').addEventListener('click', jumpToVariant);
    jump.addEventListener('keydown', (event) => {
        if (event.key === 'Enter') jumpToVariant();
    });

    const saved = JSON.parse(panel.querySelector('[data-ambiguity-result]').textContent);
    if (saved) showSummary(saved);
    return () => {
        disposed = true;
        window.removeEventListener('pagehide', stopOnExit);
        observer.disconnect();
        activeWindow?.controller.abort();
        search?.abort();
        detail?.abort();
    };
}
