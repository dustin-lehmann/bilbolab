/* extras.js
 *
 * Widgets added on top of the basic set:
 *
 *   ConfirmButtonWidget    a button that needs a second click before it fires   (python: buttons.ConfirmButton)
 *   SparklineNumberWidget  a digital number with a trace of its recent values    (python: number.SparklineNumber)
 *   LogViewerWidget        log entries with level filter and search              (python: log_viewer.LogViewer)
 *   TimelineWidget         events and phases on a scrolling time strip           (python: timeline.Timeline)
 */
import {Widget} from "../objects.js";
import {ButtonWidget} from "./buttons.js";
import {DigitalNumberWidget} from "./text.js";
import {getColor} from "../../helpers.js";


/* === CONFIRM BUTTON =============================================================================================== */
export class ConfirmButtonWidget extends ButtonWidget {

    constructor(id, config = {}) {
        super(id, config);
        // React to every click at once: the button waits for a second, deliberate click anyway. With the normal
        // delay a fast pair of clicks counted as a double click and neither armed nor confirmed the button.
        this.clickDelay = 0;
    }

    // A double or long click must not get around the confirmation; the first click of a pair already armed it
    handleDoubleClick() {
    }

    handleLongClick() {
    }

    handleClick() {
        if (!this._armed) {
            this._arm();
            return;
        }
        this._disarm();
        super.handleClick();
    }

    _arm() {
        this._armed = true;
        const label = this.element.querySelector('.buttonLabel');
        if (label) {
            this._normalText = label.textContent;
            label.textContent = this.configuration.confirm_text || 'Click again to confirm';
        }
        this.element.classList.add('is-armed');
        const seconds = Number(this.configuration.confirm_time) || 3;
        this.element.style.setProperty('--confirm-time', `${seconds}s`);
        clearTimeout(this._armTimer);
        this._armTimer = setTimeout(() => this._disarm(), seconds * 1000);
    }

    _disarm() {
        this._armed = false;
        clearTimeout(this._armTimer);
        if (!this.element) return;
        this.element.classList.remove('is-armed');
        const label = this.element.querySelector('.buttonLabel');
        if (label && this._normalText !== undefined) label.textContent = this._normalText;
    }

    configureElement(element) {
        super.configureElement(element);
        element.classList.add('confirmButton');
        // the label was rebuilt by the button: keep an armed button armed, with the new texts
        if (this._armed) {
            const label = element.querySelector('.buttonLabel');
            if (label) {
                this._normalText = label.textContent;
                label.textContent = this.configuration.confirm_text || 'Click again to confirm';
            }
            element.classList.add('is-armed');
        }
    }
}


/* === SPARKLINE NUMBER ============================================================================================= */
export class SparklineNumberWidget extends DigitalNumberWidget {

    setValue(rawValue) {
        super.setValue(rawValue);
        if (!this.element) return;
        this._current = Number(rawValue);
        // The trace is sampled on a clock, not per update: values that only arrive when they change would
        // otherwise squeeze quiet periods out of the picture.
        if (!this._sampler) {
            this._history = [];
            this._startSampler();
            this._sample();
        } else if (this._samplerPeriod !== this._period()) {
            // sample_period was changed with updateConfig(): restart the clock, keep the trace
            this._startSampler();
        }
    }

    _period() {
        return Math.max(50, Number(this.configuration.sample_period) || 250);
    }

    _startSampler() {
        clearInterval(this._sampler);
        this._samplerPeriod = this._period();
        this._sampler = setInterval(() => this._sample(), this._samplerPeriod);
    }

    _sample() {
        if (!this.element || !this.element.isConnected) return;
        this._history.push(this._current);
        const max = Math.max(2, Number(this.configuration.history) || 120);
        if (this._history.length > max) this._history.splice(0, this._history.length - max);
        this._drawSparkline();
    }

    destroy() {
        clearInterval(this._sampler);
        super.destroy();
    }

    resize() {
        super.resize();
        this._drawSparkline();
    }

    _canvas() {
        if (!this._sparkCanvas && this.element) {
            this.element.classList.add('sparklineNumber');
            this._sparkCanvas = document.createElement('canvas');
            this._sparkCanvas.classList.add('sparkline');
            this.element.insertBefore(this._sparkCanvas, this.element.firstChild);
        }
        return this._sparkCanvas;
    }

    _drawSparkline() {
        const canvas = this._canvas();
        if (!canvas) return;
        const w = canvas.clientWidth, h = canvas.clientHeight;
        if (w === 0 || h === 0) return;
        const dpr = window.devicePixelRatio || 1;
        if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
            canvas.width = Math.round(w * dpr);
            canvas.height = Math.round(h * dpr);
        }
        const ctx = canvas.getContext('2d');
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, w, h);

        const values = this._history || [];
        if (values.length < 2) return;
        const c = this.configuration;
        const lo = Number(c.min_value), hi = Number(c.max_value);
        const span = (hi - lo) || 1;
        const n = Math.max(2, Number(c.history) || 120);
        const pad = 2;
        const x = (i) => w - (values.length - 1 - i) * (w / (n - 1));
        const y = (v) => pad + (1 - Math.min(1, Math.max(0, (v - lo) / span))) * (h - 2 * pad);

        const styles = getComputedStyle(this.element);
        const color = c.sparkline_color ? getColor(c.sparkline_color)
            : (styles.getPropertyValue('--sparkline-color').trim() || 'rgb(91, 155, 220)');

        ctx.beginPath();
        values.forEach((v, i) => (i === 0 ? ctx.moveTo(x(i), y(v)) : ctx.lineTo(x(i), y(v))));
        ctx.lineWidth = 1.5;
        ctx.lineJoin = 'round';
        ctx.strokeStyle = color;
        ctx.globalAlpha = 0.7;
        ctx.stroke();

        if (c.sparkline_fill !== false) {
            ctx.lineTo(x(values.length - 1), h);
            ctx.lineTo(x(0), h);
            ctx.closePath();
            ctx.fillStyle = color;
            ctx.globalAlpha = 0.12;
            ctx.fill();
        }
        ctx.globalAlpha = 1;
    }
}


/* === LOG VIEWER =================================================================================================== */
const LOG_LEVELS = ['debug', 'info', 'warning', 'error'];

export class LogViewerWidget extends Widget {
    constructor(id, data = {}) {
        super(id, data);
        const defaults = {
            title: 'Log',
            max_entries: 500,
            min_level: 'debug',
            show_source: true,
            newest_first: false,
        };
        this.configuration = {...defaults, ...this.configuration};
        this.minLevel = Math.max(0, LOG_LEVELS.indexOf(this.configuration.min_level));
        this.query = '';
        this.count = 0;

        this.element = this.initializeElement();
        this.configureElement(this.element);
        this.assignListeners(this.element);
        for (const entry of (this.data.entries || [])) this.addEntry(entry);
    }

    initializeElement() {
        const el = document.createElement('div');
        el.id = this.id;
        el.classList.add('widget', 'logViewer');

        const bar = document.createElement('div');
        bar.classList.add('logViewer__bar');
        this.titleEl = document.createElement('span');
        this.titleEl.classList.add('logViewer__title');
        bar.appendChild(this.titleEl);

        this.levelButtons = {};
        const levels = document.createElement('div');
        levels.classList.add('logViewer__levels');
        LOG_LEVELS.forEach((level, index) => {
            const button = document.createElement('button');
            button.type = 'button';
            button.classList.add('logViewer__level');
            button.dataset.level = level;
            button.textContent = level;
            button.title = `Show ${level} and above`;
            button.addEventListener('click', () => {
                this.minLevel = index;
                this._applyFilter();
            });
            levels.appendChild(button);
            this.levelButtons[level] = button;
        });
        bar.appendChild(levels);

        this.search = document.createElement('input');
        this.search.type = 'text';
        this.search.classList.add('logViewer__search');
        this.search.placeholder = 'Search…';
        this.search.spellcheck = false;
        this.search.addEventListener('input', () => {
            this.query = this.search.value.trim().toLowerCase();
            this._applyFilter();
        });
        bar.appendChild(this.search);

        this.countEl = document.createElement('span');
        this.countEl.classList.add('logViewer__count');
        bar.appendChild(this.countEl);

        const clear = document.createElement('button');
        clear.type = 'button';
        clear.classList.add('logViewer__clear');
        clear.textContent = 'Clear';
        clear.addEventListener('click', () => {
            this.clearEntries();
            this.callbacks.get('event').call({id: this.id, event: 'cleared', data: {}});
        });
        bar.appendChild(clear);

        this.list = document.createElement('div');
        this.list.classList.add('logViewer__list');

        el.append(bar, this.list);
        return el;
    }

    configureElement(element) {
        super.configureElement(element);
        this.titleEl.textContent = this.configuration.title || '';
        this.titleEl.hidden = !this.configuration.title;
        this._applyFilter();
    }

    /** Called from Python: log.add(...) */
    addEntry(entry) {
        const row = document.createElement('div');
        row.classList.add('logViewer__row');
        row.dataset.level = LOG_LEVELS.includes(entry.level) ? entry.level : 'info';

        const date = new Date((entry.time || Date.now() / 1000) * 1000);
        const time = document.createElement('span');
        time.classList.add('logViewer__time');
        time.textContent = date.toLocaleTimeString([], {hour12: false});
        const level = document.createElement('span');
        level.classList.add('logViewer__tag');
        level.textContent = row.dataset.level;
        row.append(time, level);
        if (this.configuration.show_source && entry.source) {
            const source = document.createElement('span');
            source.classList.add('logViewer__source');
            source.textContent = entry.source;
            row.appendChild(source);
        }
        const text = document.createElement('span');
        text.classList.add('logViewer__text');
        text.textContent = entry.text;
        row.appendChild(text);
        row.dataset.text = `${entry.source || ''} ${entry.text}`.toLowerCase();

        const list = this.list;
        const atEnd = list.scrollTop + list.clientHeight >= list.scrollHeight - 30;
        if (this.configuration.newest_first) {
            list.insertBefore(row, list.firstChild);
        } else {
            list.appendChild(row);
        }
        const max = Number(this.configuration.max_entries) || 500;
        while (list.children.length > max) {
            list.removeChild(this.configuration.newest_first ? list.lastChild : list.firstChild);
        }
        this._filterRow(row);
        this._updateCount();
        if (!this.configuration.newest_first && atEnd) list.scrollTop = list.scrollHeight;
    }

    /** Called from Python: log.clear() */
    clearEntries() {
        this.list.innerHTML = '';
        this._updateCount();
    }

    _filterRow(row) {
        const levelOk = LOG_LEVELS.indexOf(row.dataset.level) >= this.minLevel;
        const textOk = !this.query || row.dataset.text.includes(this.query);
        row.hidden = !(levelOk && textOk);
    }

    _applyFilter() {
        if (!this.list) return;
        LOG_LEVELS.forEach((level, index) => {
            this.levelButtons[level].classList.toggle('is-active', index === this.minLevel);
            this.levelButtons[level].classList.toggle('is-included', index >= this.minLevel);
        });
        for (const row of this.list.children) this._filterRow(row);
        this._updateCount();
    }

    _updateCount() {
        const total = this.list.children.length;
        let shown = 0;
        for (const row of this.list.children) if (!row.hidden) shown++;
        this.countEl.textContent = shown === total ? `${total}` : `${shown} of ${total}`;
    }

    update(data) {
    }

    updateConfig(config) {
        const previousLevel = this.configuration.min_level;
        this.configuration = {...this.configuration, ...config};
        // Python always sends the whole config: only a changed min_level replaces the level the user picked
        if (config && config.min_level !== undefined && config.min_level !== previousLevel) {
            this.minLevel = Math.max(0, LOG_LEVELS.indexOf(this.configuration.min_level));
        }
        this.configureElement(this.element);
    }

    resize() {
    }
}


/* === TIMELINE ===================================================================================================== */
export class TimelineWidget extends Widget {
    constructor(id, data = {}) {
        super(id, data);
        const defaults = {
            title: '',
            window: 60,
            max_items: 200,
            event_color: [0.85, 0.85, 0.9],
            phase_color: [0.36, 0.61, 0.86],
        };
        this.configuration = {...defaults, ...this.configuration};
        this.items = {};          // id -> {item, el}
        this.clockOffset = 0;     // seconds to add to the browser clock to get the backend clock

        this.element = this.initializeElement();
        this.configureElement(this.element);
        this.assignListeners(this.element);

        if (typeof this.data.now === 'number') this.clockOffset = this.data.now - Date.now() / 1000;
        for (const item of (this.data.items || [])) this.addItem(item);
        this._timer = setInterval(() => this._layout(), 200);
        this._layout();
    }

    initializeElement() {
        const el = document.createElement('div');
        el.id = this.id;
        el.classList.add('widget', 'timeline');
        this.titleEl = document.createElement('div');
        this.titleEl.classList.add('timeline__title');
        this.track = document.createElement('div');
        this.track.classList.add('timeline__track');
        this.axis = document.createElement('div');
        this.axis.classList.add('timeline__axis');
        el.append(this.titleEl, this.track, this.axis);
        return el;
    }

    configureElement(element) {
        super.configureElement(element);
        this.titleEl.textContent = this.configuration.title || '';
        this.titleEl.hidden = !this.configuration.title;
        this._buildAxis();
    }

    _now() {
        return Date.now() / 1000 + this.clockOffset;
    }

    _buildAxis() {
        this.axis.innerHTML = '';
        const window = Number(this.configuration.window) || 60;
        const steps = 6;
        for (let i = 0; i <= steps; i++) {
            const tick = document.createElement('span');
            tick.classList.add('timeline__tick');
            const seconds = Math.round(window * (1 - i / steps));
            tick.textContent = seconds === 0 ? 'now' : `-${seconds} s`;
            tick.style.left = `${(i / steps) * 100}%`;
            if (i === 0) tick.dataset.edge = 'left';
            if (i === steps) tick.dataset.edge = 'right';
            this.axis.appendChild(tick);
        }
    }

    /** Called from Python: timeline.event(...) / timeline.start_phase(...) */
    addItem(item) {
        if (typeof item.now === 'number') this.clockOffset = item.now - Date.now() / 1000;
        if (this.items[item.id]) {
            this.updateItem(item);
            return;
        }
        const el = document.createElement('div');
        el.classList.add('timeline__item', `timeline__item--${item.kind}`);
        const label = document.createElement('span');
        label.classList.add('timeline__label');
        label.textContent = item.label;
        el.appendChild(label);
        const fallback = item.kind === 'phase' ? this.configuration.phase_color : this.configuration.event_color;
        el.style.setProperty('--item-color', getColor(item.color || fallback));
        el.title = item.label;
        this.track.appendChild(el);
        this.items[item.id] = {item, el};

        const ids = Object.keys(this.items);
        const max = Number(this.configuration.max_items) || 200;
        for (const id of ids.slice(0, Math.max(0, ids.length - max))) this._remove(id);
        this._layout();
    }

    /** Called from Python when a phase ends */
    updateItem(item) {
        if (typeof item.now === 'number') this.clockOffset = item.now - Date.now() / 1000;
        const entry = this.items[item.id];
        if (!entry) return;
        entry.item = {...entry.item, ...item};
        this._layout();
    }

    /** Called from Python: timeline.clear() */
    clearItems() {
        for (const id of Object.keys(this.items)) this._remove(id);
    }

    _remove(id) {
        const entry = this.items[id];
        if (entry && entry.el.parentNode) entry.el.parentNode.removeChild(entry.el);
        delete this.items[id];
    }

    _layout() {
        if (!this.track) return;
        const window = Number(this.configuration.window) || 60;
        const now = this._now();
        const left = now - window;
        const percent = (t) => ((t - left) / window) * 100;
        for (const [id, {item, el}] of Object.entries(this.items)) {
            const end = item.kind === 'phase' ? (item.end ?? now) : item.start;
            if (end < left) {
                // scrolled out on the left; finished items are gone for good
                if (item.kind === 'event' || item.end !== null) {
                    this._remove(id);
                    continue;
                }
            }
            const a = Math.max(0, percent(item.start));
            el.style.left = `${a}%`;
            if (item.kind === 'phase') {
                el.style.width = `${Math.max(0.4, Math.min(100, percent(end)) - a)}%`;
                el.classList.toggle('is-open', item.end === null || item.end === undefined);
            }
        }
    }

    update(data) {
    }

    updateConfig(config) {
        this.configuration = {...this.configuration, ...config};
        this.configureElement(this.element);
        this._layout();
    }

    resize() {
    }

    destroy() {
        clearInterval(this._timer);
        super.destroy();
    }
}
