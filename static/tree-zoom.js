function mountTreeZoom(root) {
    const observers = [];
    for (const graph of root.querySelectorAll('[data-tree-zoom]')) {
        const viewport = graph.querySelector('.canvas');
        const stage = graph.querySelector('.graph-stage');
        let svg = stage.querySelector('svg');
        const tools = graph.querySelector('.graph-tools');
        if (!tools) continue;

        const reset = tools.querySelector('[data-zoom="reset"]');
        const zoomOut = tools.querySelector('[data-zoom="out"]');
        const zoomIn = tools.querySelector('[data-zoom="in"]');
        const minZoom = .5;
        const maxZoom = 5;
        const padding = Number.parseFloat(getComputedStyle(stage).paddingLeft);
        let zoom = 1;
        let drag = null;
        let fitted = false;

        function setZoom(scale, x, y, center = false) {
            if (!svg) return;
            const frame = viewport.getBoundingClientRect();
            const viewBox = svg.viewBox.baseVal;
            if (!frame.width || !frame.height || !viewBox.width || !viewBox.height) return;
            center ||= !fitted;
            fitted = true;
            x ??= frame.left + frame.width / 2;
            y ??= frame.top + frame.height / 2;
            const before = svg.getBoundingClientRect();
            const fractionX = (x - before.left) / before.width;
            const fractionY = (y - before.top) / before.height;

            zoom = Math.max(minZoom, Math.min(maxZoom, scale));
            const fit = Math.min(
                (frame.width - 2 * padding - 2) / viewBox.width,
                (frame.height - 2 * padding - 2) / viewBox.height,
                2.3,
            );
            const factor = Math.max(.01, fit) * zoom;
            stage.style.paddingInline = `${padding + frame.width / 2}px`;
            stage.style.paddingBlock = `${padding + frame.height / 2}px`;
            svg.style.width = `${viewBox.width * factor}px`;
            svg.style.height = `${viewBox.height * factor}px`;

            if (center) {
                viewport.scrollLeft = (viewport.scrollWidth - viewport.clientWidth) / 2;
                viewport.scrollTop = (viewport.scrollHeight - viewport.clientHeight) / 2;
            } else {
                const after = svg.getBoundingClientRect();
                viewport.scrollLeft += after.left + fractionX * after.width - x;
                viewport.scrollTop += after.top + fractionY * after.height - y;
            }
            reset.textContent = `${Math.round(zoom * 100)}%`;
            reset.setAttribute('aria-label', `Масштаб ${reset.textContent}. Вписать дерево в область`);
            zoomOut.disabled = zoom <= minZoom;
            zoomIn.disabled = zoom >= maxZoom;
        }

        viewport.addEventListener('wheel', (event) => {
            if (!svg || event.ctrlKey || event.deltaY === 0) return;
            event.preventDefault();
            const multiplier = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? viewport.clientHeight : 1;
            const change = Math.max(-180, Math.min(180, event.deltaY * multiplier));
            setZoom(zoom * Math.exp(-change * .0025), event.clientX, event.clientY);
        }, {passive: false});
        viewport.addEventListener('pointerdown', (event) => {
            if (!svg || event.pointerType !== 'mouse' || event.button !== 0) return;
            event.preventDefault();
            viewport.focus({preventScroll: true});
            drag = {id: event.pointerId, x: event.clientX, y: event.clientY,
                    left: viewport.scrollLeft, top: viewport.scrollTop};
            viewport.setPointerCapture(event.pointerId);
            viewport.classList.add('is-dragging');
        });
        viewport.addEventListener('pointermove', (event) => {
            if (drag?.id !== event.pointerId) return;
            viewport.scrollLeft = drag.left + drag.x - event.clientX;
            viewport.scrollTop = drag.top + drag.y - event.clientY;
        });
        viewport.addEventListener('lostpointercapture', () => {
            drag = null;
            viewport.classList.remove('is-dragging');
        });
        zoomOut.addEventListener('click', () => setZoom(zoom / 1.25));
        zoomIn.addEventListener('click', () => setZoom(zoom * 1.25));
        reset.addEventListener('click', () => setZoom(1, undefined, undefined, true));
        graph.addEventListener('tree-frame', (event) => {
            svg = stage.querySelector('svg');
            const {reset: resetFrame, offsetX, offsetY} = event.detail;
            fitted = false;
            showFrame(resetFrame ? 1 : zoom);
            if (fitted && !resetFrame) {
                viewport.scrollLeft += offsetX;
                viewport.scrollTop += offsetY;
            }
        });

        function showFrame(scale) {
            viewport.classList.toggle('is-pannable', Boolean(svg));
            tools.hidden = !svg;
            setZoom(scale, undefined, undefined, true);
        }

        showFrame(1);
        const observer = new ResizeObserver(() => setZoom(zoom));
        observer.observe(viewport, {box: 'border-box'});
        observers.push(observer);
    }
    return () => observers.forEach((observer) => observer.disconnect());
}
