import {BabylonObject} from "../../objects.js";
import {Color3, DynamicTexture, GlowLayer, Mesh, MeshBuilder, StandardMaterial, Vector3} from "@babylonjs/core";
import {coordinatesToBabylon, getBabylonColor3} from "../../babylon_utils.js";

/*
 * Local frames: children are built in the root's Babylon frame (x = world x, y = world up, z = -world y).
 * The root position/orientation come from the base class (world z-up -> Babylon).
 */

let _aerialGlow = null;

function aerialGlow(scene) {
    if (!_aerialGlow || _aerialGlow.isDisposed) {
        _aerialGlow = new GlowLayer("aerialGlow", scene, {blurKernelSize: 16});
        _aerialGlow.intensity = 0.9;
    }
    return _aerialGlow;
}

function material(name, scene, color, {alpha = 1.0, emissive = 0.0} = {}) {
    const m = new StandardMaterial(name, scene);
    const c = getBabylonColor3(color);
    m.diffuseColor = c;
    m.emissiveColor = c.scale(emissive);
    m.alpha = alpha;
    return m;
}

/* ================================================================================================================== */
export class BabylonQuadrotor extends BabylonObject {
    constructor(id, babylon, payload = {}) {
        super(id, babylon, payload);
        this.config = {color: [0.9, 0.2, 0.2], arm_length: 0.046, scale: 1.6, ...this.config};
        this.data = {position: {x: 0, y: 0, z: 0}, orientation: [1, 0, 0, 0], armed: false, ...this.data};
        this.meshes = [];
        this.props = [];
        this.buildObject();
    }

    buildObject() {
        const s = this.config.scale, L = this.config.arm_length * s, scene = this.scene;
        this.body = new Mesh(`${this.id}_body`, scene);
        this.body.parent = this.root;
        const frameMat = material(`${this.id}_frame`, scene, [0.15, 0.15, 0.17]);
        const colorMat = material(`${this.id}_color`, scene, this.config.color, {emissive: 0.4});
        const propMat = material(`${this.id}_prop`, scene, this.config.color, {alpha: 0.35, emissive: 0.3});

        const pcb = MeshBuilder.CreateBox(`${this.id}_pcb`, {width: 0.032 * s, height: 0.006 * s, depth: 0.032 * s}, scene);
        pcb.material = frameMat;
        pcb.parent = this.body;
        this.meshes.push(pcb);
        const led = MeshBuilder.CreateSphere(`${this.id}_led`, {diameter: 0.014 * s, segments: 8}, scene);
        led.position.y = 0.006 * s;
        led.material = colorMat;
        led.parent = this.body;
        aerialGlow(scene).addIncludedOnlyMesh(led);
        this.meshes.push(led);

        for (let k = 0; k < 4; k++) {
            const ang = Math.PI / 4 + k * Math.PI / 2;
            const dir = new Vector3(Math.cos(ang), 0, Math.sin(ang));
            const arm = MeshBuilder.CreateBox(`${this.id}_arm${k}`, {width: L, height: 0.004 * s, depth: 0.006 * s}, scene);
            arm.position = dir.scale(L / 2);
            arm.rotation.y = -ang;
            arm.material = frameMat;
            arm.parent = this.body;
            const motor = MeshBuilder.CreateCylinder(`${this.id}_motor${k}`, {diameter: 0.008 * s, height: 0.012 * s}, scene);
            motor.position = dir.scale(L).add(new Vector3(0, 0.004 * s, 0));
            motor.material = frameMat;
            motor.parent = this.body;
            const prop = MeshBuilder.CreateCylinder(`${this.id}_prop${k}`, {diameter: 0.047 * s, height: 0.001, tessellation: 20}, scene);
            prop.position = dir.scale(L).add(new Vector3(0, 0.011 * s, 0));
            prop.material = propMat;
            prop.parent = this.body;
            const blade = MeshBuilder.CreateBox(`${this.id}_blade${k}`, {width: 0.045 * s, height: 0.0015, depth: 0.005 * s}, scene);
            blade.position = prop.position.clone();
            blade.material = frameMat;
            blade.parent = this.body;
            this.props.push(blade);
            this.meshes.push(arm, motor, prop, blade);
        }
        if (scene.shadowGenerator) this.meshes.forEach(m => scene.shadowGenerator.addShadowCaster(m));
        this.meshes.forEach(m => { m.isPickable = false; });

        this._spin = scene.onBeforeRenderObservable.add(() => {
            if (!this.data.armed) return;
            const dt = scene.getEngine().getDeltaTime() / 1000;
            this.props.forEach((p, k) => { p.rotation.y += (k % 2 ? 1 : -1) * 60 * dt; });
        });
        this.onBuilt();
        this.update(this.data);
    }

    update(data) {
        if (data.armed !== undefined) this.data.armed = data.armed;
        this.setPosition(data.position || this.data.position);
        this.setOrientation(data.orientation || this.data.orientation);
    }

    highlight(state) {}
    onMessage(message) {}
    dim(state) {}

    delete() {
        if (this._spin) this.scene.onBeforeRenderObservable.remove(this._spin);
        this.meshes.forEach(m => m.dispose());
        if (this.body) this.body.dispose();
    }
}

/* ================================================================================================================== */
export class BabylonRingGate extends BabylonObject {
    constructor(id, babylon, payload = {}) {
        super(id, babylon, payload);
        this.config = {color: [1, 0.55, 0], radius: 0.3, tube: 0.015, pole_radius: 0.02, label: '1', ...this.config};
        this.data = {position: {x: 0, y: 0, z: 1}, orientation: [1, 0, 0, 0], ...this.data};
        this.meshes = [];
        this.buildObject();
    }

    buildObject() {
        const c = this.config, scene = this.scene;
        const mat = material(`${this.id}_mat`, scene, c.color, {emissive: 0.35});
        const poleMat = material(`${this.id}_pole`, scene, [0.75, 0.75, 0.78]);

        // ring: torus axis along local x (= passing direction)
        this.ring = MeshBuilder.CreateTorus(`${this.id}_ring`, {diameter: 2 * c.radius, thickness: 2 * c.tube, tessellation: 48}, scene);
        this.ring.rotation.z = Math.PI / 2;
        this.ring.material = mat;
        this.ring.parent = this.root;

        // pole from the floor to the ring bottom (height set in update), base plate
        this.pole = MeshBuilder.CreateCylinder(`${this.id}_poleMesh`, {diameter: 2 * c.pole_radius, height: 1}, scene);
        this.pole.material = poleMat;
        this.pole.parent = this.root;
        this.base = MeshBuilder.CreateCylinder(`${this.id}_base`, {diameter: 0.22, height: 0.015}, scene);
        this.base.material = poleMat;
        this.base.parent = this.root;

        // direction arrow above the ring, pointing along local +x
        const shaft = MeshBuilder.CreateCylinder(`${this.id}_shaft`, {diameter: 0.02, height: 0.22}, scene);
        shaft.rotation.z = -Math.PI / 2;
        shaft.position = new Vector3(-0.03, c.radius + 0.1, 0);
        const head = MeshBuilder.CreateCylinder(`${this.id}_head`, {diameterTop: 0, diameterBottom: 0.07, height: 0.09}, scene);
        head.rotation.z = -Math.PI / 2;
        head.position = new Vector3(0.12, c.radius + 0.1, 0);
        [shaft, head].forEach(m => { m.material = mat; m.parent = this.root; });

        // number label (billboard)
        const tex = new DynamicTexture(`${this.id}_tex`, {width: 128, height: 128}, scene, true);
        tex.hasAlpha = true;
        tex.drawText(String(c.label), null, 100, "bold 96px Arial", "white", "transparent", true);
        const labelMat = new StandardMaterial(`${this.id}_labelMat`, scene);
        labelMat.diffuseTexture = tex;
        labelMat.emissiveColor = Color3.White();
        labelMat.useAlphaFromDiffuseTexture = true;
        labelMat.disableLighting = true;
        const label = MeshBuilder.CreatePlane(`${this.id}_label`, {size: 0.16}, scene);
        label.material = labelMat;
        label.billboardMode = Mesh.BILLBOARDMODE_ALL;
        label.scaling.x = -1;  // billboard shows the plane's back side: un-mirror the text
        label.position = new Vector3(0, c.radius + 0.24, 0);
        label.parent = this.root;

        this.meshes.push(this.ring, this.pole, this.base, shaft, head, label);
        if (scene.shadowGenerator) [this.ring, this.pole, shaft, head].forEach(m => scene.shadowGenerator.addShadowCaster(m));
        this.meshes.forEach(m => { m.isPickable = false; });
        this.onBuilt();
        this.update(this.data);
    }

    update(data) {
        const pos = data.position || this.data.position;
        this.data.position = pos;
        const c = this.config;
        const poleLen = Math.max(0.01, pos.z - c.radius - c.tube);
        this.pole.scaling.y = poleLen;
        this.pole.position = new Vector3(0, -(c.radius + c.tube) - poleLen / 2, 0);
        this.base.position = new Vector3(0, -pos.z + 0.0075, 0);
        this.setPosition(pos);
        this.setOrientation(data.orientation || this.data.orientation);
    }

    highlight(state) {}
    onMessage(message) {}
    dim(state) {}

    delete() {
        this.meshes.forEach(m => m.dispose());
    }
}

/* ================================================================================================================== */
export class BabylonPath3D extends BabylonObject {
    constructor(id, babylon, payload = {}) {
        super(id, babylon, payload);
        this.config = {color: [1, 1, 1], radius: 0.006, alpha: 0.9, ...this.config};
        this.data = {points: [], ...this.data};
        this.tube = null;
        this.mat = material(`${this.id}_mat`, this.scene, this.config.color, {alpha: this.config.alpha, emissive: 0.8});
        this.mat.disableLighting = true;
        this.onBuilt();
        this.update(this.data);
    }

    update(data) {
        if (data.points) this.data.points = data.points;
        if (this.tube) {
            aerialGlow(this.scene).removeIncludedOnlyMesh(this.tube);
            this.tube.dispose();
            this.tube = null;
        }
        const pts = this.data.points || [];
        if (pts.length < 2) return;
        const path = pts.map(p => coordinatesToBabylon(p));
        this.tube = MeshBuilder.CreateTube(`${this.id}_tube`, {path, radius: this.config.radius, tessellation: 6}, this.scene);
        this.tube.material = this.mat;
        this.tube.isPickable = false;
        aerialGlow(this.scene).addIncludedOnlyMesh(this.tube);
    }

    highlight(state) {}
    onMessage(message) {}
    dim(state) {}

    delete() {
        if (this.tube) this.tube.dispose();
        this.mat.dispose();
    }
}
