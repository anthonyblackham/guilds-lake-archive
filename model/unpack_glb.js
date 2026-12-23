// Turns a file packed by scripts/pack_glb.py back into an ordinary GLB (glTF 2.0 with KHR_mesh_quantization), for GLTFLoader.
// Takes and gives a Uint8Array; anything else than a packed file comes back untouched.
export function unpackGlb(src) {
  if (src.length < 8 || String.fromCharCode(...src.subarray(0, 4)) !== "FPK1") return src;
  const view = new DataView(src.buffer, src.byteOffset), headLen = view.getUint32(4, true);
  const { gltf, blocks } = JSON.parse(new TextDecoder().decode(src.subarray(8, 8 + headLen)));
  let json = new TextEncoder().encode(JSON.stringify(gltf)); const pad = -json.length & 3;
  const size = gltf.buffers[0].byteLength, at = 28 + json.length + pad, out = new Uint8Array(at + size), dv = new DataView(out.buffer);
  dv.setUint32(0, 0x46546c67, true); dv.setUint32(4, 2, true); dv.setUint32(8, out.length, true);
  dv.setUint32(12, json.length + pad, true); dv.setUint32(16, 0x4e4f534a, true); out.set(json, 20); out.fill(32, 20 + json.length, at - 8);
  dv.setUint32(at - 8, size, true); dv.setUint32(at - 4, 0x004e4942, true);
  let p = 8 + headLen;                                  // reading place
  const u16 = new Uint16Array(out.buffer, at, size >> 1), u32 = new Uint32Array(out.buffer, at, size >> 2), f32 = new Float32Array(out.buffer, at, size >> 2);
  for (const b of blocks) {
    const n = b.n;
    if (b.k === "r") { out.set(src.subarray(p, p + n), at + b.o); p += n; }
    else if (b.k === "q") {                             // points: 3 x 16 bits, 2 spare bytes
      for (let c = 0; c < 3; c++, p += 2 * n) for (let i = 0, v = 0, w = (b.o >> 1) + c; i < n; i++, w += 4) {
        const z = src[p + i] | src[p + n + i] << 8; v = v + ((z >>> 1) ^ -(z & 1)) & 0xffff; u16[w] = v;
      }
    } else if (b.k === "g") {                           // points of a large piece: floats, on the same grid
      for (let c = 0; c < 3; c++, p += 4 * n) for (let i = 0, v = 0, w = (b.o >> 2) + c; i < n; i++, w += 3) {
        const z = src[p + i] | src[p + n + i] << 8 | src[p + 2 * n + i] << 16 | src[p + 3 * n + i] << 24; v = v + ((z >>> 1) ^ -(z & 1)) | 0; f32[w] = v * b.s;
      }
    } else if (b.k === "n") {                           // normals: 3 x 8 bits, 1 spare byte
      for (let c = 0; c < 3; c++, p += n) for (let i = 0, v = 0, w = at + b.o + c; i < n; i++, w += 4) {
        const z = src[p + i]; v = v + ((z >>> 1) ^ -(z & 1)) & 0xff; out[w] = v;
      }
    } else if (b.k === "f") {                           // plain floats, bit for bit
      for (let c = 0; c < b.c; c++, p += 4 * n) for (let i = 0, v = 0, w = (b.o >> 2) + c; i < n; i++, w += b.c) {
        const z = src[p + i] | src[p + n + i] << 8 | src[p + 2 * n + i] << 16 | src[p + 3 * n + i] << 24; v = v + ((z >>> 1) ^ -(z & 1)) | 0; u32[w] = v;
      }
    } else {                                            // triangles: distance back from the next unused point
      const to = b.b === 2 ? u16 : u32; let top = 0, w = b.o / b.b;
      for (let i = 0; i < n; i++) {
        const z = (src[p + i] | src[p + n + i] << 8 | src[p + 2 * n + i] << 16 | src[p + 3 * n + i] << 24) >>> 0, v = top - ((z & 1) ? -((z + 1) / 2) : z / 2);
        to[w++] = v; if (v >= top) top = v + 1;
      }
      p += 4 * n;
    }
  }
  return out;
}
