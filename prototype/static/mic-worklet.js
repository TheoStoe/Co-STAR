// Mic capture: mono float input -> 16 kHz PCM s16le, posted as 80 ms frames (1280 samples).
const OUT_RATE = 16000;
const FRAME = 1280;

class MicProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.step = sampleRate / OUT_RATE; // input samples per output sample (1 if the context runs at 16 kHz)
    this.t = 0;      // position of the next output sample, in input samples relative to the current block
    this.prev = 0;   // last input sample of the previous block (index -1)
    this.buf = new Int16Array(FRAME);
    this.n = 0;
  }

  push(s) {
    s = s < -1 ? -1 : s > 1 ? 1 : s;
    this.buf[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff;
    if (this.n === FRAME) {
      this.port.postMessage(this.buf.buffer, [this.buf.buffer]);
      this.buf = new Int16Array(FRAME);
      this.n = 0;
    }
  }

  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    const n = ch.length;
    if (this.step === 1) {
      for (let i = 0; i < n; i++) this.push(ch[i]);
      return true;
    }
    // Linear resampling; t may be in [-1, 0) and then interpolates from the previous block's last sample.
    while (this.t <= n - 1) {
      const i = Math.floor(this.t);
      const f = this.t - i;
      const a = i < 0 ? this.prev : ch[i];
      const b = i + 1 < n ? ch[i + 1] : a;
      this.push(a + (b - a) * f);
      this.t += this.step;
    }
    this.t -= n;
    this.prev = ch[n - 1];
    return true;
  }
}

registerProcessor('mic-processor', MicProcessor);
