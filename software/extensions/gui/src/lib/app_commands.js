/*
 * The command sheet of the app: the CLI as something to tap.
 *
 *   - sets open like folders, a search field finds a command anywhere in the tree
 *   - a command without arguments runs on a tap
 *   - a command with arguments opens a form made from its argument definitions (number pad for numbers, a switch
 *     for flags), shows the line one would type, and runs it
 *   - what was run can be pinned; pinned and recent commands are chips that run again with one tap
 *
 * The Python half is lib/cli_terminal/app_cli.py. Messages to it: {type: 'cli', data: {kind, path, values, request}}.
 */

const STORAGE_KEY = 'bilbolab_app_commands';
const MAX_RECENT = 6;

function element(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = text;
    return el;
}

function quoted(value) {
    const text = String(value);
    return /\s/.test(text) ? `"${text}"` : text;
}

export class AppCommandSheet {

    /**
     * @param {HTMLElement} host   element the sheet is added to
     * @param {function} send      send(data) passes a request to Python
     */
    constructor(host, send) {
        this.host = host;
        this.send = send;
        this.root = null;            // payload of the root command set
        this.path = [];              // names of the sets that are open
        this.command = null;         // {path, definition} while a form is shown
        this.query = '';
        this.editing = false;        // chips show a remove mark
        this.requests = new Map();   // request number -> what was asked
        this.nextRequest = 1;
        this.sheet = null;
        this.store = this._load();
    }

    // === DATA =======================================================================================================
    setCommands(payload) {
        this.root = payload && payload.root ? payload.root : null;
        this.path = this.path.filter((name, index) => !!this._setAt(this.path.slice(0, index + 1)));
        if (this.sheet) this._render();
    }

    get available() {
        return !!this.root;
    }

    _setAt(path) {
        let node = this.root;
        for (const name of path) {
            node = node && node.sets ? node.sets[name] : null;
            if (!node) return null;
        }
        return node;
    }

    _commandAt(path) {
        const set = this._setAt(path.slice(0, -1));
        return set && set.commands ? set.commands[path[path.length - 1]] || null : null;
    }

    _allCommands(node = this.root, path = [], out = []) {
        if (!node) return out;
        for (const [name, definition] of Object.entries(node.commands || {})) out.push({path: [...path, name], definition});
        for (const [name, set] of Object.entries(node.sets || {})) this._allCommands(set, [...path, name], out);
        return out;
    }

    _inputs(definition) {
        return Object.values(definition.inputs || {}).sort((a, b) => (a.position ?? 99) - (b.position ?? 99));
    }

    _load() {
        try {
            const stored = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || '{}');
            return {pinned: stored.pinned || [], recent: stored.recent || [], last: stored.last || {}};
        } catch (e) {
            return {pinned: [], recent: [], last: {}};
        }
    }

    _save() {
        try {
            window.localStorage.setItem(STORAGE_KEY, JSON.stringify(this.store));
        } catch (e) { /* storage not available: pins and recents last until the page is closed */
        }
    }

    _key(entry) {
        return entry.path.join('/') + '|' + JSON.stringify(entry.values || {});
    }

    /** The line one would type for this command and these values. */
    lineFor(path, definition, values) {
        const words = [...path];
        for (const input of this._inputs(definition)) {
            const value = values[input.name];
            if (input.is_flag) {
                if (value) words.push(`--${input.name}`);
            } else if (value !== undefined && value !== null && String(value).trim() !== '') {
                let text = String(value).trim();
                if (input.array_size > 0) {
                    // a list is written [a,b,c]
                    text = '[' + text.replace(/^\[|\]$/g, '').split(',').map(part => part.trim()).join(',') + ']';
                    words.push(`--${input.name} ${text}`);
                    continue;
                }
                if (input.type === 'int' || input.type === 'float') text = text.replace(',', '.');  // decimal comma
                words.push(`--${input.name} ${quoted(text)}`);
            }
        }
        return words.join(' ');
    }

    // === OPEN / CLOSE ===============================================================================================
    get isOpen() {
        return !!this.sheet;
    }

    toggle() {
        if (this.sheet) this.close(); else this.open();
    }

    open() {
        if (this.sheet || !this.root) return;
        this.sheet = element('div', 'app-commands');
        this.host.appendChild(this.sheet);
        this.command = null;
        this.query = '';
        this._render();
    }

    close() {
        if (!this.sheet) return;
        this.sheet.remove();
        this.sheet = null;
    }

    // === RUNNING ====================================================================================================
    run(path, values = {}, {remember = true} = {}) {
        const definition = this._commandAt(path);
        if (!definition) return;
        const request = this.nextRequest++;
        const line = this.lineFor(path, definition, values);
        this.requests.set(request, {path, values, line, remember});
        this.send({kind: 'command', path, values, request});
        this._status('running', line);
    }

    /** A command that worked is offered again: its values fill the form next time, and it joins the recent ones. */
    _remember(path, values) {
        this.store.last[path.join('/')] = values;
        const entry = {path, values};
        const key = this._key(entry);
        if (!this.store.pinned.some(p => this._key(p) === key)) {
            this.store.recent = [entry, ...this.store.recent.filter(r => this._key(r) !== key)].slice(0, MAX_RECENT);
        }
        this._save();
        this._renderQuick();
    }

    /** Answer from Python: {request, ok, text}. */
    onResult(result) {
        const asked = this.requests.get(result.request);
        this.requests.delete(result.request);
        if (asked && asked.remember && result.ok) this._remember(asked.path, asked.values);
        const text = result.text || (result.ok ? 'Done' : 'Failed');
        this._status(result.ok ? 'ok' : 'error', asked ? asked.line : '', text);
    }

    _status(state, line, text = '') {
        if (!this.statusEl) return;
        this.statusEl.dataset.state = state;
        this.statusEl.innerHTML = '';
        if (line) this.statusEl.appendChild(element('div', 'app-commands__status-line', `> ${line}`));
        this.statusEl.appendChild(element('div', 'app-commands__status-text',
            state === 'running' ? 'Running …' : text));
    }

    // === RENDERING ==================================================================================================
    _render() {
        const sheet = this.sheet;
        sheet.innerHTML = '';

        // --- head: back, where we are, search, close ---------------------------------------------------------------
        const head = element('div', 'app-commands__head');
        const back = element('button', 'app-commands__icon-button', '‹');
        back.type = 'button';
        back.setAttribute('aria-label', 'Back');
        const atTop = !this.command && this.path.length === 0 && !this.query;
        back.disabled = atTop;
        back.addEventListener('click', () => this._back());
        head.appendChild(back);

        const title = element('div', 'app-commands__title');
        const crumbs = ['Commands', ...(this.command ? this.command.path : this.path)];
        crumbs.forEach((name, index) => {
            if (index > 0) title.appendChild(element('span', 'app-commands__separator', '›'));
            title.appendChild(element('span', index === crumbs.length - 1 ? 'is-current' : '', name));
        });
        head.appendChild(title);

        const close = element('button', 'app-commands__icon-button', '✕');
        close.type = 'button';
        close.setAttribute('aria-label', 'Close');
        close.addEventListener('click', () => this.close());
        head.appendChild(close);
        sheet.appendChild(head);

        // the search field sits in the head: beside the title on a wide screen, on its own line on a narrow one
        if (!this.command) {
            const search = element('input', 'app-commands__search');
            search.type = 'search';
            search.placeholder = 'Find a command';
            search.value = this.query;
            for (const [name, value] of [['autocorrect', 'off'], ['autocapitalize', 'off'], ['autocomplete', 'off'],
                ['spellcheck', 'false']]) search.setAttribute(name, value);
            search.addEventListener('input', () => {
                this.query = search.value;
                this._renderList();
            });
            head.insertBefore(search, close);
        }

        this.quickEl = element('div', 'app-commands__quick');
        sheet.appendChild(this.quickEl);
        this._renderQuick();

        this.bodyEl = element('div', 'app-commands__body');
        sheet.appendChild(this.bodyEl);
        if (this.command) this._renderForm(); else this._renderList();

        const previous = this.statusEl;
        this.statusEl = element('div', 'app-commands__status');
        if (previous) {
            this.statusEl.dataset.state = previous.dataset.state || '';
            this.statusEl.innerHTML = previous.innerHTML;
        }
        sheet.appendChild(this.statusEl);
    }

    _back() {
        if (this.command) this.command = null;
        else if (this.query) this.query = '';
        else this.path.pop();
        this._render();
    }

    _renderQuick() {
        const box = this.quickEl;
        if (!box) return;
        box.innerHTML = '';
        const entries = [...this.store.pinned.map(e => ({...e, pinned: true})), ...this.store.recent]
            .filter(entry => this._commandAt(entry.path));
        if (!entries.length) {
            box.appendChild(element('div', 'app-commands__quick-hint', 'Commands you ran or pinned appear here, to run again with one tap.'));
            return;
        }

        const strip = element('div', 'app-commands__chips');
        for (const entry of entries) {
            const definition = this._commandAt(entry.path);
            const chip = element('button', 'app-commands__chip' + (entry.pinned ? ' is-pinned' : ''));
            chip.type = 'button';
            if (entry.pinned) chip.appendChild(element('span', 'app-commands__chip-mark', '★'));
            chip.appendChild(element('span', '', this.lineFor(entry.path, definition, entry.values || {})));
            if (this.editing) chip.appendChild(element('span', 'app-commands__chip-remove', '✕'));
            chip.addEventListener('click', () => {
                if (this.editing) {
                    const key = this._key(entry);
                    this.store.pinned = this.store.pinned.filter(p => this._key(p) !== key);
                    this.store.recent = this.store.recent.filter(r => this._key(r) !== key);
                    this._save();
                    this._renderQuick();
                } else {
                    this.run(entry.path, entry.values || {});
                }
            });
            strip.appendChild(chip);
        }
        box.appendChild(strip);

        const edit = element('button', 'app-commands__edit', this.editing ? 'Done' : 'Edit');
        edit.type = 'button';
        edit.addEventListener('click', () => {
            this.editing = !this.editing;
            this._renderQuick();
        });
        box.appendChild(edit);
    }

    _renderList() {
        const body = this.bodyEl;
        body.innerHTML = '';
        const list = element('div', 'app-commands__list');
        const query = this.query.trim().toLowerCase();

        const addCommand = (path, definition, showPath) => {
            const inputs = this._inputs(definition);
            const row = element('button', 'app-commands__row is-command');
            row.type = 'button';
            const text = element('div', 'app-commands__row-text');
            text.appendChild(element('div', 'app-commands__row-name', showPath ? path.join(' ') : path[path.length - 1]));
            if (definition.description) text.appendChild(element('div', 'app-commands__row-note', definition.description));
            row.appendChild(text);
            row.appendChild(element('div', 'app-commands__row-hint', inputs.length ? `${inputs.length} ›` : 'Run'));
            row.addEventListener('click', () => {
                if (inputs.length === 0) {
                    this.run(path);
                } else {
                    this.command = {path, definition};
                    this._render();
                }
            });
            list.appendChild(row);
        };

        if (query) {
            const matches = this._allCommands().filter(({path, definition}) =>
                path.join(' ').toLowerCase().includes(query) || (definition.description || '').toLowerCase().includes(query));
            matches.forEach(({path, definition}) => addCommand(path, definition, true));
            if (!matches.length) list.appendChild(element('div', 'app-commands__empty', 'No command matches.'));
        } else {
            const set = this._setAt(this.path) || this.root;
            for (const [name, child] of Object.entries(set.sets || {})) {
                const row = element('button', 'app-commands__row is-set');
                row.type = 'button';
                const text = element('div', 'app-commands__row-text');
                text.appendChild(element('div', 'app-commands__row-name', name));
                if (child.description) text.appendChild(element('div', 'app-commands__row-note', child.description));
                row.appendChild(text);
                const count = Object.keys(child.commands || {}).length + Object.keys(child.sets || {}).length;
                row.appendChild(element('div', 'app-commands__row-hint', `${count} ›`));
                row.addEventListener('click', () => {
                    this.path.push(name);
                    this._render();
                });
                list.appendChild(row);
            }
            for (const [name, definition] of Object.entries(set.commands || {})) addCommand([...this.path, name], definition, false);
            if (!list.children.length) list.appendChild(element('div', 'app-commands__empty', 'Nothing in this set yet.'));
        }
        body.appendChild(list);
    }

    _renderForm() {
        const {path, definition} = this.command;
        const body = this.bodyEl;
        body.innerHTML = '';
        const form = element('form', 'app-commands__form');
        if (definition.description) form.appendChild(element('div', 'app-commands__form-note', definition.description));

        const remembered = this.store.last[path.join('/')] || {};
        const values = {};
        const preview = element('div', 'app-commands__preview');
        const refresh = () => {
            preview.textContent = '> ' + this.lineFor(path, definition, values);
            const key = this._key({path, values});
            pin.textContent = this.store.pinned.some(p => this._key(p) === key) ? '★ Pinned' : '☆ Pin';
        };

        for (const input of this._inputs(definition)) {
            const field = element('label', 'app-commands__field');
            const head = element('div', 'app-commands__field-head');
            head.appendChild(element('span', 'app-commands__field-name', input.name));
            const required = !input.is_flag && !input.optional && (input.default === null || input.default === undefined);
            head.appendChild(element('span', 'app-commands__field-kind',
                input.is_flag ? 'switch' : (input.array_size > 0 ? `${input.array_size} values` : input.type)
                    + (required ? ', needed' : '')));
            field.appendChild(head);
            if (input.description) field.appendChild(element('div', 'app-commands__field-note', input.description));

            const initial = remembered[input.name] !== undefined ? remembered[input.name]
                : (input.default !== null && input.default !== undefined ? input.default : (input.is_flag ? false : ''));

            if (input.is_flag || input.type === 'bool') {
                values[input.name] = initial === true || initial === 'true';
                const toggle = element('button', 'app-commands__switch');
                toggle.type = 'button';
                toggle.setAttribute('role', 'switch');
                const show = () => {
                    toggle.setAttribute('aria-checked', String(!!values[input.name]));
                    toggle.textContent = values[input.name] ? 'On' : 'Off';
                };
                toggle.addEventListener('click', (event) => {
                    event.preventDefault();
                    values[input.name] = !values[input.name];
                    show();
                    refresh();
                });
                show();
                field.appendChild(toggle);
            } else {
                const numeric = (input.type === 'int' || input.type === 'float') && !(input.array_size > 0);
                values[input.name] = initial === '' ? '' : String(initial);
                const line = element('div', 'app-commands__field-line');
                const box = element('input', 'app-commands__input');
                box.type = 'text';
                box.value = values[input.name];
                if (numeric) box.setAttribute('inputmode', input.type === 'int' ? 'numeric' : 'decimal');
                for (const [name, value] of [['autocorrect', 'off'], ['autocapitalize', 'off'], ['autocomplete', 'off'],
                    ['spellcheck', 'false']]) box.setAttribute(name, value);
                box.placeholder = input.array_size > 0 ? `${input.array_size} values, separated by commas`
                    : (required ? 'needed' : 'optional');
                box.addEventListener('input', () => {
                    values[input.name] = box.value;
                    refresh();
                });
                if (numeric) {
                    // minus first: phone number pads have no minus key
                    const step = input.type === 'int' ? 1 : 0.1;
                    const nudge = (direction) => {
                        const current = parseFloat(String(box.value).replace(',', '.'));
                        const next = (Number.isFinite(current) ? current : 0) + direction * step;
                        box.value = String(input.type === 'int' ? Math.round(next) : Math.round(next * 100) / 100);
                        values[input.name] = box.value;
                        refresh();
                    };
                    const minus = element('button', 'app-commands__step', '−');
                    const plus = element('button', 'app-commands__step', '+');
                    const sign = element('button', 'app-commands__step', '±');
                    for (const [button, action] of [[minus, () => nudge(-1)], [plus, () => nudge(1)], [sign, () => {
                        const current = String(box.value).trim();
                        box.value = current.startsWith('-') ? current.slice(1) : (current ? '-' + current : '-');
                        values[input.name] = box.value;
                        refresh();
                    }]]) {
                        button.type = 'button';
                        button.addEventListener('click', (event) => {
                            event.preventDefault();
                            action();
                        });
                    }
                    line.append(minus, box, plus, sign);
                } else {
                    line.appendChild(box);
                }
                field.appendChild(line);
            }
            form.appendChild(field);
        }

        form.appendChild(preview);

        const actions = element('div', 'app-commands__actions');
        const pin = element('button', 'app-commands__pin', '☆ Pin');
        pin.type = 'button';
        pin.addEventListener('click', () => {
            const entry = {path, values: {...values}};
            const key = this._key(entry);
            if (this.store.pinned.some(p => this._key(p) === key)) {
                this.store.pinned = this.store.pinned.filter(p => this._key(p) !== key);
            } else {
                this.store.pinned.push(entry);
                this.store.recent = this.store.recent.filter(r => this._key(r) !== key);
            }
            this._save();
            this._renderQuick();
            refresh();
        });
        const run = element('button', 'app-commands__run', 'Run');
        run.type = 'submit';
        actions.append(pin, run);
        form.appendChild(actions);

        form.addEventListener('submit', (event) => {
            event.preventDefault();
            this.run(path, {...values});
        });
        refresh();
        body.appendChild(form);
    }
}
