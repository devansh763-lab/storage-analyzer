/**
 * Procedural Web Audio API sound engine for "THE DUPLICATE PURGE".
 * Never forces autoplay: begins muted until explicitly enabled by the user.
 */
export class CinematicAudioEngine {
  constructor() {
    this.ctx = null;
    this.masterGain = null;
    this.muted = true;
    this.initialized = false;
    this.triggeredEvents = new Set();
    this.ambienceOscs = [];
  }

  isMuted() {
    return this.muted;
  }

  toggleMute() {
    if (!this.initialized) {
      this._initContext();
    }
    this.muted = !this.muted;
    if (this.ctx && this.masterGain) {
      if (this.ctx.state === "suspended" && !this.muted) {
        this.ctx.resume().catch(() => {});
      }
      const now = this.ctx.currentTime;
      this.masterGain.gain.cancelScheduledValues(now);
      this.masterGain.gain.setTargetAtTime(this.muted ? 0.0 : 0.45, now, 0.08);
    }
    return this.muted;
  }

  _initContext() {
    if (this.initialized) return;
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      this.ctx = new AudioCtx();
      this.masterGain = this.ctx.createGain();
      this.masterGain.gain.value = 0.0;
      this.masterGain.connect(this.ctx.destination);
      this._startAmbience();
      this.initialized = true;
    } catch (_) {
      this.initialized = false;
    }
  }

  _startAmbience() {
    if (!this.ctx || !this.masterGain) return;
    const now = this.ctx.currentTime;

    const filter = this.ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(140, now);
    filter.Q.value = 2.0;
    filter.connect(this.masterGain);

    const freqs = [41.2, 61.74, 82.41];
    freqs.forEach((freq, idx) => {
      const osc = this.ctx.createOscillator();
      osc.type = idx === 0 ? "sine" : "triangle";
      osc.frequency.setValueAtTime(freq, now);

      const g = this.ctx.createGain();
      g.gain.setValueAtTime(idx === 0 ? 0.36 : 0.12, now);
      osc.connect(g);
      g.connect(filter);
      osc.start(now);
      this.ambienceOscs.push({ osc, gain: g, filter });
    });
  }

  updateTimeline(elapsedSec) {
    if (!this.initialized || this.muted || !this.ctx) return;

    if (elapsedSec >= 1.2 && !this.triggeredEvents.has("materialize")) {
      this.triggeredEvents.add("materialize");
      this._playSoftPulse(220, 0.45, 0.08);
    }
    if (elapsedSec >= 2.6 && !this.triggeredEvents.has("converge")) {
      this.triggeredEvents.add("converge");
      this._playSoftPulse(164.8, 0.7, 0.1);
    }
    if (elapsedSec >= 4.0 && !this.triggeredEvents.has("scan")) {
      this.triggeredEvents.add("scan");
      this._playScanSweep();
    }
    if (elapsedSec >= 5.32 && !this.triggeredEvents.has("shatter")) {
      this.triggeredEvents.add("shatter");
      this._playGlassShatter();
    }
    if (elapsedSec >= 6.6 && !this.triggeredEvents.has("infra")) {
      this.triggeredEvents.add("infra");
      this._playInfraSwell();
    }
    if (elapsedSec >= 8.7 && !this.triggeredEvents.has("fadeout")) {
      this.triggeredEvents.add("fadeout");
      const now = this.ctx.currentTime;
      this.masterGain.gain.setTargetAtTime(0.0, now, 0.45);
    }
  }

  _playSoftPulse(freq, dur, level) {
    const now = this.ctx.currentTime;
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(freq, now);
    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.exponentialRampToValueAtTime(level, now + 0.08);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + dur);
    osc.connect(gain);
    gain.connect(this.masterGain);
    osc.start(now);
    osc.stop(now + dur + 0.05);
  }

  _playScanSweep() {
    const now = this.ctx.currentTime;
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(420, now);
    osc.frequency.exponentialRampToValueAtTime(1240, now + 0.75);
    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.exponentialRampToValueAtTime(0.11, now + 0.15);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.9);
    osc.connect(gain);
    gain.connect(this.masterGain);
    osc.start(now);
    osc.stop(now + 0.95);
  }

  _playGlassShatter() {
    const now = this.ctx.currentTime;

    // Low sub-impact
    const sub = this.ctx.createOscillator();
    const subGain = this.ctx.createGain();
    sub.type = "sine";
    sub.frequency.setValueAtTime(88, now);
    sub.frequency.exponentialRampToValueAtTime(28, now + 0.65);
    subGain.gain.setValueAtTime(0.32, now);
    subGain.gain.exponentialRampToValueAtTime(0.0001, now + 0.7);
    sub.connect(subGain);
    subGain.connect(this.masterGain);
    sub.start(now);
    sub.stop(now + 0.75);

    // Filtered noise burst for crystalline fracture
    const bufferSize = Math.floor(this.ctx.sampleRate * 0.45);
    const buffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) {
      data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (bufferSize * 0.25));
    }
    const noise = this.ctx.createBufferSource();
    noise.buffer = buffer;
    const hp = this.ctx.createBiquadFilter();
    hp.type = "highpass";
    hp.frequency.setValueAtTime(2200, now);
    const nGain = this.ctx.createGain();
    nGain.gain.setValueAtTime(0.24, now);
    nGain.gain.exponentialRampToValueAtTime(0.0001, now + 0.45);
    noise.connect(hp);
    hp.connect(nGain);
    nGain.connect(this.masterGain);
    noise.start(now);

    // Crystalline shard pings
    [2640, 3520, 4186, 3136].forEach((freq, idx) => {
      const osc = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      const t0 = now + idx * 0.04;
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, t0);
      g.gain.setValueAtTime(0.06, t0);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.28);
      osc.connect(g);
      g.connect(this.masterGain);
      osc.start(t0);
      osc.stop(t0 + 0.3);
    });
  }

  _playInfraSwell() {
    const now = this.ctx.currentTime;
    this.ambienceOscs.forEach(({ filter }) => {
      filter.frequency.cancelScheduledValues(now);
      filter.frequency.setValueAtTime(140, now);
      filter.frequency.exponentialRampToValueAtTime(340, now + 1.1);
      filter.frequency.exponentialRampToValueAtTime(120, now + 2.2);
    });
  }

  dispose() {
    if (this.ctx) {
      this.ctx.close().catch(() => {});
      this.ctx = null;
    }
  }
}
