import {BabylonObject} from "../../objects.js";
import {Color3, DynamicTexture, GlowLayer, MeshBuilder, StandardMaterial, Texture} from "@babylonjs/core";

// Edge order matches tile_controller.Edge: N=0, E=1, S=2, W=3
const NORTH = 0, EAST = 1, SOUTH = 2, WEST = 3;

let _ledGlowLayer = null;

function getLedGlowLayer(scene, intensity) {
    if (!_ledGlowLayer || _ledGlowLayer.isDisposed) {
        _ledGlowLayer = new GlowLayer("ledFloorGlow", scene, {blurKernelSize: 24});
    }
    _ledGlowLayer.intensity = intensity;
    return _ledGlowLayer;
}

/**
 * Illuminated tile floor. Draws every tile's LED frame (4 edges x N segments) into a dynamic
 * texture on a plane just above the floor, with a dedicated glow layer.
 */
export class BabylonLedTileFloor extends BabylonObject {
    constructor(id, scene, payload = {}) {
        super(id, scene, payload);
        const default_config = {
            tiles_x: 8, tiles_y: 4, tile_size: 0.5, origin: [0, 0], segments: 5,
            inset: 0.02, line_width: 0.022, glow_intensity: 0.8, pixels_per_meter: 256,
        };
        this.config = {...default_config, ...this.config};
        this.data = {pixels: [], ...this.data};
        this.buildObject();
    }

    buildObject() {
        const c = this.config;
        this.width = c.tiles_x * c.tile_size;
        this.height = c.tiles_y * c.tile_size;
        this.texW = Math.round(this.width * c.pixels_per_meter);
        this.texH = Math.round(this.height * c.pixels_per_meter);

        this.mesh = MeshBuilder.CreateGround(`${this.id}_ground`, {width: this.width, height: this.height}, this.scene);
        this.mesh.parent = this.root;
        this.mesh.isPickable = false;

        this.texture = new DynamicTexture(`${this.id}_tex`, {width: this.texW, height: this.texH}, this.scene, true);
        this.texture.hasAlpha = true;
        this.texture.wrapU = Texture.CLAMP_ADDRESSMODE;
        this.texture.wrapV = Texture.CLAMP_ADDRESSMODE;

        this.material = new StandardMaterial(`${this.id}_mat`, this.scene);
        this.material.diffuseTexture = this.texture;
        this.material.emissiveTexture = this.texture;
        this.material.useAlphaFromDiffuseTexture = true;
        this.material.disableLighting = true;
        this.material.specularColor = Color3.Black();
        this.mesh.material = this.material;

        const glow = getLedGlowLayer(this.scene, c.glow_intensity);
        glow.addIncludedOnlyMesh(this.mesh);

        this.onBuilt();

        // Root sits at the grid center (z-up world -> handled by setPosition)
        this.setPosition({x: c.origin[0] + this.width / 2, y: c.origin[1] + this.height / 2, z: 0.002});
        this.draw();
    }

    update(data) {
        if (data && data.pixels) this.data.pixels = data.pixels;
        this.draw();
    }

    /** world (x, y) in grid-local metres -> canvas pixels. Canvas top = world y = 0 (see CreateGround UVs). */
    _px(x, y) {
        const k = this.config.pixels_per_meter;
        return [x * k, y * k];
    }

    draw() {
        const c = this.config;
        const ctx = this.texture.getContext();
        ctx.clearRect(0, 0, this.texW, this.texH);
        const px = this.data.pixels || [];
        if (px.length === 0) {
            this.texture.update();
            return;
        }
        const S = c.segments;
        const ts = c.tile_size;
        const ins = c.inset;
        const segLen = (ts - 2 * ins) / S;
        const lw = c.line_width * c.pixels_per_meter;
        const gap = 0.12 * segLen;  // tiny gap between segments so the LED pattern stays readable
        ctx.lineCap = 'butt';
        ctx.lineWidth = lw;

        const idx = (ty, tx, e, s) => ((((ty * c.tiles_x) + tx) * 4 + e) * S + s) * 3;

        for (let ty = 0; ty < c.tiles_y; ty++) {
            for (let tx = 0; tx < c.tiles_x; tx++) {
                const x0 = tx * ts + ins, x1 = (tx + 1) * ts - ins;
                const y0 = ty * ts + ins, y1 = (ty + 1) * ts - ins;
                for (let e = 0; e < 4; e++) {
                    for (let s = 0; s < S; s++) {
                        const i = idx(ty, tx, e, s);
                        const r = px[i], g = px[i + 1], b = px[i + 2];
                        if (!(r || g || b)) continue;
                        let ax, ay, bx, by;
                        const a = s * segLen + gap, bb = (s + 1) * segLen - gap;
                        if (e === NORTH) { ax = x0 + a; bx = x0 + bb; ay = by = y1; }
                        else if (e === SOUTH) { ax = x0 + a; bx = x0 + bb; ay = by = y0; }
                        else if (e === EAST) { ay = y0 + a; by = y0 + bb; ax = bx = x1; }
                        else { ay = y0 + a; by = y0 + bb; ax = bx = x0; }
                        const [pax, pay] = this._px(ax, ay);
                        const [pbx, pby] = this._px(bx, by);
                        ctx.strokeStyle = `rgb(${r},${g},${b})`;
                        ctx.beginPath();
                        ctx.moveTo(pax, pay);
                        ctx.lineTo(pbx, pby);
                        ctx.stroke();
                    }
                }
            }
        }
        this.texture.update();
    }

    highlight(state) {}
    onMessage(message) {}
    dim(state) {}

    delete() {
        if (_ledGlowLayer && this.mesh) _ledGlowLayer.removeIncludedOnlyMesh(this.mesh);
        if (this.mesh) this.mesh.dispose();
        if (this.texture) this.texture.dispose();
        if (this.material) this.material.dispose();
    }
}
