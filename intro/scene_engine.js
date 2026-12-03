/**
 * Three.js / WebGL 7-scene cinematic intro: "THE DUPLICATE PURGE".
 * Designed for 60 FPS using instanced geometry, PBR smoked glass,
 * procedural reflections, fracture & particle disintegration, and
 * a red-lit graphite server infrastructure fly-through.
 */
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";

const TOTAL_DURATION = 10.0;
const SIGNAL_RED = 0xf04438;
const WARM_WHITE = 0xf2efe8;
const FILE_TYPES = ["PDF", "JPG", "MP4", "ZIP", "DOCX"];

function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

function smoothstep(edge0, edge1, x) {
  const t = clamp01((x - edge0) / (edge1 - edge0));
  return t * t * (3 - 2 * t);
}

function easeInOutCubic(t) {
  const x = clamp01(t);
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
}

function easeOutExpo(t) {
  const x = clamp01(t);
  return x === 1 ? 1 : 1 - Math.pow(2, -10 * x);
}

function createSoftGlowTexture(innerRgba, outerRgba) {
  const canvas = document.createElement("canvas");
  canvas.width = 128;
  canvas.height = 128;
  const ctx = canvas.getContext("2d");
  const grad = ctx.createRadialGradient(64, 64, 2, 64, 64, 64);
  grad.addColorStop(0.0, innerRgba);
  grad.addColorStop(0.35, outerRgba);
  grad.addColorStop(1.0, "rgba(0,0,0,0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createFileLabelTexture(fileType, isDuplicate) {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 320;
  const ctx = canvas.getContext("2d");

  ctx.fillStyle = "#181818";
  ctx.fillRect(0, 0, 256, 320);

  // Subtle metallic frame
  ctx.strokeStyle = "#383838";
  ctx.lineWidth = 4;
  ctx.strokeRect(8, 8, 240, 304);

  // Top red signal strip
  ctx.fillStyle = isDuplicate ? "#F04438" : "#F2EFE8";
  ctx.fillRect(24, 28, 54, 5);

  // Technical type label
  ctx.fillStyle = "#F2EFE8";
  ctx.font = "bold 54px Consolas, monospace";
  ctx.textAlign = "left";
  ctx.fillText(fileType, 24, 118);

  // Subtle abstract hash/metadata bars (no fake numerical claims)
  ctx.fillStyle = "#3A3A3A";
  ctx.fillRect(24, 165, 200, 6);
  ctx.fillRect(24, 185, 160, 6);
  ctx.fillRect(24, 205, 182, 6);

  ctx.fillStyle = "#A5A29B";
  ctx.font = "bold 18px Consolas, monospace";
  ctx.fillText("SHA-256 // CONTENT", 24, 276);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createFractureTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, 256, 256);

  ctx.strokeStyle = "#F04438";
  ctx.lineWidth = 2.2;
  const cx = 128;
  const cy = 128;

  for (let i = 0; i < 14; i++) {
    const angle = (i / 14) * Math.PI * 2 + (Math.random() - 0.5) * 0.25;
    let x = cx;
    let y = cy;
    ctx.beginPath();
    ctx.moveTo(x, y);
    for (let s = 1; s <= 4; s++) {
      const r = s * 32;
      const jitter = (Math.random() - 0.5) * 0.24;
      x = cx + Math.cos(angle + jitter) * r;
      y = cy + Math.sin(angle + jitter) * r;
      ctx.lineTo(x, y);
    }
    ctx.stroke();
  }

  ctx.strokeStyle = "rgba(242, 239, 232, 0.7)";
  ctx.lineWidth = 1.0;
  for (let r = 34; r <= 105; r += 34) {
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.stroke();
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createHexSpriteTexture(text) {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 64;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, 256, 64);
  ctx.fillStyle = "rgba(240, 68, 56, 0.92)";
  ctx.font = "bold 22px Consolas, monospace";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, 128, 32);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export class DuplicatePurgeExperience {
  constructor(canvas, callbacks = {}, audioEngine = null) {
    this.canvas = canvas;
    this.callbacks = callbacks;
    this.audio = audioEngine;
    this.disposed = false;
    this.finished = false;
    this.startTime = null;
    this.rafId = null;

    this._initRenderer();
    this._initScene();
    this._initLightingAndEnv();
    this._buildScene1Darkness();
    this._buildScene2To5Files();
    this._buildScene4ScanBeam();
    this._buildScene5ShatterAndDust();
    this._buildScene6Infrastructure();
    this._bindResize();
  }

  _initRenderer() {
    this.renderer = new THREE.WebGLRenderer({
      canvas: this.canvas,
      antialias: true,
      powerPreference: "high-performance",
      alpha: false,
    });
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(window.innerWidth, window.innerHeight, false);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.08;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.shadowMap.enabled = false;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x000000);
    this.scene.fog = new THREE.FogExp2(0x070707, 0.028);

    this.camera = new THREE.PerspectiveCamera(
      50,
      window.innerWidth / window.innerHeight,
      0.1,
      260
    );
    this.camera.position.set(0, 0.4, 20);

    this.composer = new EffectComposer(this.renderer);
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.bloomPass = new UnrealBloomPass(
      new THREE.Vector2(window.innerWidth, window.innerHeight),
      0.42,
      0.55,
      0.72
    );
    this.composer.addPass(this.bloomPass);
    this.composer.addPass(new OutputPass());
  }

  _initScene() {
    this.dummy = new THREE.Object3D();
    this.tempColor = new THREE.Color();
    this.redGlowTex = createSoftGlowTexture(
      "rgba(240,68,56,0.95)",
      "rgba(240,68,56,0.18)"
    );
    this.softSmokeTex = createSoftGlowTexture(
      "rgba(210,45,35,0.22)",
      "rgba(32,32,32,0.06)"
    );
    this.fractureTex = createFractureTexture();
    this.labelTextures = {};
    FILE_TYPES.forEach((ft) => {
      this.labelTextures[`${ft}_orig`] = createFileLabelTexture(ft, false);
      this.labelTextures[`${ft}_dup`] = createFileLabelTexture(ft, true);
    });
  }

  _initLightingAndEnv() {
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    const roomEnv = new RoomEnvironment();
    this.scene.environment = pmrem.fromScene(roomEnv, 0.04).texture;
    this.scene.environmentIntensity = 0.28;
    roomEnv.dispose();
    pmrem.dispose();

    this.ambientLight = new THREE.AmbientLight(0x1f1e1c, 0.55);
    this.scene.add(this.ambientLight);

    this.keyLight = new THREE.DirectionalLight(0xf2efe8, 1.3);
    this.keyLight.position.set(10, 16, 14);
    this.keyLight.castShadow = true;
    this.keyLight.shadow.mapSize.set(1024, 1024);
    this.scene.add(this.keyLight);

    this.redCoreLight = new THREE.PointLight(SIGNAL_RED, 0.0, 95, 1.4);
    this.redCoreLight.position.set(0, 0, -28);
    this.scene.add(this.redCoreLight);

    this.infraSpotLight = new THREE.PointLight(SIGNAL_RED, 0.0, 120, 1.2);
    this.infraSpotLight.position.set(0, 10, -75);
    this.scene.add(this.infraSpotLight);
  }

  _buildScene1Darkness() {
    // Distant volumetric red horizon core + atmospheric cones
    const haloMat = new THREE.SpriteMaterial({
      map: this.redGlowTex,
      color: SIGNAL_RED,
      transparent: true,
      opacity: 0.0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    this.horizonHalo = new THREE.Sprite(haloMat);
    this.horizonHalo.position.set(0, 0.2, -46);
    this.horizonHalo.scale.set(22, 22, 1);
    this.scene.add(this.horizonHalo);

    const coneGeo = new THREE.ConeGeometry(9, 44, 24, 1, true);
    coneGeo.rotateX(Math.PI / 2);
    const coneMat = new THREE.MeshBasicMaterial({
      color: SIGNAL_RED,
      transparent: true,
      opacity: 0.0,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    this.volumetricBeam = new THREE.Mesh(coneGeo, coneMat);
    this.volumetricBeam.position.set(0, 0.2, -24);
    this.scene.add(this.volumetricBeam);

    // Subtle drifting ambient dust particles
    const count = 800;
    const positions = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      positions[i * 3] = (Math.random() - 0.5) * 44;
      positions[i * 3 + 1] = (Math.random() - 0.5) * 26;
      positions[i * 3 + 2] = 16 - Math.random() * 140;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    const mat = new THREE.PointsMaterial({
      size: 0.14,
      map: this.redGlowTex,
      color: 0xc2b8b0,
      transparent: true,
      opacity: 0.35,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    this.ambientMotes = new THREE.Points(geo, mat);
    this.scene.add(this.ambientMotes);
  }

  _buildScene2To5Files() {
    this.fileClusterGroup = new THREE.Group();
    this.scene.add(this.fileClusterGroup);

    // 1) Background floating smoked-glass boxes (InstancedMesh for locked 60 FPS)
    this.bgBoxCount = 150;
    const bgGeo = new THREE.BoxGeometry(0.9, 1.18, 0.28);
    const bgMat = new THREE.MeshPhysicalMaterial({
      color: 0x181818,
      metalness: 0.28,
      roughness: 0.14,
      clearcoat: 1.0,
      clearcoatRoughness: 0.1,
      envMapIntensity: 1.8,
      transparent: true,
      opacity: 0.56,
      depthWrite: false,
      emissive: new THREE.Color(0x3a0b08),
      emissiveIntensity: 0.25,
    });
    this.bgBoxesMesh = new THREE.InstancedMesh(bgGeo, bgMat, this.bgBoxCount);
    this.bgBoxData = [];
    for (let i = 0; i < this.bgBoxCount; i++) {
      const x = (Math.random() - 0.5) * 34;
      const y = (Math.random() - 0.5) * 18;
      const z = 4 - Math.random() * 44;
      const s = 0.45 + Math.random() * 0.9;
      this.bgBoxData.push({
        pos: new THREE.Vector3(x, y, z),
        rot: new THREE.Euler(
          Math.random() * Math.PI,
          Math.random() * Math.PI,
          Math.random() * Math.PI
        ),
        speed: 0.2 + Math.random() * 0.45,
        scale: s,
        delay: Math.random() * 0.9,
      });
    }
    this.fileClusterGroup.add(this.bgBoxesMesh);

    // 2) Hero glass file boxes organized into 5 duplicate groups + unique originals
    this.heroFiles = [];
    const groupAnchors = [
      new THREE.Vector3(-4.6, 1.5, 1.5),
      new THREE.Vector3(4.2, 1.9, 0.5),
      new THREE.Vector3(-1.4, -2.0, 2.2),
      new THREE.Vector3(3.1, -1.7, -1.5),
      new THREE.Vector3(0.1, 2.6, -2.4),
    ];

    const glassGeo = new THREE.BoxGeometry(1.18, 1.52, 0.34);
    const edgeGeo = new THREE.EdgesGeometry(glassGeo);
    const labelGeo = new THREE.PlaneGeometry(0.92, 1.18);
    const coreGeo = new THREE.BoxGeometry(0.14, 0.84, 0.08);
    const fractureGeo = new THREE.PlaneGeometry(1.19, 1.53);

    groupAnchors.forEach((anchor, gIdx) => {
      const fType = FILE_TYPES[gIdx % FILE_TYPES.length];
      const copies = gIdx < 2 ? 3 : 2;
      for (let c = 0; c < copies; c++) {
        const isDuplicate = c > 0;
        const startPos = new THREE.Vector3(
          anchor.x + (c === 0 ? 0 : (Math.random() - 0.5) * 11),
          anchor.y + (c === 0 ? 0 : (Math.random() - 0.5) * 7),
          anchor.z + (c === 0 ? 0 : (Math.random() - 0.5) * 7)
        );
        const targetPos = new THREE.Vector3(
          anchor.x + c * 1.48 - ((copies - 1) * 0.74),
          anchor.y + (c % 2 === 0 ? 0.14 : -0.14),
          anchor.z + c * 0.22
        );

        const container = new THREE.Group();
        container.position.copy(startPos);
        container.scale.setScalar(0.001);

        const glassMat = new THREE.MeshPhysicalMaterial({
          color: 0x161616,
          metalness: 0.2,
          roughness: 0.1,
          clearcoat: 1.0,
          clearcoatRoughness: 0.08,
          reflectivity: 0.95,
          envMapIntensity: 2.2,
          transparent: true,
          opacity: 0.48,
          depthWrite: false,
          side: THREE.DoubleSide,
          emissive: new THREE.Color(SIGNAL_RED),
          emissiveIntensity: 0.08,
        });
        const boxMesh = new THREE.Mesh(glassGeo, glassMat);
        container.add(boxMesh);

        const edgeMat = new THREE.LineBasicMaterial({
          color: 0x555555,
          transparent: true,
          opacity: 0.95,
        });
        const edges = new THREE.LineSegments(edgeGeo, edgeMat);
        container.add(edges);

        const labelMat = new THREE.MeshBasicMaterial({
          map: this.labelTextures[`${fType}_${isDuplicate ? "dup" : "orig"}`],
          transparent: true,
          opacity: 0.94,
        });
        const labelPlane = new THREE.Mesh(labelGeo, labelMat);
        labelPlane.position.z = 0.03;
        container.add(labelPlane);

        const coreMat = new THREE.MeshBasicMaterial({
          color: SIGNAL_RED,
          transparent: true,
          opacity: 0.45,
        });
        const coreMesh = new THREE.Mesh(coreGeo, coreMat);
        coreMesh.position.set(-0.34, 0, -0.04);
        container.add(coreMesh);

        let fractureMesh = null;
        if (isDuplicate) {
          const fMat = new THREE.MeshBasicMaterial({
            map: this.fractureTex,
            transparent: true,
            opacity: 0.0,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
          });
          fractureMesh = new THREE.Mesh(fractureGeo, fMat);
          fractureMesh.position.z = 0.18;
          container.add(fractureMesh);
        }

        this.fileClusterGroup.add(container);
        this.heroFiles.push({
          groupIdx: gIdx,
          isDuplicate,
          shattered: false,
          container,
          glassMat,
          edgeMat,
          coreMat,
          fractureMesh,
          startPos,
          targetPos,
          rotOffset: new THREE.Vector3(
            (Math.random() - 0.5) * 0.4,
            (Math.random() - 0.5) * 0.6,
            (Math.random() - 0.5) * 0.25
          ),
          delay: 0.05 * (gIdx * 2 + c),
        });
      }
    });

    // Gravitational tether lines connecting matching duplicates during Scene 3
    const tetherPositions = new Float32Array(this.heroFiles.length * 6);
    const tetherGeo = new THREE.BufferGeometry();
    tetherGeo.setAttribute("position", new THREE.BufferAttribute(tetherPositions, 3));
    this.tetherMat = new THREE.LineBasicMaterial({
      color: SIGNAL_RED,
      transparent: true,
      opacity: 0.0,
    });
    this.tetherLines = new THREE.LineSegments(tetherGeo, this.tetherMat);
    this.fileClusterGroup.add(this.tetherLines);
  }

  _buildScene4ScanBeam() {
    // Sweeping vertical/horizontal red scanner sheet + leading laser line
    this.scanRig = new THREE.Group();
    const planeGeo = new THREE.PlaneGeometry(19, 10);
    const planeMat = new THREE.MeshBasicMaterial({
      color: SIGNAL_RED,
      transparent: true,
      opacity: 0.0,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    this.scanSheet = new THREE.Mesh(planeGeo, planeMat);
    this.scanRig.add(this.scanSheet);

    const beamGeo = new THREE.BoxGeometry(19, 0.06, 0.08);
    const beamMat = new THREE.MeshBasicMaterial({
      color: 0xff756b,
      transparent: true,
      opacity: 0.0,
    });
    this.scanLaserLine = new THREE.Mesh(beamGeo, beamMat);
    this.scanRig.add(this.scanLaserLine);

    // Subtle floating SHA-256 hex digest sprites
    const hexSnippets = [
      "e3b0c442 98fc1c14",
      "9f86d081 884c7d65",
      "4a7d1ed4 14474e40",
      "7d865e95 9b246691",
      "SHA-256 // MATCH",
    ];
    this.hexSprites = hexSnippets.map((txt, idx) => {
      const mat = new THREE.SpriteMaterial({
        map: createHexSpriteTexture(txt),
        transparent: true,
        opacity: 0.0,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      });
      const sp = new THREE.Sprite(mat);
      sp.position.set((idx - 2) * 3.1, (idx % 2 === 0 ? 1 : -1) * 2.1, -1 + (idx % 3));
      sp.scale.set(3.2, 0.8, 1);
      this.scanRig.add(sp);
      return sp;
    });

    this.scene.add(this.scanRig);
  }

  _buildScene5ShatterAndDust() {
    // 1) Glass shards instanced mesh (slow-motion tumbling shards)
    this.shardCount = 340;
    const shardGeo = new THREE.TetrahedronGeometry(0.16, 0);
    const shardMat = new THREE.MeshPhysicalMaterial({
      color: 0x222222,
      metalness: 0.35,
      roughness: 0.08,
      clearcoat: 1.0,
      envMapIntensity: 2.0,
      emissive: new THREE.Color(SIGNAL_RED),
      emissiveIntensity: 0.72,
      transparent: true,
      opacity: 0.92,
    });
    this.shardsMesh = new THREE.InstancedMesh(shardGeo, shardMat, this.shardCount);
    this.shardsMesh.visible = false;
    this.shardData = [];
    for (let i = 0; i < this.shardCount; i++) {
      this.shardData.push({
        origin: new THREE.Vector3(),
        vel: new THREE.Vector3(
          (Math.random() - 0.5) * 5.2,
          (Math.random() - 0.5) * 4.5,
          (Math.random() - 0.5) * 4.2 - 1.5
        ),
        rotSpeed: new THREE.Vector3(
          (Math.random() - 0.5) * 6,
          (Math.random() - 0.5) * 6,
          (Math.random() - 0.5) * 6
        ),
        scale: 0.5 + Math.random() * 1.1,
      });
    }
    this.scene.add(this.shardsMesh);

    // 2) 4,200 glowing digital dust particles flowing from shattered duplicates -> server towers
    this.dustCount = 4200;
    const dustPos = new Float32Array(this.dustCount * 3);
    const dustCol = new Float32Array(this.dustCount * 3);
    this.dustMeta = [];

    for (let i = 0; i < this.dustCount; i++) {
      dustPos[i * 3] = 0;
      dustPos[i * 3 + 1] = -999;
      dustPos[i * 3 + 2] = 0;

      const isHot = Math.random() < 0.78;
      if (isHot) {
        dustCol[i * 3] = 0.94;
        dustCol[i * 3 + 1] = 0.27;
        dustCol[i * 3 + 2] = 0.22;
      } else {
        dustCol[i * 3] = 0.85;
        dustCol[i * 3 + 1] = 0.82;
        dustCol[i * 3 + 2] = 0.78;
      }

      this.dustMeta.push({
        origin: new THREE.Vector3(),
        burstDir: new THREE.Vector3(
          (Math.random() - 0.5) * 7.5,
          (Math.random() - 0.5) * 5.5,
          (Math.random() - 0.5) * 5.0
        ),
        corridorX: (Math.random() < 0.5 ? -1 : 1) * (2.5 + Math.random() * 14),
        corridorY: -3.5 + Math.random() * 18,
        corridorZ: -38 - Math.random() * 105,
        phase: Math.random() * Math.PI * 2,
      });
    }

    const dustGeo = new THREE.BufferGeometry();
    dustGeo.setAttribute("position", new THREE.BufferAttribute(dustPos, 3));
    dustGeo.setAttribute("color", new THREE.BufferAttribute(dustCol, 3));
    this.dustMat = new THREE.PointsMaterial({
      size: 0.24,
      map: this.redGlowTex,
      vertexColors: true,
      transparent: true,
      opacity: 0.0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    this.dustPoints = new THREE.Points(dustGeo, this.dustMat);
    this.scene.add(this.dustPoints);
  }

  _buildScene6Infrastructure() {
    this.infraGroup = new THREE.Group();
    this.infraGroup.visible = false;
    this.scene.add(this.infraGroup);

    // Reflective obsidian floor
    const floorGeo = new THREE.PlaneGeometry(140, 200);
    floorGeo.rotateX(-Math.PI / 2);
    const floorMat = new THREE.MeshStandardMaterial({
      color: 0x0d0d0d,
      metalness: 0.75,
      roughness: 0.24,
    });
    const floor = new THREE.Mesh(floorGeo, floorMat);
    floor.position.set(0, -6.5, -95);
    floor.receiveShadow = true;
    this.infraGroup.add(floor);

    // Massive dark graphite server monoliths flanking a dramatic corridor
    this.towerConfigs = [];
    const rows = 14;
    for (let r = 0; r < rows; r++) {
      const z = -38 - r * 8.2;
      // Left and right inner + outer architectural towers
      [-1, 1].forEach((side) => {
        this.towerConfigs.push({
          x: side * (6.2 + (r % 2) * 1.4),
          y: 6.5,
          z,
          w: 3.6,
          h: 26 + (r % 3) * 4,
          d: 4.4,
          order: r / rows,
        });
        this.towerConfigs.push({
          x: side * (13.2 + (r % 3) * 1.8),
          y: 9.0,
          z: z - 2.0,
          w: 5.2,
          h: 32 + (r % 2) * 5,
          d: 5.6,
          order: r / rows,
        });
      });
    }

    const towerGeo = new THREE.BoxGeometry(1, 1, 1);
    const towerMat = new THREE.MeshStandardMaterial({
      color: 0x1a1a1a,
      metalness: 0.65,
      roughness: 0.34,
    });
    this.towersMesh = new THREE.InstancedMesh(
      towerGeo,
      towerMat,
      this.towerConfigs.length
    );
    this.towerConfigs.forEach((cfg, idx) => {
      this.dummy.position.set(cfg.x, cfg.y, cfg.z);
      this.dummy.rotation.set(0, 0, 0);
      this.dummy.scale.set(cfg.w, cfg.h, cfg.d);
      this.dummy.updateMatrix();
      this.towersMesh.setMatrixAt(idx, this.dummy.matrix);
    });
    this.towersMesh.instanceMatrix.needsUpdate = true;
    this.infraGroup.add(this.towersMesh);

    // Hundreds of tiny illuminated red LED indicators across the server towers
    this.ledData = [];
    this.towerConfigs.slice(0, 28).forEach((cfg) => {
      const faceX = cfg.x > 0 ? cfg.x - cfg.w * 0.51 : cfg.x + cfg.w * 0.51;
      for (let row = 0; row < 14; row++) {
        for (let col = 0; col < 3; col++) {
          this.ledData.push({
            pos: new THREE.Vector3(
              faceX,
              -4.2 + row * 1.65,
              cfg.z - 1.3 + col * 1.3
            ),
            threshold: cfg.order * 0.72 + (row / 14) * 0.25,
            phase: Math.random() * Math.PI * 2,
          });
        }
      }
    });

    const ledGeo = new THREE.BoxGeometry(0.08, 0.14, 0.32);
    const ledMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
    this.ledsMesh = new THREE.InstancedMesh(ledGeo, ledMat, this.ledData.length);
    this.ledData.forEach((led, idx) => {
      this.dummy.position.copy(led.pos);
      this.dummy.scale.set(1, 1, 1);
      this.dummy.updateMatrix();
      this.ledsMesh.setMatrixAt(idx, this.dummy.matrix);
      this.ledsMesh.setColorAt(idx, new THREE.Color(0x181818));
    });
    this.ledsMesh.instanceMatrix.needsUpdate = true;
    this.ledsMesh.instanceColor.needsUpdate = true;
    this.infraGroup.add(this.ledsMesh);

    // Red glowing data conduits running vertically and through the corridor
    this.streamData = [];
    const streamGeo = new THREE.BoxGeometry(0.07, 26, 0.07);
    const streamMat = new THREE.MeshBasicMaterial({
      color: SIGNAL_RED,
      transparent: true,
      opacity: 0.75,
    });
    this.streamsMesh = new THREE.InstancedMesh(streamGeo, streamMat, 28);
    for (let i = 0; i < 28; i++) {
      const side = i % 2 === 0 ? -1 : 1;
      const z = -36 - Math.floor(i / 2) * 8.2;
      this.streamData.push({
        x: side * 4.35,
        z,
        speed: 1.5 + (i % 4) * 0.4,
        phase: i * 0.4,
      });
    }
    this.infraGroup.add(this.streamsMesh);

    // Atmospheric smoke & volumetric light curtains along the corridor
    this.smokeSprites = [];
    for (let i = 0; i < 16; i++) {
      const sMat = new THREE.SpriteMaterial({
        map: this.softSmokeTex,
        transparent: true,
        opacity: 0.0,
        depthWrite: false,
      });
      const sp = new THREE.Sprite(sMat);
      sp.position.set((Math.random() - 0.5) * 14, -1.5 + Math.random() * 8, -42 - i * 6.5);
      sp.scale.set(22, 14, 1);
      this.infraGroup.add(sp);
      this.smokeSprites.push({ sp, baseX: sp.position.x, phase: i * 0.7 });
    }
  }

  _bindResize() {
    this._onResize = () => {
      if (this.disposed) return;
      const w = window.innerWidth;
      const h = window.innerHeight;
      this.camera.aspect = w / h;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(w, h, false);
      this.composer.setSize(w, h);
      this.bloomPass.setSize(w, h);
    };
    window.addEventListener("resize", this._onResize);
  }

  start() {
    this.startTime = performance.now();
    const tick = (now) => {
      if (this.disposed) return;
      const elapsed = (now - this.startTime) / 1000;
      this._update(elapsed);
      this.composer.render();

      if (elapsed >= TOTAL_DURATION && !this.finished) {
        this.finished = true;
        if (this.callbacks.onComplete) {
          this.callbacks.onComplete();
        }
        return;
      }
      this.rafId = requestAnimationFrame(tick);
    };
    this.rafId = requestAnimationFrame(tick);
  }

  _assignShardOriginsOnce() {
    if (this._shatterInitialized) return;
    this._shatterInitialized = true;
    const dupBoxes = this.heroFiles.filter((f) => f.isDuplicate);
    this.shardData.forEach((sd, idx) => {
      const source = dupBoxes[idx % dupBoxes.length];
      sd.origin.copy(source.container.position);
      sd.origin.x += (Math.random() - 0.5) * 0.9;
      sd.origin.y += (Math.random() - 0.5) * 1.1;
    });
    this.dustMeta.forEach((dm, idx) => {
      const source = dupBoxes[idx % dupBoxes.length];
      dm.origin.copy(source.container.position);
    });
  }

  _update(t) {
    if (this.audio) {
      this.audio.updateTimeline(t);
    }

    // Scene index & progress HUD callbacks
    let sceneIdx = 1;
    let sceneLabel = "THE DARKNESS";
    if (t >= 8.5) {
      sceneIdx = 7;
      sceneLabel = "DASHBOARD HANDOFF";
    } else if (t >= 6.5) {
      sceneIdx = 6;
      sceneLabel = "STORAGE INFRASTRUCTURE";
    } else if (t >= 5.0) {
      sceneIdx = 5;
      sceneLabel = "DUPLICATE PURGE";
    } else if (t >= 4.0) {
      sceneIdx = 4;
      sceneLabel = "SHA-256 VERIFICATION";
    } else if (t >= 2.5) {
      sceneIdx = 3;
      sceneLabel = "DUPLICATE DETECTION";
    } else if (t >= 1.0) {
      sceneIdx = 2;
      sceneLabel = "FILE MATERIALIZATION";
    }

    if (this.callbacks.onProgress) {
      this.callbacks.onProgress(t, TOTAL_DURATION, sceneIdx, sceneLabel);
    }

    // Background transition: pure black (0s) -> #151515 (2.2s..10s)
    const bgBlend = smoothstep(0.4, 2.2, t);
    const endBlend = smoothstep(8.7, 9.85, t);
    this.scene.background.setRGB(
      (0x15 / 255) * bgBlend,
      (0x15 / 255) * bgBlend,
      (0x15 / 255) * bgBlend
    );
    this.scene.fog.color.copy(this.scene.background);

    // Scene 1: Distant red light & volumetric beam
    const s1Reveal = smoothstep(0.05, 1.1, t) * (1 - smoothstep(5.8, 6.8, t));
    this.redCoreLight.intensity = 4.5 * s1Reveal;
    this.horizonHalo.material.opacity = 0.72 * s1Reveal;
    this.volumetricBeam.material.opacity = 0.085 * s1Reveal;
    this.ambientMotes.rotation.y = t * 0.025;
    this.ambientMotes.material.opacity = 0.38 * (1 - endBlend);

    // Camera choreography across 7 continuous acts
    if (t < 2.5) {
      const p = easeInOutCubic(t / 2.5);
      this.camera.position.set(0, 0.35 - p * 0.15, 22 - p * 11.2);
      this.camera.lookAt(0, 0.1, -6);
    } else if (t < 4.5) {
      const p = easeInOutCubic((t - 2.5) / 2.0);
      const orbitAngle = p * 0.42;
      const radius = 10.8 - p * 1.3;
      this.camera.position.set(
        Math.sin(orbitAngle) * radius,
        0.2 + Math.sin(p * Math.PI) * 0.9,
        Math.cos(orbitAngle) * radius
      );
      this.camera.lookAt(0, 0.2, 0);
    } else if (t < 6.5) {
      const p = easeInOutCubic((t - 4.5) / 2.0);
      this.camera.position.set(
        (1 - p) * 3.8,
        1.0 - p * 0.7,
        9.4 + p * 1.4
      );
      this.camera.lookAt(0, 0.1, -4 * p);
    } else if (t < 8.5) {
      // Dramatic low-angle fly-through down the server corridor
      const p = easeInOutCubic((t - 6.5) / 2.0);
      this.camera.position.set(
        Math.sin(p * Math.PI) * 0.85,
        0.1 - p * 1.6,
        10.8 - p * 54.0
      );
      this.camera.lookAt(0, 1.5, -110);
    } else {
      // Pull back & dissolve into dashboard
      const p = easeInOutCubic((t - 8.5) / 1.5);
      this.camera.position.set(0, -1.5 + p * 1.8, -43.2 + p * 22.0);
      this.camera.lookAt(0, 1.2, -110);
    }

    // Scene 2-5: Background & Hero smoked-glass file boxes
    const fileFadeOut = 1 - smoothstep(6.3, 7.1, t);
    this.fileClusterGroup.visible = fileFadeOut > 0.01;
    if (this.fileClusterGroup.visible) {
      for (let i = 0; i < this.bgBoxCount; i++) {
        const d = this.bgBoxData[i];
        const appear = easeOutExpo(smoothstep(1.0 + d.delay * 0.8, 2.3 + d.delay * 0.5, t));
        const sc = d.scale * appear * fileFadeOut;
        this.dummy.position.set(
          d.pos.x,
          d.pos.y + Math.sin(t * d.speed + i) * 0.35,
          d.pos.z
        );
        this.dummy.rotation.set(
          d.rot.x + t * 0.15 * d.speed,
          d.rot.y + t * 0.22 * d.speed,
          d.rot.z
        );
        this.dummy.scale.setScalar(Math.max(0.0001, sc));
        this.dummy.updateMatrix();
        this.bgBoxesMesh.setMatrixAt(i, this.dummy.matrix);
      }
      this.bgBoxesMesh.instanceMatrix.needsUpdate = true;

      const convergeP = easeInOutCubic(smoothstep(2.5, 3.9, t));
      const tetherPosAttr = this.tetherLines.geometry.attributes.position;
      let tetherVert = 0;
      const anchors = new Map();

      this.heroFiles.forEach((f, idx) => {
        if (!f.isDuplicate) anchors.set(f.groupIdx, f.container.position);

        const appear = easeOutExpo(smoothstep(1.05 + f.delay * 0.6, 2.15 + f.delay * 0.4, t));
        f.container.position.lerpVectors(f.startPos, f.targetPos, convergeP);
        f.container.position.y += Math.sin(t * 1.4 + idx) * 0.08 * (1 - convergeP * 0.5);

        f.container.rotation.set(
          f.rotOffset.x * (1 - convergeP * 0.75) + Math.sin(t * 0.8 + idx) * 0.06,
          f.rotOffset.y * (1 - convergeP * 0.75) + Math.cos(t * 0.7 + idx) * 0.08,
          f.rotOffset.z * (1 - convergeP * 0.75)
        );

        // Synchronized internal red illumination in Scene 3 & 4
        const syncPulse = 0.5 + 0.5 * Math.sin(t * 7.2 + f.groupIdx * 1.3);
        const scanFlash = smoothstep(4.0, 4.95, t) * (1 - smoothstep(5.1, 5.5, t));
        f.coreMat.opacity = 0.32 + 0.45 * convergeP * syncPulse + 0.25 * scanFlash;
        f.glassMat.emissiveIntensity = 0.06 + 0.25 * convergeP * syncPulse + 0.45 * scanFlash;

        if (f.isDuplicate) {
          // Scene 5: Glass fractures at 5.0..5.35, shatter at 5.35
          if (t >= 5.0 && t < 5.36) {
            const fracP = smoothstep(5.0, 5.34, t);
            f.fractureMesh.material.opacity = fracP;
            f.edgeMat.color.setHex(SIGNAL_RED);
            f.container.position.x += (Math.random() - 0.5) * 0.04 * fracP;
          } else if (t >= 5.36) {
            f.shattered = true;
            f.container.visible = false;
          } else {
            f.container.visible = true;
            f.container.scale.setScalar(Math.max(0.001, appear * fileFadeOut));
          }
        } else {
          // Original files get a protective warm-white outline in Scene 5
          if (t >= 5.0) {
            f.edgeMat.color.setHex(WARM_WHITE);
            f.glassMat.emissive.setHex(0x282623);
          }
          f.container.scale.setScalar(Math.max(0.001, appear * fileFadeOut));
        }

        if (f.isDuplicate && t >= 2.5 && t < 4.1) {
          const anchor = anchors.get(f.groupIdx) || f.targetPos;
          tetherPosAttr.setXYZ(tetherVert++, f.container.position.x, f.container.position.y, f.container.position.z);
          tetherPosAttr.setXYZ(tetherVert++, anchor.x, anchor.y, anchor.z);
        }
      });

      while (tetherVert < this.heroFiles.length * 2) {
        tetherPosAttr.setXYZ(tetherVert++, 0, 0, 0);
      }
      tetherPosAttr.needsUpdate = true;
      this.tetherMat.opacity =
        0.55 * smoothstep(2.55, 3.0, t) * (1 - smoothstep(3.8, 4.15, t));
    }

    // Scene 4: Sweeping Red SHA-256 Scanning Beam
    if (t >= 3.95 && t <= 5.15) {
      const scanP = smoothstep(4.0, 4.95, t);
      const beamAlpha = smoothstep(3.95, 4.12, t) * (1 - smoothstep(4.88, 5.12, t));
      this.scanRig.visible = true;
      this.scanRig.position.z = -5.5 + scanP * 11.0;
      this.scanSheet.material.opacity = 0.16 * beamAlpha;
      this.scanLaserLine.material.opacity = 0.92 * beamAlpha;
      this.hexSprites.forEach((sp, i) => {
        sp.material.opacity = 0.78 * beamAlpha * (0.6 + 0.4 * Math.sin(t * 10 + i));
      });
    } else {
      this.scanRig.visible = false;
    }

    // Scene 5 & 6: Slow-motion glass shards & digital dust streaming into server corridor
    if (t >= 5.34) {
      this._assignShardOriginsOnce();
      const dtShatter = t - 5.34;
      // Slow-motion curve in Scene 5
      const slowMo = dtShatter < 1.15 ? dtShatter * 0.42 : 0.48 + (dtShatter - 1.15) * 1.1;

      // Glass shards fade out as they disintegrate into dust
      const shardFade = 1 - smoothstep(5.95, 6.65, t);
      this.shardsMesh.visible = shardFade > 0.01;
      if (this.shardsMesh.visible) {
        this.shardsMesh.material.opacity = shardFade * 0.95;
        for (let i = 0; i < this.shardCount; i++) {
          const sd = this.shardData[i];
          this.dummy.position.set(
            sd.origin.x + sd.vel.x * slowMo,
            sd.origin.y + sd.vel.y * slowMo - 0.35 * slowMo * slowMo,
            sd.origin.z + sd.vel.z * slowMo
          );
          this.dummy.rotation.set(
            sd.rotSpeed.x * slowMo,
            sd.rotSpeed.y * slowMo,
            sd.rotSpeed.z * slowMo
          );
          this.dummy.scale.setScalar(sd.scale * shardFade);
          this.dummy.updateMatrix();
          this.shardsMesh.setMatrixAt(i, this.dummy.matrix);
        }
        this.shardsMesh.instanceMatrix.needsUpdate = true;
      }

      // Dust particles explode outward, then flow into server infrastructure, then surge toward viewer
      const flowToInfra = easeInOutCubic(smoothstep(5.8, 7.6, t));
      const surgeToCamera = easeInOutCubic(smoothstep(8.55, 9.75, t));
      const dustAttr = this.dustPoints.geometry.attributes.position;

      for (let i = 0; i < this.dustCount; i++) {
        const dm = this.dustMeta[i];
        const explodeX = dm.origin.x + dm.burstDir.x * Math.min(1.6, slowMo * 1.2);
        const explodeY = dm.origin.y + dm.burstDir.y * Math.min(1.6, slowMo * 1.2);
        const explodeZ = dm.origin.z + dm.burstDir.z * Math.min(1.6, slowMo * 1.2);

        let x = explodeX + (dm.corridorX - explodeX) * flowToInfra;
        let y = explodeY + (dm.corridorY - explodeY) * flowToInfra;
        let z = explodeZ + (dm.corridorZ - explodeZ) * flowToInfra;

        if (flowToInfra > 0.1) {
          x += Math.sin(t * 2.2 + dm.phase) * 0.45 * flowToInfra;
          y += Math.cos(t * 1.8 + dm.phase) * 0.35 * flowToInfra;
        }

        if (surgeToCamera > 0) {
          x *= 1 + surgeToCamera * 0.85;
          y *= 1 - surgeToCamera * 0.25;
          z = z + (this.camera.position.z + 4 - z) * surgeToCamera;
        }

        dustAttr.setXYZ(i, x, y, z);
      }
      dustAttr.needsUpdate = true;
      this.dustMat.opacity =
        0.92 * smoothstep(5.34, 5.6, t) * (1 - smoothstep(9.35, 9.95, t));
    }

    // Scene 6: Massive Red-Lit Graphite Server Infrastructure
    const infraVisible = t >= 5.9;
    this.infraGroup.visible = infraVisible;
    if (infraVisible) {
      const infraPower = smoothstep(6.2, 7.7, t) * (1 - smoothstep(9.2, 9.95, t));
      this.infraSpotLight.intensity = 9.0 * infraPower;
      this.infraSpotLight.position.z = this.camera.position.z - 22;

      // Gradually illuminate red tower LEDs row-by-row as particle wave arrives
      for (let i = 0; i < this.ledData.length; i++) {
        const led = this.ledData[i];
        const waveOn = smoothstep(led.threshold - 0.12, led.threshold + 0.1, infraPower);
        const flicker = 0.72 + 0.28 * Math.sin(t * 6.5 + led.phase);
        const lum = waveOn * flicker * (1 - endBlend);
        this.tempColor.setRGB(
          0.08 + lum * 0.92,
          0.08 + lum * 0.19,
          0.08 + lum * 0.14
        );
        this.ledsMesh.setColorAt(i, this.tempColor);
      }
      this.ledsMesh.instanceColor.needsUpdate = true;

      // Animated vertical red data conduits
      for (let i = 0; i < this.streamData.length; i++) {
        const st = this.streamData[i];
        const pulse = 0.5 + 0.5 * Math.sin(t * st.speed + st.phase);
        this.dummy.position.set(st.x, 6.5, st.z);
        this.dummy.rotation.set(0, 0, 0);
        this.dummy.scale.set(
          0.8 + pulse * 0.7,
          0.5 + infraPower * (0.4 + 0.3 * pulse),
          0.8 + pulse * 0.7
        );
        this.dummy.updateMatrix();
        this.streamsMesh.setMatrixAt(i, this.dummy.matrix);
      }
      this.streamsMesh.instanceMatrix.needsUpdate = true;

      // Drifting volumetric smoke clouds
      this.smokeSprites.forEach((s) => {
        s.sp.material.opacity = 0.24 * infraPower * (1 - endBlend);
        s.sp.position.x = s.baseX + Math.sin(t * 0.35 + s.phase) * 1.4;
      });
    }

    // Scene 7: Smooth bloom softening into clean #151515 dashboard handoff
    this.bloomPass.strength = 0.42 * (1 - endBlend * 0.85);
  }

  dispose() {
    this.disposed = true;
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
    }
    window.removeEventListener("resize", this._onResize);
    this.composer.dispose();
    this.renderer.dispose();
  }
}
