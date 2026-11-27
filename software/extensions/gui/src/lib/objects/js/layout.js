/* layout.js
 *
 * Layout nodes: widgets that hold other widgets. Counterpart of src/lib/objects/layout.py.
 *
 *   StackWidget        children in a row or a column
 *   TabsWidget         one child visible at a time, chosen with a tab bar
 *   CollapsibleWidget  a header that folds its single child away
 *
 * The grid is the existing WidgetGroup (group.js). Every node is a Widget, so nodes nest in any combination and
 * can be placed wherever a widget can.
 *
 * Payload of a node:  {id, type, config, children: [{...child payload, placement: {...}}]}
 */
import {Widget} from "../objects.js";
import {OBJECT_MAPPING} from "../mapping.js";
import {getColor, splitPath} from "../../helpers.js";


/* === BASE ========================================================================================================= */
export class LayoutNode extends Widget {

    /** Subclasses call this at the end of their constructor (class fields are initialized by then). */
    _build(defaults = {}) {
        this.configuration = {...defaults, ...this.configuration};
        this.children = {};          // uid -> widget
        this.placements = {};        // uid -> placement

        this.element = this.initializeElement();
        this.configureElement(this.element);
        this.assignListeners(this.element);

        for (const payload of (this.data.children || [])) {
            this.addChildFromPayload(payload);
        }
        this.afterChildrenChanged();
    }

    configureElement(element) {
        super.configureElement(element);
        const c = this.configuration;
        element.style.background = getColor(c.background_color ?? 'transparent');
        if (c.border_color) {
            element.style.setProperty('--border-color', getColor(c.border_color));
        }
        this.applyConfiguration();
    }

    /** Apply the node-specific configuration to the DOM. */
    applyConfiguration() {
    }

    /** Put a child widget into the DOM. */
    mountChild(child, placement) {
        throw new Error('mountChild() must be implemented by subclass');
    }

    /** Take a child widget's host element out of the DOM (the widget itself is destroyed by the caller). */
    unmountChild(child) {
    }

    /** Called after children were added or removed. */
    afterChildrenChanged() {
    }

    /* -------------------------------------------------------------------------------------------------------------- */
    addChildFromPayload(payload) {
        const WidgetClass = OBJECT_MAPPING[payload.type];
        if (!WidgetClass) {
            console.warn(`${this.constructor.name} ${this.id}: unknown widget type "${payload.type}"`);
            return null;
        }
        if (this.children[payload.id]) {
            console.warn(`${this.constructor.name} ${this.id}: child "${payload.id}" already exists`);
            return null;
        }
        const child = new WidgetClass(payload.id, payload);
        const placement = payload.placement || {};
        this.children[payload.id] = child;
        this.placements[payload.id] = placement;
        child.callbacks.get('event').register((event) => this.callbacks.get('event').call(event));
        this.mountChild(child, placement);
        return child;
    }

    removeChild(uid) {
        const child = this.children[uid];
        if (!child) return;
        this.unmountChild(child);
        child.destroy();
        if (child.container && child.container.parentNode) {
            child.container.parentNode.removeChild(child.container);
        }
        delete this.children[uid];
        delete this.placements[uid];
    }

    getObjectByPath(path) {
        const [first, rest] = splitPath(path);
        if (!first) return null;
        const child = this.children[`${this.id}/${first}`];
        if (!child) {
            console.warn(`${this.constructor.name} ${this.id}: no child with the id "${first}"`);
            return null;
        }
        if (!rest) return child;
        return typeof child.getObjectByPath === 'function' ? child.getObjectByPath(rest) : null;
    }

    /* -------------------------------------------------------------------------------------------------------------- */
    handleAdd(data) {
        if (!data.config) return;
        this.addChildFromPayload(data.config);
        this.afterChildrenChanged();
    }

    handleRemove(data) {
        if (!data.id) return;
        this.removeChild(data.id);
        this.afterChildrenChanged();
    }

    update(data) {
        if (!data || !Array.isArray(data.children)) return;
        for (const uid of Object.keys(this.children)) this.removeChild(uid);
        for (const payload of data.children) this.addChildFromPayload(payload);
        this.afterChildrenChanged();
    }

    updateConfig(config) {
        this.configuration = {...this.configuration, ...config};
        this.configureElement(this.element);
    }

    resize() {
    }

    destroy() {
        for (const child of Object.values(this.children)) child.destroy();
        super.destroy();
    }
}


/* === STACK ======================================================================================================== */
export class StackWidget extends LayoutNode {
    constructor(id, data = {}) {
        super(id, data);
        this.items = {};   // uid -> host element of the child
        this._build({
            direction: 'vertical',
            gap: 4,
            padding: 0,
            scroll: false,
            border: false,
        });
    }

    initializeElement() {
        const el = document.createElement('div');
        el.id = this.id;
        el.classList.add('widget', 'layout-stack');
        return el;
    }

    applyConfiguration() {
        const c = this.configuration;
        const el = this.element;
        el.dataset.direction = c.direction;
        el.dataset.scroll = String(!!c.scroll);
        el.style.gap = `${c.gap}px`;
        el.style.padding = `${c.padding}px`;
    }

    mountChild(child, placement) {
        const item = document.createElement('div');
        item.classList.add('layout-stack__item');
        if (placement.size !== null && placement.size !== undefined) {
            item.style.flex = `0 0 ${placement.size}px`;
        } else {
            item.style.flex = `${placement.grow ?? 1} 1 0px`;
        }
        this.element.appendChild(item);
        this.items[child.id] = item;
        child.attach(item);
    }

    unmountChild(child) {
        const item = this.items[child.id];
        if (item && item.parentNode) item.parentNode.removeChild(item);
        delete this.items[child.id];
    }
}


/* === COLLAPSIBLE ================================================================================================== */
export class CollapsibleWidget extends LayoutNode {
    constructor(id, data = {}) {
        super(id, data);
        this._build({
            title: '',
            collapsed: false,
            header_height: 28,
        });
    }

    initializeElement() {
        const el = document.createElement('div');
        el.id = this.id;
        el.classList.add('widget', 'layout-collapsible', 'collapsible');

        this.head = document.createElement('button');
        this.head.type = 'button';
        this.head.classList.add('collapsible__head');
        this.chevron = document.createElement('span');
        this.chevron.classList.add('collapsible__chevron');
        this.titleEl = document.createElement('span');
        this.titleEl.classList.add('collapsible__title');
        this.head.append(this.chevron, this.titleEl);

        this.body = document.createElement('div');
        this.body.classList.add('collapsible__body', 'layout-collapsible__body');

        el.append(this.head, this.body);
        return el;
    }

    applyConfiguration() {
        const c = this.configuration;
        this.titleEl.textContent = c.title;
        this.head.style.height = `${c.header_height}px`;
        this._showCollapsed(!!c.collapsed);
    }

    assignListeners(element) {
        super.assignListeners(element);
        this.head.addEventListener('click', () => {
            this.setCollapsed(!this.configuration.collapsed);
            this.callbacks.get('event').call({
                id: this.id, event: 'toggle', data: {collapsed: this.configuration.collapsed}
            });
        });
    }

    /** Also callable from Python: collapsible.collapse() / collapsible.expand() */
    setCollapsed(collapsed) {
        this.configuration.collapsed = !!collapsed;
        this._showCollapsed(this.configuration.collapsed);
    }

    _showCollapsed(collapsed) {
        this.element.classList.toggle('is-collapsed', collapsed);
        this.chevron.classList.toggle('is-open', !collapsed);
        this.head.setAttribute('aria-expanded', String(!collapsed));
        // The host cell keeps its size in a grid; a collapsed node only takes its header.
        this.container.classList.toggle('layout-collapsed-host', collapsed);
    }

    mountChild(child, placement) {
        child.attach(this.body);
    }
}


/* === TABS ========================================================================================================= */
export class TabsWidget extends LayoutNode {
    constructor(id, data = {}) {
        super(id, data);
        this.panes = {};     // uid -> pane element
        this.buttons = {};   // uid -> tab button
        this.active = null;
        this._build({
            bar_position: 'top',
            bar_style: 'buttons',
            show_bar: true,
            active: null,
        });
    }

    /* The class names are the ones of the older PagedGroupsWidget, so both share their styling. */
    initializeElement() {
        const el = document.createElement('div');
        el.id = this.id;
        el.classList.add('widget', 'groupContainer', 'layout-tabs');

        this.titlebar = document.createElement('div');
        this.titlebar.classList.add('titlebar');
        const wrap = document.createElement('div');
        wrap.classList.add('gwp-bar-wrap');
        this.bar = document.createElement('div');
        this.bar.classList.add('gwp-bar');
        this.bar.setAttribute('role', 'tablist');
        wrap.appendChild(this.bar);
        this.titlebar.appendChild(wrap);

        this.content = document.createElement('div');
        this.content.classList.add('content');

        el.append(this.titlebar, this.content);
        return el;
    }

    applyConfiguration() {
        const c = this.configuration;
        this.element.dataset.groupBarPosition = c.bar_position;
        this.element.dataset.showGroupBar = String(!!c.show_bar);
        this.titlebar.dataset.groupBarStyle = c.bar_style;
        for (const uid of Object.keys(this.buttons || {})) this._renderButton(uid);
    }

    mountChild(child, placement) {
        const pane = document.createElement('div');
        pane.classList.add('layout-tabs__pane');
        pane.setAttribute('role', 'tabpanel');
        pane.hidden = true;
        this.content.appendChild(pane);
        this.panes[child.id] = pane;
        child.attach(pane);

        const button = document.createElement('button');
        button.type = 'button';
        button.setAttribute('role', 'tab');
        button.dataset.groupId = child.id;
        button.addEventListener('click', () => {
            this.showTab(child.id);
            this.callbacks.get('event').call({
                id: this.id, event: 'tab_selected', data: {id: child.id.split('/').pop()}
            });
        });
        this.bar.appendChild(button);
        this.buttons[child.id] = button;
        this._renderButton(child.id);
    }

    unmountChild(child) {
        for (const map of [this.panes, this.buttons]) {
            const el = map[child.id];
            if (el && el.parentNode) el.parentNode.removeChild(el);
            delete map[child.id];
        }
        if (this.active === child.id) this.active = null;
    }

    afterChildrenChanged() {
        if (this.active && this.children[this.active]) return;
        const wanted = this.configuration.active ? this._resolve(this.configuration.active) : null;
        const first = wanted || Object.keys(this.children)[0];
        if (first) this.showTab(first);
    }

    /** Show a tab. Accepts the child's full uid or its short id. Also callable from Python: tabs.select(child) */
    showTab(id) {
        const uid = this._resolve(id);
        if (!uid) {
            console.warn(`TabsWidget ${this.id}: no tab "${id}"`);
            return;
        }
        this.active = uid;
        for (const [key, pane] of Object.entries(this.panes)) pane.hidden = key !== uid;
        for (const [key, button] of Object.entries(this.buttons)) {
            button.classList.toggle('is-active', key === uid);
            button.setAttribute('aria-selected', String(key === uid));
        }
    }

    _resolve(id) {
        if (this.children[id]) return id;
        const uid = `${this.id}/${id}`;
        return this.children[uid] ? uid : null;
    }

    _renderButton(uid) {
        const button = this.buttons[uid];
        const placement = this.placements[uid] || {};
        const icons = this.configuration.bar_style === 'icons';
        button.className = icons ? 'gwp-tab gwp-tab--icon' : 'gwp-tab gwp-tab--button';
        if (uid === this.active) button.classList.add('is-active');
        button.title = placement.title || '';
        button.textContent = '';
        if (icons) {
            const icon = document.createElement('span');
            icon.classList.add('gwp-tab__icon');
            icon.textContent = placement.icon || (placement.title || '?').charAt(0);
            button.appendChild(icon);
        } else {
            button.textContent = (placement.icon ? `${placement.icon} ` : '') + (placement.title || '');
        }
    }
}
