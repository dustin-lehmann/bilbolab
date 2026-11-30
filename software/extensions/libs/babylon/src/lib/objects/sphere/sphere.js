import {BabylonObject} from "../../objects.js";
import {MeshBuilder, StandardMaterial, Vector3} from "@babylonjs/core";
import {getBabylonColor3} from "../../babylon_utils.js";


export class BabylonSphere extends BabylonObject {
    constructor(id, scene, payload = {}) {
        super(id, scene, payload);

        const default_config = {
            color: [1.0, 0.85, 0.1],
            diameter: 0.1,
            segments: 24,
            alpha: 1.0,
            accept_shadows: true,
            markers: 0,              // number of surface marker dots (shows rotation)
            marker_diameter: 0.018,
            marker_color: [0.85, 0.85, 0.9],
        };
        this.config = {...default_config, ...this.config};

        const default_data = {
            position: {x: 0, y: 0, z: 0},
            orientation: [1, 0, 0, 0],
        };
        this.data = {...default_data, ...this.data};

        this.markers = [];
        this.buildObject();
    }

    buildObject() {
        this.mesh = MeshBuilder.CreateSphere(`${this.id}_sphere`, {
            diameter: this.config.diameter,
            segments: this.config.segments,
        }, this.scene);
        this.mesh.parent = this.root;

        this.material = new StandardMaterial(`${this.id}_mat`, this.scene);
        this.material.diffuseColor = getBabylonColor3(this.config.color);
        this.material.alpha = this.config.alpha;
        this.mesh.material = this.material;

        // Surface markers, spread with a golden-angle spiral (Babylon local frame is y-up)
        if (this.config.markers > 0) {
            this.markerMaterial = new StandardMaterial(`${this.id}_marker_mat`, this.scene);
            this.markerMaterial.diffuseColor = getBabylonColor3(this.config.marker_color);
            this.markerMaterial.specularPower = 8;
            const n = this.config.markers;
            const r = this.config.diameter / 2;
            for (let i = 0; i < n; i++) {
                const yy = 1 - 2 * (i + 0.5) / n;
                const rr = Math.sqrt(1 - yy * yy);
                const phi = i * 2.39996323;
                const m = MeshBuilder.CreateSphere(`${this.id}_marker_${i}`, {
                    diameter: this.config.marker_diameter, segments: 6,
                }, this.scene);
                m.position = new Vector3(rr * Math.cos(phi) * r, yy * r, rr * Math.sin(phi) * r);
                m.parent = this.mesh;
                m.material = this.markerMaterial;
                m.isPickable = false;
                this.markers.push(m);
            }
        }

        if (this.scene.shadowGenerator) {
            this.scene.shadowGenerator.addShadowCaster(this.mesh, true);
        }
        this.mesh.receiveShadows = this.config.accept_shadows;
        this.mesh.isPickable = false;
        this.mesh.metadata = {object: this};

        this.onBuilt();

        this.setPosition(this.data.position);
        this.setOrientation(this.data.orientation);
    }

    update(data) {
        const position = data.position || this.data.position;
        const orientation = data.orientation || this.data.orientation;
        this.setPosition(position);
        this.setOrientation(orientation);
    }

    setColor(color) {
        this.material.diffuseColor = getBabylonColor3(color);
        this.config.color = color;
    }

    highlight(state) {}
    onMessage(message) {}
    dim(state) {}

    delete() {
        for (const m of this.markers) m.dispose();
        if (this.markerMaterial) this.markerMaterial.dispose();
        if (this.mesh) this.mesh.dispose();
        if (this.material) this.material.dispose();
    }
}
