'use strict';
// Draws simulation/factory.js with WebGL 2. No other library. Lengths in metres, times in days since all material arrived.
const $ = s => document.querySelector(s);
const Q = new URLSearchParams(location.search);
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const mix = (a, b, k) => a + (b - a) * k;
const ease = k => { k = clamp(k); return k * k * (3 - 2 * k); };

const unpack = async s => new Response(new Blob([Uint8Array.from(atob(s), c => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer();

// ------------------------------------------------------------ small matrix kit, column order
const M4 = {
  mul(a, b) { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s; } return o; },
  persp(f, a, n, z) { const t = 1 / Math.tan(f / 2), o = new Float32Array(16); o[0] = t / a; o[5] = t; o[10] = (z + n) / (n - z); o[11] = -1; o[14] = 2 * z * n / (n - z); return o; },
  ortho(w, h, n, f) { const o = new Float32Array(16); o[0] = 1 / w; o[5] = 1 / h; o[10] = -2 / (f - n); o[14] = -(f + n) / (f - n); o[15] = 1; return o; },
  look(e, c, u = [0, 0, 1]) { const z = V3.norm(V3.sub(e, c)), x = V3.norm(V3.cross(u, z)), y = V3.cross(z, x); return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -V3.dot(x, e), -V3.dot(y, e), -V3.dot(z, e), 1]); },
};
const V3 = {
  sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], mul: (a, k) => [a[0] * k, a[1] * k, a[2] * k],
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  norm(a) { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }, mix: (a, b, k) => a.map((v, i) => mix(v, b[i], k)),
};

const VS = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D;
layout(location=0) in ivec4 a;             // x y z in 0.1 mm, number of the piece
uniform sampler2D uD; uniform int uBase;   // three texels for each piece
uniform float uT, uFly, uUnit;             // now, time in flight, metres per unit
uniform vec3 uPos, uSpot, uFrom, uOff, uAxis; uniform vec4 uRot; uniform float uTurn; uniform int uDir;
uniform mat4 uVP, uSun;
out vec3 vP; out vec4 vS; flat out int vC; out float vNew;
vec4 D(int i){ int k = uBase + i; return texelFetch(uD, ivec2(k & 1023, k >> 10), 0); }
void main(){
  int i = a.w * 3; vec4 A = D(i), B = D(i+1), E = D(i+2);
  vec3 p = vec3(a.xyz) * uUnit;
  vec3 lie = p - B.xyz; if (E.z > 0.) lie = vec3(lie.z - E.z, lie.y, B.w - lie.x);
  vec3 kit = uSpot + lie + vec3(A.zw, E.x);
  if (uTurn != 0.) { vec3 q = p - uAxis; float c = cos(uTurn), s = sin(uTurn);
    q = uDir == 0 ? vec3(q.x, c*q.y - s*q.z, s*q.y + c*q.z) : uDir == 1 ? vec3(c*q.x + s*q.z, q.y, c*q.z - s*q.x) : vec3(c*q.x - s*q.y, s*q.x + c*q.y, q.z); p = q + uAxis; }
  p += uOff;
  vec3 home = uPos + vec3(uRot.x*p.x - uRot.y*p.y, uRot.y*p.x + uRot.x*p.y, p.z);
  float e1 = smoothstep(0., 1., (uT - A.x + uFly) / uFly), e2 = smoothstep(0., 1., (uT - A.y + uFly) / uFly);
  vec3 src = uFrom + p - uOff - B.xyz;
  vec3 w = A.x <= 0. ? kit : mix(src, kit, e1) + vec3(0,0, 1.5 * sin(3.1416 * e1));
  w = mix(w, home, e2); w.z += .25 * sin(3.1416 * e2);
  vP = w; vC = int(E.y + .5); vNew = (1. - e2) * .35 + (e2 > 0. && e2 < 1. ? .5 : 0.);
  vS = uSun * vec4(w, 1.); gl_Position = uVP * vec4(w, 1.);
  if (A.x > 0. && uT < A.x - uFly) gl_Position = vec4(2., 2., 2., 1.);
}`;
// The hall at dusk: a glass wall behind the line and one beside the workshop. Made up, like the benches
const HALL = { y: 5.7, x: -12.6, h: 7.4 };
const LIGHT = `
const vec3 KEY = vec3(3.5, 2.5, 1.62);
uniform highp sampler2DShadow uShadow; uniform vec3 uEye, uL; uniform float uCode;
float noise(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(.06711056, .00583715)))); }
float shade(vec4 s, float nl){ vec3 q = s.xyz * .5 + .5; if (q.x < 0. || q.x > 1. || q.y < 0. || q.y > 1. || q.z > 1.) return 1.;
  float b = .0007 + .0016 * (1. - nl), r = 0.;
  for (int x = 0; x < 4; x++) for (int y = 0; y < 4; y++) r += texture(uShadow, vec3(q.xy + (vec2(x, y) - 1.5) * .00072, q.z - b)); return r / 16.; }
vec3 dusk(float h){ return mix(mix(vec3(1.02, .50, .27), vec3(.50, .40, .36), smoothstep(0., .42, h)), vec3(.055, .19, .26), smoothstep(.25, 1., h)); }
vec3 around(vec3 d){ float w = smoothstep(-.25, .75, max(d.y, -d.x * .8)), up = smoothstep(-.12, .12, d.z);  // what a shiny surface sees in this direction
  return mix(vec3(.030, .042, .042), mix(vec3(.035, .070, .076), dusk(clamp(d.z * 1.25, 0., 1.)) * .95, w) + vec3(.34, .42, .42) * smoothstep(.72, .98, d.z) * .5, up); }
vec3 tone(vec3 c){ c *= .80; return pow(clamp((c * (2.51 * c + .03)) / (c * (2.43 * c + .59) + .14), 0., 1.), vec3(1. / 2.2)); }
vec3 air(vec3 c, vec3 p){ float d = length(p - uEye); return mix(vec3(.020, .045, .048), c, exp(-d * d * .00042)); }
vec4 leave(vec3 c){ return uCode > 0. ? vec4(sqrt(clamp(c * .25, 0., 1.)), 1.) : vec4(tone(c) + (noise(gl_FragCoord.xy) - .5) / 255. * ${Q.has('film') ? '0.' : '1.'}, 1.); }`;  // a little noise hides steps in the sky. A film gets smaller without it
const FS = `#version 300 es
precision highp float; precision highp int;
in vec3 vP; in vec4 vS; flat in int vC; in float vNew; out vec4 o; uniform float uPick, uLive, uGo, uNear; uniform int uTint; uniform sampler2D uAO; uniform vec2 uPx;
const vec3 C[13] = vec3[13](vec3(.010,.27,.225), vec3(.52,.54,.535), vec3(.24,.27,.29), vec3(.055,.070,.076), vec3(.022,.026,.03), vec3(.74,.25,.07), vec3(.78,.33,.15), vec3(.20,.42,.46), vec3(.64,.60,.51), vec3(.028,.037,.041), vec3(.85,.62,.36), vec3(.026,.036,.040), vec3(.03,.10,.13));
const vec2 M[13] = vec2[13](vec2(.0,.40), vec2(.75,.36), vec2(.80,.30), vec2(.1,.45), vec2(.2,.42), vec2(0.,.48), vec2(.95,.26), vec2(.35,.12), vec2(0.,.46), vec2(0.,.50), vec2(0.,1.), vec2(0.,.42), vec2(0.,.85));  // metal, roughness
${LIGHT}
void main(){
  vec3 n = normalize(cross(dFdx(vP), dFdy(vP))), v = normalize(uEye - vP); if (dot(n, v) < 0.) n = -n;
  int k = uTint > 0 ? uTint : vC; vec3 c = C[k]; float m = M[k].x, g = M[k].y, nl = max(dot(n, uL), 0.), nv = max(dot(n, v), .02), s = nl > 0. ? shade(vS, nl) : 0.;
  float ao = uNear > 0. ? texture(uAO, gl_FragCoord.xy * uPx).r : 1.;
  vec3 h = normalize(uL + v), F0 = mix(vec3(.045), c, m); float nh = max(dot(n, h), 0.), a = g * g, q = nh * nh * (a * a - 1.) + 1.;
  vec3 F = F0 + (1. - F0) * pow(1. - max(dot(h, v), 0.), 5.), sp = F * min(a * a / (q * q) * .5 / mix(2. * nl * nv, nl + nv, a), 5.);
  vec3 wide = vec3(.045, .076, .083) + vec3(.075, .122, .130) * (n.z * .5 + .5) + dusk(.3) * .34 * pow(max(n.y * .55 + .45, 0.), 2.) + dusk(.4) * .20 * max(-n.x, 0.) + vec3(.10, .055, .030) * max(-n.z, 0.);
  vec3 E = around(reflect(-v, n)) * (F0 + (max(vec3(1. - g), F0) - F0) * pow(1. - nv, 5.)) * mix(1.15, .55, g);
  vec3 L = c * (1. - m * .72) * (wide * ao * 1.25 + KEY * nl * s * mix(1., ao, .5)) + KEY * nl * s * sp * .75 * mix(1., ao, .5) + E * mix(ao, 1., .15);
  L += c * vNew * .8 + c * uGo * (k == 0 ? 0. : .8); L = mix(L, vec3(1.25, .62, .26), uPick * (.20 + .55 * pow(1. - nv, 2.))); if (k == 10) L = c * uLive * 1.5;
  o = leave(air(L, vP));
}`;
const FLOOR_VS = `#version 300 es
precision highp float; layout(location=0) in vec2 a; uniform mat4 uVP, uSun; out vec3 vP; out vec4 vS; void main(){ vP = vec3(a * 60., 0.); vS = uSun * vec4(vP, 1.); gl_Position = uVP * vec4(vP, 1.); }`;
const FLOOR_FS = `#version 300 es
precision highp float; in vec3 vP; in vec4 vS; out vec4 o; uniform vec4 uZone[4]; uniform sampler2D uAO, uMirror; uniform vec2 uPx; uniform float uNear, uGloss;
${LIGHT}
float line(vec2 p, vec4 z){ vec2 d = abs(p - (z.xy + z.zw) * .5) - (z.zw - z.xy) * .5; float e = max(d.x, d.y), w = fwidth(e); return 1. - smoothstep(.022, .022 + w * 1.5, abs(e)); }
float cell(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); vec4 h = fract(sin(vec4(0., 1., 57., 58.) + dot(i, vec2(1., 57.))) * 43758.5453); return mix(mix(h.x, h.y, f.x), mix(h.z, h.w, f.x), f.y); }
void main(){
  float cloud = cell(vP.xy * .55) * .5 + cell(vP.xy * 1.7 + 9.) * .3 + cell(vP.xy * 6. + 3.) * .2, far = clamp(1. - length(fwidth(vP.xy)) * 3., 0., 1.);
  vec2 g = abs(fract(vP.xy / 3.1 - .5) - .5) * 3.1, w = fwidth(vP.xy); float joint = (1. - smoothstep(.006, .006 + max(w.x, w.y) * 1.4, min(g.x, g.y))) * .5 * far;
  float s = shade(vS, 1.), z = 0., ao = uNear > 0. ? texture(uAO, gl_FragCoord.xy * uPx).r : 1.; for (int i = 0; i < 4; i++) z = max(z, line(vP.xy, uZone[i]));
  vec3 v = normalize(uEye - vP), r = reflect(-v, vec3(0, 0, 1)); float nv = max(v.z, .02), k = mix(.09, .80, pow(1. - nv, 3.2)) * mix(.72, 1., cloud);
  vec3 c = vec3(.027, .040, .043) * mix(.74, 1.20, cloud) * (1. - joint); c = mix(c, vec3(.40, .175, .070), z * .60);
  vec3 seen = around(r);
  if (uGloss > 0.) { seen = vec3(0.); vec2 u = gl_FragCoord.xy * uPx; float t = 0.; for (int i = -1; i < 2; i++) for (int j = -1; j < 2; j++) { float q = 1. / (1. + float(i * i + j * j)); vec3 e = textureLod(uMirror, u + vec2(float(j) * 1.8, float(i) * 4.6) * uPx * 2., 2.).rgb; seen += e * e * 4. * q; t += q; } seen /= t; }
  vec3 L = c * ((vec3(.075, .120, .126) + dusk(.3) * .16) * ao * 1.25 + KEY * uL.z * s * mix(1., ao, .3)) * (1. - k * .45) + seen * k * mix(ao, 1., .5);
  o = leave(air(L, vP));
}`;
const WALL_VS = `#version 300 es
precision highp float; layout(location=0) in vec2 a; uniform mat4 uVP; uniform vec3 uHall; uniform int uSide; out vec3 vP; out vec2 vU;
void main(){ float k = a.x * .5 + .5, h = (a.y * .5 + .5) * uHall.z; vP = uSide == 0 ? vec3(mix(uHall.x, 60., k), uHall.y, h) : vec3(uHall.x, mix(-60., uHall.y, k), h); vU = vec2(uSide == 0 ? vP.x - uHall.x : uHall.y - vP.y, h); gl_Position = uVP * vec4(vP, 1.); }`;
const WALL_FS = `#version 300 es
precision highp float; in vec3 vP; in vec2 vU; out vec4 o; uniform vec3 uHall;
${LIGHT}
float bar(float x, float step, float half_){ float d = abs(fract(x / step - .5) - .5) * step, w = fwidth(x); return (1. - smoothstep(half_ - w * .5, half_ + w, d)) * min(1., half_ * 2.4 / w); }
void main(){
  float h = vU.y / uHall.z, f = max(max(bar(vU.x, 1.52, .024), bar(vU.x, 6.08, .11)), bar(vU.y - .95, 1.72, .024)); f = max(f, 1. - smoothstep(.93, .97, vU.y)); f = max(f, smoothstep(.955, .965, h));
  vec3 L = dusk(h) * (.66 + .22 * exp(-abs(vP.x - 3.) * .07)); L = mix(L, vec3(.011, .019, .020) + dusk(.2) * .02, f);
  o = leave(air(L, vP));
}`;
// Soft dark where things meet: compares the depth around each point. Then two passes that smooth it without crossing edges
const FULL_VS = `#version 300 es
layout(location=0) in vec2 a; void main(){ gl_Position = vec4(a, 0., 1.); }`;
const AO_FS = `#version 300 es
precision highp float; precision highp sampler2D; uniform sampler2D uZ; uniform vec4 uLens; uniform vec2 uPx; out vec4 o;
float deep(vec2 u){ float d = textureLod(uZ, u, 0.).r * 2. - 1.; return 2. * uLens.z * uLens.w / (uLens.w + uLens.z - d * (uLens.w - uLens.z)); }
vec3 at(vec2 u){ float z = deep(u); return vec3((u * 2. - 1.) * uLens.xy * z, -z); }
void main(){
  vec2 u = gl_FragCoord.xy * uPx, X = vec2(uPx.x, 0.), Y = vec2(0., uPx.y); vec3 p = at(u); float z = -p.z; vec2 keep = vec2(floor(min(z / 64., 1.) * 255.) / 255., fract(min(z / 64., 1.) * 255.));
  if (z > 60.) { o = vec4(1., keep, 1.); return; }
  vec3 a = at(u + X) - p, b = p - at(u - X), c = at(u + Y) - p, d = p - at(u - Y), n = normalize(cross(abs(a.z) < abs(b.z) ? a : b, abs(c.z) < abs(d.z) ? c : d));
  float w = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))), sum = 0.;
  for (int k = 0; k < 2; k++) { float R = k == 0 ? .16 : .60, R2 = R * R, rs = min(R / uLens.y / z * .5, .22), part = 0.;
    for (int i = 0; i < 11; i++) { float q = (float(i) + .5 + w * .5) / 11., t = q * 6.2832 * 4. + w * 6.2832; vec3 e = at(u + vec2(cos(t) * uLens.y / uLens.x, sin(t)) * rs * q) - p; float ee = dot(e, e), f = max(1. - ee / R2, 0.); part += f * f * max((dot(e, n) - .006 - z * .0012) / sqrt(ee + 1e-5), 0.); }
    sum += part / 11. * (k == 0 ? 2.8 : 3.4); }
  o = vec4(pow(max(0., 1. - sum), 1.35), keep, 1.);
}`;
const SOFT_FS = `#version 300 es
precision highp float; uniform sampler2D uZ; uniform vec2 uPx, uWay; out vec4 o; float deep(vec4 t){ return (t.g + t.b / 255.) * 64.; }
void main(){ vec2 u = gl_FragCoord.xy * uPx; vec4 m = textureLod(uZ, u, 0.); float z = deep(m), s = m.r, t = 1.; for (int i = -4; i < 5; i++) if (i != 0) { vec4 e = textureLod(uZ, u + uWay * float(i) * uPx, 0.); float w = exp(-float(i * i) * .09) * max(0., 1. - abs(deep(e) - z) / (.05 + z * .012)); s += e.r * w; t += w; } o = vec4(s / t, m.gb, 1.); }`;

(async () => {
  const gl = $('#c').getContext('webgl2', { antialias: true, preserveDrawingBuffer: Q.has('film') });
  if (!gl) { $('#now').textContent = 'This browser has no WebGL 2, so the 3D view cannot start. The film on the project page shows the same run.'; return; }
  const plan = JSON.parse(new TextDecoder().decode(await unpack(FACTORY.plan))), raw = await unpack(FACTORY.shapes);
  const film = Q.has('film'); if (film) document.body.classList.add('film'); if (Q.has('still')) document.body.classList.add('still');

  const prog = (v, f) => { const p = gl.createProgram(); for (const [k, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const h = gl.createShader(k); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(h)); gl.attachShader(p, h); }
    gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p));
    const U = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; U[n.replace('[0]', '')] = gl.getUniformLocation(p, n); } return { p, U }; };
  const main = prog(VS, FS), dark = prog(VS, '#version 300 es\nprecision highp float; void main(){}'), ground = prog(FLOOR_VS, FLOOR_FS), under = prog(FLOOR_VS, '#version 300 es\nprecision highp float; void main(){}'), wall = prog(WALL_VS, WALL_FS), hollow = prog(FULL_VS, AO_FS), soften = prog(FULL_VS, SOFT_FS);

  // ---------------------------------------------------------- places on the floor
  const SHOP = [-9.2, -7.2, -4.4, 3.4], PILE = [-3.9, -.1, -.6, 3.2], BENCH = [-3.9, -7.2, 10.4, -.9], LINE = [-.3, -.3, 6.3, 3.3];
  const texels = [], things = [];
  const vao = (v, f) => { const a = gl.createVertexArray(); gl.bindVertexArray(a); const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, v, gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribIPointer(0, 4, gl.SHORT, 0, 0);
    const e = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, e); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, f, gl.STATIC_DRAW); return a; };
  // pieces lie side by side in rows, in layers when the place is full
  const flat = s => s[2] > 1.4 * Math.max(s[0], s[1]) && s[2] > .12, laid = s => flat(s) ? [s[2], s[1], s[0]] : s;
  const pack = (S, w, d) => { const o = [], I = S.map((_, i) => i).sort((a, b) => S[b][0] * S[b][1] - S[a][0] * S[a][1]); let x = 0, y = 0, z = 0, row = 0, top = 0;
    for (const i of I) { const [a, b, c] = S[i]; if (x && x + a > w) { x = 0; y += row + .012; row = 0; } if (y && y + b > d) { x = y = row = 0; z += top + .01; top = 0; }
      o[i] = [x + a / 2 - w / 2, y + b / 2 - d / 2, z]; x += a + .012; row = Math.max(row, b); top = Math.max(top, c); } return o; };
  const boxes = B => { const v = new Int16Array(B.length * 32), f = new Uint32Array(B.length * 36), F = [0, 2, 3, 0, 3, 1, 4, 5, 7, 4, 7, 6, 0, 1, 5, 0, 5, 4, 2, 6, 7, 2, 7, 3, 0, 4, 6, 0, 6, 2, 1, 3, 7, 1, 7, 5];
    B.forEach((b, n) => { for (let i = 0; i < 8; i++) { for (let k = 0; k < 3; k++) v[n * 32 + i * 4 + k] = Math.round((b[k] + (i >> k & 1 ? b[k + 3] : 0)) * 1000); v[n * 32 + i * 4 + 3] = n; } F.forEach((q, j) => f[n * 36 + j] = q + n * 8); }); return vao(v, f); };
  // large pieces first, so that shadow, mirror and distant machines can leave out what is too small to see
  const SIZES = [0, 12, 20, 30, 45, 70, 110, 180];
  const sorted = t => { const v = new Int16Array(raw, t.v, t.nv * 4), f = new Uint32Array(raw, t.f, t.nf), big = t.pieces.map(q => Math.hypot(...q.slice(7))); t.upto = t.groups.map(([, off, n]) => { const T = []; for (let i = off; i < off + n; i += 3) T.push([big[v[f[i] * 4 + 3]], f[i], f[i + 1], f[i + 2]]); T.sort((a, b) => b[0] - a[0]); T.forEach((q, i) => f.set(q.slice(1), off + 3 * i)); return SIZES.map(s => 3 * T.filter(q => q[0] >= s).length); }); return f; };
  const inspect = [-5.4, -2.6, 1.05];

  const small = plan.machines.filter(m => m.type === 'N02'), big = plan.machines.filter(m => m.type !== 'N02').sort((a, b) => a.build[0] - b.build[0]);
  const spot = {};
  small.forEach((m, i) => spot[m.name] = [-3.35 + (i % 8) * .58, -1.45 - Math.floor(i / 8) * .62]);
  { let c = 0; const cells = []; for (let r = 0; r < 5; r++) for (let q = 0; q < 12; q++) { const x = -3.25 + q * 1.18, y = -6.6 + r * 1.2; if (!(r >= 3 && x < 1.4)) cells.push([x, y]); }
    cells.sort((a, b) => b[1] - a[1] || a[0] - b[0]); big.forEach(m => spot[m.name] = cells[c++] || [10.9, -6.6 + (c - cells.length) * 1.2]); }

  const machines = plan.machines.map(m => {
    const t = plan.types[m.type], base = texels.length / 4, n = t.pieces.length, w = m.type === 'N02' ? .46 : .95;
    t.vao ||= vao(new Int16Array(raw, t.v, t.nv * 4), sorted(t));
    const size = t.pieces.map(p => p.slice(7).map(v => v / 1000)), kit = pack(size.map(laid), w, w), steps = Math.max(...t.pieces.map(p => p[2])) + 1, tall = t.size[2] > 1200, top = tall ? .02 : m.type === 'N02' ? .5 : .76;
    t.pieces.forEach((p, i) => { const fit = mix(m.build[0], m.build[1], (p[2] + .6) / (steps + .2)); texels.push(m.made[i], fit, kit[i][0], kit[i][1], p[4] / 1000, p[5] / 1000, p[6] / 1000 - p[9] / 2000, size[i][0] / 2, kit[i][2] + top, p[1], flat(size[i]) ? size[i][2] / 2 : 0, 0); });
    const a = m.sign[0] < 0 ? Math.PI : 0, y = m.yaw * Math.PI / 180, r = (q, k) => [q[0] * Math.cos(k) - q[1] * Math.sin(k), q[0] * Math.sin(k) + q[1] * Math.cos(k), q[2]];
    const o = r(V3.add(r(t.origin, a), m.mount), y), place = V3.mul(V3.add(o, m.offset), .001);
    return { ...m, t, base, n, spot: [...spot[m.name], 0], top, place, turn: a + y, steps };
  });

  // the frame, the benches, the workshop and the people
  { const size = plan.frame.map(f => f.slice(4, 7).map(v => v / 1000)), P = pack(size.map(laid), 3.1, 3.1), base = texels.length / 4, last = Math.max(...plan.frame.map(f => f[8]));
    plan.frame.forEach((f, i) => texels.push(f[9], mix(plan.erect[0], plan.erect[1], (f[8] + 1) / (last + 1)), P[i][0] - 2.25, P[i][1] + 1.55, (f[1] + f[4] / 2) / 1000, (f[2] + f[5] / 2) / 1000, f[3] / 1000, size[i][0] / 2, P[i][2] + .02, f[7] === 0 ? Math.max(...f.slice(4, 7)) < 700 ? 2 : 0 : f[7] === 1 ? 2 : 3, flat(size[i]) ? size[i][2] / 2 : 0, 0));
    things.push({ vao: boxes(plan.frame.map(f => f.slice(1, 7).map(v => v / 1000))), n: plan.frame.length * 36, base }); }
  const solid = (B, colour) => { const base = texels.length / 4; B.forEach((b, i) => texels.push(0, 0, 0, 0, 0, 0, 0, 0, 0, Array.isArray(colour) ? colour[i] : b[6] ?? colour, 0, 0)); return { vao: boxes(B), n: B.length * 36, base }; };
  const table = (s, h) => solid(h < .1 ? [[-s, -s, 0, 2 * s, 2 * s, .02]] : [[-s, -s, h - .035, 2 * s, 2 * s, .03], ...[[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([a, b]) => [a * (s - .02) - .02, b * (s - .02) - .02, 0, .04, .04, h - .035])], 9);
  const BENCHES = { small: table(.25, .5), big: table(.49, .76), low: table(.49, .02) };
  // a person from round slices: [centre x, y, z, half width x, half width y] from the feet up
  const figure = () => { const P = [], F = [], base = texels.length / 4, N = 24; const tube = (L, c) => { const o = P.length / 4, id = texels.length / 12 - base / 3; texels.push(0, 0, 0, 0, 0, 0, 0, 0, 0, c, 0, 0);
      L.forEach(([x, y, z, a, b]) => { for (let i = 0; i < N; i++) { const w = 2 * Math.PI * i / N; P.push(...[x + a * Math.cos(w), y + b * Math.sin(w), z].map(v => Math.round(v * 1000)), id); } });
      for (let k = 0; k < L.length - 1; k++) for (let i = 0; i < N; i++) { const j = (i + 1) % N, a = o + k * N; F.push(a + i, a + j, a + N + j, a + i, a + N + j, a + N + i); } };
    for (const s of [-1, 1]) { tube([[.03, s * .1, 0, .13, .05], [.02, s * .1, .07, .11, .05], [0, s * .1, .12, .06, .06], [0, s * .1, .45, .07, .07], [0, s * .09, .85, .09, .085]], 12); tube([[0, s * .23, 1.38, .05, .045], [.06, s * .25, 1.1, .045, .045], [.3, s * .16, 1.04, .035, .035], [.36, s * .13, 1.05, .01, .01]], 12); }
    tube([[0, 0, .82, .11, .17], [0, 0, 1.0, .11, .16], [0, 0, 1.25, .12, .2], [0, 0, 1.4, .1, .22], [0, 0, 1.47, .05, .07], [0, 0, 1.53, .05, .05]], 12); tube([[0, 0, 1.16, .125, .187], [0, 0, 1.22, .128, .2]], 5); tube([[0, 0, 1.5, .04, .04], [.01, 0, 1.55, .085, .075], [.01, 0, 1.63, .105, .085], [.01, 0, 1.71, .09, .075], [.01, 0, 1.76, .01, .01]], 8);
    return { vao: vao(new Int16Array(P), new Uint32Array(F)), n: F.length, base }; };
  const WORK = [['MILL', 'Mill 1', -8.4, -6.2, 'mill'], ['MILL', 'Mill 2', -8.4, -4.5, 'mill'], ['MILL', 'Mill 3', -8.4, -2.8, 'mill'], ['TURN', 'Lathe', -8.4, -1.1, 'lathe'], ['SAWB', 'Saw', -8.4, .7, 'saw'], ['WELD', 'Welding', -8.4, 2.4, 'table'],
    ['FINISH', 'Edges', -5.5, -6.2, 'table'], ['POLYMER', 'Printers', -5.5, -4.5, 'print'], ['INSPECT', 'Inspection', -5.5, -2.8, 'table'], ['GATE', 'Goods in', -5.5, .7, 'rack'], ['BEAMFIT', 'Frame beams', -5.5, 2.4, 'table']];
  const pole = (x, y, z, h) => [x - .012, y - .012, z, .024, .024, h, 2], leg = (x, y, h) => [x, y, 0, .06, .06, h, 2];
  const bench = [leg(-.72, -.37, .74), leg(.66, -.37, .74), leg(-.72, .31, .74), leg(.66, .31, .74), [-.75, -.4, .74, 1.5, .8, .045, 8], [-.66, -.3, .2, 1.32, .6, .025, 1], [-.7, .33, .785, 1.4, .03, .42, 11], pole(0, .25, .785, .47)];
  const shape = {
    mill: [[-.8, -.5, .1, 1.6, 1.0, .52, 11], [-.72, -.42, 0, 1.44, .84, .1, 4], [-.8, .42, .62, 1.6, .08, 1.2, 8], [-.8, -.5, .62, .07, .92, 1.2, 8], [.73, -.5, .62, .07, .92, 1.2, 8], [-.24, .06, .62, .48, .36, 1.32, 11], [-.62, -.3, .62, 1.24, .42, .035, 2], [-.52, -.28, .655, 1.04, .38, .05, 1], [-.2, -.14, .705, .4, .16, .1, 2], [-.17, -.26, 1.3, .34, .34, .44, 8], [-.05, -.14, 1.16, .1, .1, .14, 2], [-.018, -.108, 1.03, .036, .036, .13, 1],
      [.84, -.52, 1.0, .05, .3, .5, 11], [.835, -.545, 1.12, .06, .012, .3, 7], [.8, -.4, 1.2, .05, .05, .08, 2], pole(0, .3, 1.94, .1)],
    lathe: [[-.95, -.32, .08, 1.9, .64, .56, 11], [-.88, -.28, 0, 1.76, .56, .08, 4], [-.9, -.2, .64, 1.8, .1, .07, 2], [-.9, .08, .64, 1.8, .1, .07, 2], [-.92, -.26, .64, .52, .54, .52, 8], [-.4, -.1, .84, .12, .2, .2, 2], [-.28, -.04, .9, .72, .08, .08, 1], [.44, -.12, .7, .26, .26, .3, 2], [-.05, -.28, .72, .24, .5, .1, 2], [-.95, .27, .64, 1.9, .05, .66, 11], pole(0, .28, 1.28, .02)],
    saw: [[-.42, -.34, 0, .84, .72, .62, 11], [-.26, -.2, .66, .1, .5, .74, 8], [.16, -.2, .66, .1, .5, .74, 8], [-.26, -.2, 1.3, .52, .5, .16, 8], [-.2, .02, .74, .4, .02, .05, 1], [-1.1, -.05, .64, 2.2, .1, .08, 1], ...[-1.25, -.95, -.65, .6, .9, 1.2].flatMap(x => [[x, -.22, .56, .05, .44, .05, 2]]), [-1.35, -.24, .5, .9, .03, .06, 0], [-1.35, .2, .5, .9, .03, .06, 0], [.5, -.24, .5, .9, .03, .06, 0], [.5, .2, .5, .9, .03, .06, 0], leg(-1.3, -.24, .5), leg(-1.3, .17, .5), leg(1.28, -.24, .5), leg(1.28, .17, .5), pole(0, .25, 1.24, .04)],
    table: [...bench, [-.42, -.2, .785, .46, .3, .07, 1], [.2, -.22, .785, .3, .26, .05, 2], [.26, .1, .785, .1, .1, .3, 3]],
    print: [[-1, -.38, 0, 2, .76, .66, 11], [-1.02, -.4, .66, 2.04, .8, .03, 8], ...[-.65, 0, .65].flatMap(x => [[x - .27, -.27, .69, .54, .54, .05, 3], ...[[-.27, -.27], [.24, -.27], [-.27, .24], [.24, .24]].map(([a, b]) => [x + a, b, .74, .03, .03, .5, 1]), [x - .27, -.27, 1.24, .54, .54, .03, 3], [x - .2, -.2, .78, .4, .4, .015, 2], [x - .1, -.1, .795, .2, .2, .13, 5], [x - .24, -.02, 1.02, .48, .035, .035, 1], [x - .05, -.05, .98, .1, .09, .1, 3]])],
    rack: [...[[-.9, -.35], [.84, -.35], [-.9, .29], [.84, .29]].map(([a, b]) => [a, b, 0, .06, .06, 1.72, 0]), ...[.25, .8, 1.35].flatMap((z, k) => [[-.9, -.35, z, 1.8, .7, .04, 1], [-.8, -.25, z + .04, .42, .45, .2 + .04 * k, 8], [-.34, -.27, z + .04, .42, .5, .13, 5 + 3 * (k & 1)], [.14, -.25, z + .04, .6, .4, .1, 1], [.18, -.2, z + .14, .5, .3, .06, 2]])] };
  things.push(solid(WORK.flatMap(([, , x, y, k]) => shape[k].map(b => [x + b[0], y + b[1], ...b.slice(2)])), 9));
  const lamp = solid([[-.035, -.035, 0, .07, .07, .1]], 10), man = figure(), crate = solid([[-.17, -.12, 0, .34, .24, .12, 1]], 1);

  const H = Math.ceil(texels.length / 4096), tex = gl.createTexture(), D = new Float32Array(1024 * H * 4); D.set(texels); gl.bindTexture(gl.TEXTURE_2D, tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, 1024, H, 0, gl.RGBA, gl.FLOAT, D);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  const plane = gl.createVertexArray(); gl.bindVertexArray(plane); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const SKY = [.0045, .012, .013].map(v => { v *= .80; return Math.pow(v * (2.51 * v + .03) / (v * (2.43 * v + .59) + .14), 1 / 2.2); });
  const SH = Math.min(4096, gl.getParameter(gl.MAX_TEXTURE_SIZE)), shadow = gl.createTexture(), fb = gl.createFramebuffer(); gl.bindTexture(gl.TEXTURE_2D, shadow); gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, SH, SH, 0, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadow, 0); gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  const SUN = V3.norm([.56, -.66, .82]), sunVP = M4.mul(M4.ortho(13, 10, 1, 48), M4.look(V3.add([.6, -1.8, 0], V3.mul(SUN, 22)), [.6, -1.8, 0]));

  // ---------------------------------------------------------- state
  const END = plan.end, HOLD = END + 1.2;
  const S = { t: clamp(+(Q.get('day') ?? 0), 0, END), play: !Q.has('day') && !film, speed: .35, sec: 0, tour: !Q.has('day'), pick: null };
  const VIEWS = { all: [[1.1, -2.2, .2], 14.2, -1.12, .47], shop: [[-6.4, -1.6, .5], 8.4, -.62, .42], floor: [[3.0, -4.1, .6], 7.0, -1.3, .42], line: [[3.05, 1.35, 1.16], 7.3, -1.06, .19] };
  const cam = { c: [...VIEWS.all[0]], d: VIEWS.all[1], a: VIEWS.all[2], e: VIEWS.all[3] }; let goal = null;
  const KEYS = [[0, 'shop', .05], [3.6, 'all', -.12], [7.4, 'all', .12], [10.5, 'floor', .12], [14.5, 'floor', -.06], [17.2, 'all', .02], [19.4, 'line', -.30], [HOLD, 'line', .10]];
  const along = t => { let i = 0; while (i < KEYS.length - 2 && KEYS[i + 1][0] <= t) i++; const [a, u, p] = KEYS[i], [b, v, q] = KEYS[i + 1], k = ease((t - a) / (b - a)), A = VIEWS[u], B = VIEWS[v]; return { c: V3.mix(A[0], B[0], k), d: mix(A[1], B[1], k), a: mix(A[2] + p, B[2] + q, k), e: mix(A[3], B[3], k) }; };

  const runs = (m, t) => m.test && t > m.test[0] && t < m.test[1] || t > plan.dry[0];
  const where = (m, t) => { const a = [...m.spot]; a[2] = m.top; if (!m.line || t < m.line[0]) return [a, 0, 0]; const w = Math.max(m.line[1] - m.line[0], S.speed * .9), k = clamp((t - m.line[0]) / w), up = Math.sin(Math.PI * k) * 2.2, e = ease(k); let r = m.turn; while (r > Math.PI) r -= 2 * Math.PI; const p = V3.mix(a, m.place, e); p[2] += up; return [p, r * e, k]; };
  const pose = (m, g, sec) => { const P = m.t.poses; if (P.length < 2) return [[0, 0, 0], 0]; const s = sec * 1.1 + m.base % 7, i = Math.floor(s) % P.length, k = ease((s % 1) * 1.35), a = P[i][g] || [0, 0, 0], b = P[(i + 1) % P.length][g] || [0, 0, 0]; return [[0, 1, 2].map(j => mix(a[j], b[j], k) / 1000), mix(a[3] || 0, b[3] || 0, k)]; };

  // How far a part turns comes from the design (degrees). Less than a full circle: there, a pause, and back. More: round and round, large slow rotors slower than spindles
  const turned = (deg, sec) => { if (deg >= 360) return (sec * (deg >= 3600 ? 5 : 1.1)) % (2 * Math.PI); const k = (sec / 6) % 1; return deg * Math.PI / 180 * ease(clamp((k < .5 ? k : 1 - k) * 5 - .6)); };
  let fine = 1, W, Hh, VP, eye, level = clamp(+(Q.get('quality') ?? 2), 0, 2);  // 2: everything, 1: no mirror in the floor, 0: no soft dark either
  const light = (U, from) => { gl.uniform3fv(U.uEye, from); gl.uniform3fv(U.uL, SUN); gl.uniform1f(U.uCode, from === eye ? 0 : 1); gl.uniform2f(U.uPx, 1 / W, 1 / Hh); gl.uniform1f(U.uNear, from === eye && level > 0 ? 1 : 0);
    [[1, shadow, U.uShadow], [2, room.ao, U.uAO], [3, room.mirror, U.uMirror]].forEach(([n, t, u]) => { gl.activeTexture(gl.TEXTURE0 + n); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(u, n); }); gl.uniformMatrix4fv(U.uSun, false, sunVP); };
  // pictures of half the size that the light needs: depth, soft dark, mirror
  let room = {}; const picture = (w, h, f, i, y, filter) => { const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, f, w, h, 0, i, y, null); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, filter], [gl.TEXTURE_MAG_FILTER, filter === gl.NEAREST ? filter : gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v); return t; };
  const target = (colour, depth) => { const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f); if (colour) gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, colour, 0); else { gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE); } if (depth) gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, depth, 0); return f; };
  const build = () => { for (const [k, v] of Object.entries(room)) if (k[0] === 'f') gl.deleteFramebuffer(v); else if (typeof v === 'object') gl.deleteTexture(v);
    const w = Math.max(1, W >> 1), h = Math.max(1, Hh >> 1), rgba = f => picture(w, h, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, f), z = () => picture(w, h, gl.DEPTH_COMPONENT24, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, gl.NEAREST);
    room = { w, h, z: z(), z2: z(), ao: rgba(gl.LINEAR), tmp: rgba(gl.NEAREST), mirror: rgba(gl.LINEAR_MIPMAP_LINEAR) }; Object.assign(room, { fz: target(null, room.z), fao: target(room.ao), ftmp: target(room.tmp), fmirror: target(room.mirror, room.z2) }); gl.bindFramebuffer(gl.FRAMEBUFFER, null); };
  const walls = (vp, from) => { const U = wall.U; gl.useProgram(wall.p); gl.bindVertexArray(plane); gl.uniformMatrix4fv(U.uVP, false, vp); light(U, from); gl.uniform3f(U.uHall, HALL.x, HALL.y, HALL.h); for (const [side, seen] of [[0, eye[1] < HALL.y - .4], [1, eye[0] > HALL.x + .4]]) if (seen) { gl.uniform1i(U.uSide, side); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); } };
  const floor = pr => { gl.useProgram(pr.p); gl.bindVertexArray(plane); gl.uniformMatrix4fv(pr.U.uVP, false, VP); };
  const draw = (pr, vp, from) => {
    const U = pr.U, T = S.t, fly = Math.max(.02, S.speed * .9); gl.useProgram(pr.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(U.uD, 0);
    gl.uniformMatrix4fv(U.uVP, false, vp); gl.uniform1f(U.uT, T); gl.uniform1f(U.uFly, fly); gl.uniform3fv(U.uFrom, inspect);
    if (pr === main) { light(U, from); gl.uniform1f(U.uLive, 1.6); gl.uniform1f(U.uPick, 0); gl.uniform1f(U.uGo, 0); gl.uniform1i(U.uTint, 0); }
    const put = (o, p, r = 0, off = 0, n = o.n) => { gl.bindVertexArray(o.vao); gl.uniform1i(U.uBase, o.base); gl.uniform3fv(U.uPos, p); gl.uniform4f(U.uRot, Math.cos(r), Math.sin(r), 0, 0); gl.drawElements(gl.TRIANGLES, n, gl.UNSIGNED_INT, off * 4); };
    const still = () => { gl.uniform3f(U.uOff, 0, 0, 0); gl.uniform1f(U.uTurn, 0); gl.uniform3f(U.uAxis, 0, 0, 0); gl.uniform1i(U.uDir, 2); };
    still(); gl.uniform1f(U.uUnit, .001); gl.uniform3f(U.uSpot, 0, 0, 0); for (const o of things) put(o, [0, 0, 0]);
    for (const m of machines) { const k = m.line ? 1 - ease((T - m.line[1]) / Math.max(.25, fly)) : 1; if (k > 0) put(BENCHES[m.type === 'N02' ? 'small' : m.top < .1 ? 'low' : 'big'], [m.spot[0], m.spot[1], k < 1 ? -.8 * (1 - k) : 0]); }
    // people stand where the plan has work for them
    const who = []; const near = (x, y, i) => who.push([x + (i ? .74 : -.74), y - .1, i ? Math.PI : 0]);
    for (const m of machines) { if (T > m.build[0] && T < m.build[1]) near(m.spot[0], m.spot[1] - .1, m.base & 1); if (m.line && T > m.line[0] && T < m.line[1] && m.type !== 'N02') who.push([m.place[0] - .4, -.65, Math.PI / 2], [m.place[0] + .5, -.65, Math.PI / 2]); }
    if (T > plan.erect[0] && T < plan.erect[1]) who.push([1 + 4 * ((T * 3) % 1), -.6, Math.PI / 2], [4.6 - 3 * ((T * 2) % 1), 3.5, -Math.PI / 2]);
    if (T > plan.dry[0]) who.push([-1.2, .8, 0]);
    for (const [x, y, r] of who.filter((a, i) => !who.slice(0, i).some(b => Math.hypot(a[0] - b[0], a[1] - b[1]) < .62)).slice(0, 12)) put(man, [x, y, 0], r);
    for (const [id, , x, y, k] of WORK) { const u = plan.use[id]?.[Math.floor(T / .05)] || 0; if (pr === main) { gl.uniform1f(U.uLive, .08 + 2.6 * Math.min(1, u)); put(lamp, [x + (k === 'rack' ? .87 : 0), y + (k === 'mill' ? .3 : k === 'rack' ? .32 : k === 'lathe' ? .28 : .25), { mill: 2.04, lathe: 1.3, saw: 1.28, table: 1.255, print: 1.27, rack: 1.72 }[k]]); } if (u > .1) put(crate, [x + .55, y - .75, .02]); }
    if (pr === main) gl.uniform1f(U.uLive, 1.0);
    gl.uniform1f(U.uUnit, .0001);
    const dot = .72 / Hh * 1000;  // size of a screen dot in mm, one metre away
    for (const m of machines) {
      const [p, r] = where(m, T), go = runs(m, T), near = Math.hypot(p[0] - eye[0], p[1] - eye[1], p[2] - eye[2]), see = (vp === sunVP ? 28 : from === eye ? near * dot * 1.3 : from ? 70 : near * dot * 3) * (level ? 1 : 1.7); let k = SIZES.length - 1; while (k && SIZES[k] > see) k--; if (film && from === eye) k = 0;
      gl.uniform3fv(U.uSpot, m.spot); if (pr === main) { gl.uniform1f(U.uPick, S.pick === m ? 1 : 0); gl.uniform1f(U.uGo, go ? .22 : .05); }
      const o = { vao: m.t.vao, base: m.base }; if (!go && !k) { still(); put(o, p, r, 0, m.t.nf); continue; }
      m.t.groups.forEach(([g, off], i) => { const n = m.t.upto[i][k]; if (!n) return; if (go && g !== 'fixed') { const [a] = pose(m, g, S.sec), s = m.t.spin[g]; gl.uniform3fv(U.uOff, a); if (s) { gl.uniform3fv(U.uAxis, V3.mul(s[1], .001)); gl.uniform1i(U.uDir, s[0]); gl.uniform1f(U.uTurn, turned(s[2], S.sec + m.base % 5) || 1e-6); } else gl.uniform1f(U.uTurn, 0); } else still();
        put(o, p, r, off, n); });
    }
    still(); if (pr === main) gl.uniform1f(U.uGo, 0);
  };
  const render = () => {
    const c = gl.canvas, q = film ? 1 : Math.min(devicePixelRatio || 1, 1.75) * fine; W = Math.round(c.clientWidth * q); Hh = Math.round(c.clientHeight * q); if (c.width !== W || c.height !== Hh) { c.width = W; c.height = Hh; }
    const back = cam.d * clamp(1.15 / (W / Hh), 1, 1.45); eye = [cam.c[0] + back * Math.cos(cam.e) * Math.cos(cam.a), cam.c[1] + back * Math.cos(cam.e) * Math.sin(cam.a), Math.max(.15, cam.c[2] + back * Math.sin(cam.e))];
    if (room.w !== Math.max(1, W >> 1) || room.h !== Math.max(1, Hh >> 1)) build();
    const lens = M4.persp(W / Hh > 1 ? .72 : 1.15, W / Hh, .15, 90); VP = M4.mul(lens, M4.look(eye, cam.c));
    gl.enable(gl.DEPTH_TEST); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.viewport(0, 0, SH, SH); gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 3); draw(dark, sunVP); gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.viewport(0, 0, room.w, room.h);
    if (level > 0) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, room.fz); gl.clear(gl.DEPTH_BUFFER_BIT); draw(dark, VP); floor(under); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.disable(gl.DEPTH_TEST); gl.activeTexture(gl.TEXTURE0);
      for (const [pr, to, from, x, y] of [[hollow, room.fao, room.z], [soften, room.ftmp, room.ao, 1, 0], [soften, room.fao, room.tmp, 0, 1]]) { gl.useProgram(pr.p); gl.bindFramebuffer(gl.FRAMEBUFFER, to); gl.bindTexture(gl.TEXTURE_2D, from); gl.uniform1i(pr.U.uZ, 0); gl.uniform2f(pr.U.uPx, 1 / room.w, 1 / room.h); if (pr === hollow) gl.uniform4f(pr.U.uLens, 1 / lens[0], 1 / lens[5], .15, 90); else gl.uniform2f(pr.U.uWay, x, y); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); }
      gl.enable(gl.DEPTH_TEST);
    }
    if (level > 1) { const flip = new Float32Array(VP); for (let i = 8; i < 12; i++) flip[i] = -flip[i]; const from = [eye[0], eye[1], -eye[2]]; gl.bindFramebuffer(gl.FRAMEBUFFER, room.fmirror); gl.clearColor(.03, .05, .05, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); draw(main, flip, from); walls(flip, from); gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, room.mirror); gl.generateMipmap(gl.TEXTURE_2D); }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, Hh); gl.clearColor(...SKY, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); draw(main, VP, eye); walls(VP, eye);
    floor(ground); light(ground.U, eye); gl.uniform1f(ground.U.uGloss, level > 1 ? 1 : 0); gl.uniform4fv(ground.U.uZone, [...SHOP, ...PILE, ...BENCH, ...LINE]); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  };

  // ---------------------------------------------------------- words and numbers
  const count = (f, T) => machines.filter(m => m[f] && T >= m[f][1]).length, partsAt = T => { const d = plan.done; let i = 0; while (i < 200 && d[i + 1] <= T) i++; return T <= 0 ? 0 : i >= 200 ? plan.parts : Math.round((i + (T - d[i]) / Math.max(1e-6, d[i + 1] - d[i])) / 200 * plan.parts); };
  const story = T => { const b = machines.filter(m => T > m.build[0] && T < m.build[1]).length, l = machines.filter(m => m.line && T > m.line[0] && T < m.line[1]).length;
    return T >= END ? 'The line has run for 48 hours without a stop. In the plan, that is when it is finished.' : T > plan.dry[1] ? 'The whole line works for 48 hours without a stop.' : T > plan.dry[0] ? 'All machines move together for the first time.' : l ? 'Machines that passed their test go into the line.' : T > plan.erect[0] && T < plan.erect[1] ? 'Two people put up the frame. Others assemble the first machines.' : b ? `People assemble ${b === 1 ? 'one machine' : b + ' machines'} and test the finished ones on a bench.` : T > 14.6 ? 'Every part is made. The last machines are tested.' : 'The workshop cuts, mills and prints the parts. Each one lands on the bench of its machine.'; };
  const nf = new Intl.NumberFormat('en-AU');
  const words = () => { const T = Math.min(S.t, END); $('#day').textContent = `Day ${T.toFixed(1)}`; const s = story(T); if ($('#now').textContent !== s) $('#now').textContent = s;
    $('#count').innerHTML = `<div><strong>${nf.format(partsAt(T))}</strong><span>of ${nf.format(plan.parts)} workshop jobs done</span></div><div><strong>${count('build', T)}</strong><span>of ${machines.length} machines assembled</span></div><div><strong>${count('line', T)}</strong><span>in the line</span></div>`;
    const v = T / END * 1000; $('#t').value = v; $('#t').style.setProperty('--p', v / 10 + '%'); let on; for (const m of MARKS) if (T >= m[0] - 1e-6) on = m; for (const m of MARKS) m[1].classList.toggle('in', m === on); };
  const TAGS = [['Workshop', [-6.8, 3.6, 0]], ['Frame parts', [-2.25, 3.4, 0]], ['Assembly and tests', [3.4, -7.4, 0]], ['The line', [3, 3.5, 2.95]]].map(([n, p]) => { const e = document.createElement('div'); e.className = 'tag'; e.textContent = n; document.body.append(e); return [e, p]; });
  const project = p => { const v = VP, w = v[3] * p[0] + v[7] * p[1] + v[11] * p[2] + v[15]; return [(v[0] * p[0] + v[4] * p[1] + v[8] * p[2] + v[12]) / w, (v[1] * p[0] + v[5] * p[1] + v[9] * p[2] + v[13]) / w, w]; };
  const tags = () => TAGS.forEach(([e, p]) => { const [x, y, w] = project(p), ok = !film && w > 0 && w < 24 && !(e.textContent === 'Frame parts' && S.t > plan.erect[1]) && Math.abs(x) < .93 && y < .62 && y > -.42 && !(x < -.35 && y > .2) && !(x > .7 && y > .25); e.hidden = !ok; if (ok) e.style.transform = `translate(${(x * .5 + .5) * innerWidth}px,${(.5 - y * .5) * innerHeight}px) translate(-50%,-50%)`; });

  // ---------------------------------------------------------- controls
  const c = gl.canvas, ptr = new Map(); let moved = 0, pinch = 0;
  const light_ = v => document.querySelectorAll('.seg button').forEach(b => b.classList.toggle('on', v === (b.dataset.view || 'tour')));
  const free = () => { S.tour = false; goal = null; light_(null); };
  const pan = (dx, dy) => { const k = cam.d / c.clientHeight * .75, a = cam.a; cam.c[0] += (Math.sin(a) * dx - Math.cos(a) * dy) * k * 1; cam.c[1] += (-Math.cos(a) * dx - Math.sin(a) * dy) * k; };
  c.onpointerdown = e => { c.setPointerCapture(e.pointerId); ptr.set(e.pointerId, [e.clientX, e.clientY]); moved = 0; };
  c.onpointermove = e => { const o = ptr.get(e.pointerId); if (!o) return; const dx = e.clientX - o[0], dy = e.clientY - o[1]; moved += Math.abs(dx) + Math.abs(dy); if (moved > 4) free(); ptr.set(e.pointerId, [e.clientX, e.clientY]);
    if (ptr.size === 2) { const [p, q] = [...ptr.values()], d = Math.hypot(p[0] - q[0], p[1] - q[1]); if (pinch) cam.d = clamp(cam.d * pinch / d, 1.2, 32); pinch = d; pan(dx / 2, dy / 2); } else if (e.buttons & 6 || e.shiftKey) pan(dx, dy); else { cam.a -= dx * .006; cam.e = clamp(cam.e + dy * .005, .03, 1.5); } };
  c.onpointerup = c.onpointercancel = e => { ptr.delete(e.pointerId); pinch = 0; if (moved < 5 && e.type === 'pointerup') choose(e.clientX, e.clientY); };
  c.oncontextmenu = e => e.preventDefault();
  c.addEventListener('wheel', e => { e.preventDefault(); free(); cam.d = clamp(cam.d * Math.exp(e.deltaY * .001), 1.2, 32); }, { passive: false });
  c.onkeydown = e => { const k = { ArrowLeft: () => cam.a -= .08, ArrowRight: () => cam.a += .08, ArrowUp: () => cam.e = clamp(cam.e + .06, .03, 1.5), ArrowDown: () => cam.e = clamp(cam.e - .06, .03, 1.5), '+': () => cam.d *= .92, '-': () => cam.d *= 1.08, ' ': () => $('#play').click() }[e.key]; if (k) { e.preventDefault(); if (e.key !== ' ') free(); k(); } };
  const choose = (x, y) => { let best = null, bd = 1e9; for (const m of machines) { const [p] = where(m, S.t), h = m.t.size[2] / 2000; const [sx, sy, w] = project([p[0], p[1], p[2] + h]); if (w < 0) continue; const px = (sx * .5 + .5) * innerWidth, py = (.5 - sy * .5) * innerHeight, r = Math.max(14, Math.max(m.t.size[0], m.t.size[1], m.t.size[2]) / 2000 / w * innerHeight * 1.25), d = Math.hypot(px - x, py - y); if (d < r && d / r + w * .02 < bd) { bd = d / r + w * .02; best = m; } } show(best); };
  const show = m => { S.pick = m; const k = $('#card'); k.hidden = !m; if (!m) return; const [n, d] = plan.about[m.type] || [m.name, ''], day = r => r ? `day ${r[0].toFixed(1)} to ${r[1].toFixed(1)}` : 'not in the plan';
    k.innerHTML = `<button aria-label="Close">×</button><h2>${n}</h2><p>${d}</p><dl><dt>Assembly</dt><dd>${day(m.build)}</dd><dt>Test on the bench</dt><dd>${day(m.test)}</dd><dt>Into the line</dt><dd>${day(m.line)}</dd><dt>Solids</dt><dd>${m.n}</dd><dt>Proof so far</dt><dd>simulated only</dd></dl><a href="https://github.com/rekursion-co/assembler/tree/main/design/Machines/${m.type}">Drawings of ${m.type}</a>`; k.querySelector('button').onclick = () => show(null); };
  const playing = v => { S.play = v; $('#play').innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${v ? 'M6 4h4.2v16H6zM13.8 4H18v16h-4.2z' : 'M7.5 3.8 20 12 7.5 20.2z'}"/></svg>`; $('#play').setAttribute('aria-label', v ? 'Pause' : 'Play'); };
  $('#play').onclick = () => { if (S.t >= END) S.t = 0; playing(!S.play); };
  $('#t').oninput = e => { S.t = e.target.value / 1000 * END; playing(false); };
  // the steps of the plan above the line. A click goes there
  const MARKS = [[0, 'Parts'], [plan.erect[0], 'Frame'], [Math.min(...machines.filter(m => m.line).map(m => m.line[0])), 'Machines go into the line'], [plan.dry[0], 'First run'], [plan.dry[1], '48 h test']].map(([d, n]) => { const b = document.createElement('button'); b.textContent = n; b.title = `Day ${d.toFixed(1)}`; b.setAttribute('aria-label', `${n}, day ${d.toFixed(1)}`); b.style.left = `calc(9px + (100% - 18px) * ${d / END})`; b.style.paddingLeft = d ? '7px' : 0; if (!d) b.style.left = 0; b.onclick = () => { S.t = d; if (!S.play) step(0); }; $('#marks').append(b); return [d, b]; });
  let hush; const say = s => { $('#say').textContent = s; $('#say').classList.add('on'); clearTimeout(hush); hush = setTimeout(() => $('#say').classList.remove('on'), 2200); };
  $('#share').onclick = async () => { const u = new URL(location.href.split('?')[0]); u.search = `?day=${Math.min(S.t, END).toFixed(1)}&cam=${[...cam.c, cam.d, cam.a, cam.e].map(v => +v.toFixed(2)).join(',')}${S.pick ? '&machine=' + encodeURIComponent(S.pick.name) : ''}`; try { await navigator.clipboard.writeText(u.href); say('Link to this view copied'); } catch { history.replaceState(null, '', u.search); say('The link is in the address bar'); } };
  $('#full').onclick = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.(); if (!document.documentElement.requestFullscreen) $('#full').hidden = true;
  $('#speed').onchange = e => S.speed = +e.target.value;
  $('#tour').onclick = () => { S.tour = !S.tour; goal = null; light_(S.tour ? 'tour' : null); };
  document.querySelectorAll('[data-view]').forEach(b => b.onclick = () => { free(); light_(b.dataset.view); const v = VIEWS[b.dataset.view]; goal = { c: v[0], d: v[1], a: v[2], e: v[3] }; });
  if (Q.has('view')) { free(); light_(Q.get('view')); const v = VIEWS[Q.get('view')] || VIEWS.all; Object.assign(cam, { c: [...v[0]], d: v[1], a: v[2], e: v[3] }); }
  if (Q.has('cam')) { const v = Q.get('cam').split(',').map(Number); if (v.length === 6 && v.every(Number.isFinite)) { free(); Object.assign(cam, { c: v.slice(0, 3), d: clamp(v[3], 1.2, 32), a: v[4], e: clamp(v[5], .03, 1.5) }); } }
  if (Q.has('machine')) show(machines.find(m => m.name === Q.get('machine')) || null);
  playing(S.play); if (S.tour) light_('tour');
  if (matchMedia('(prefers-reduced-motion: reduce)').matches && !film) { playing(false); free(); }

  const toward = (g, k) => { cam.c = V3.mix(cam.c, g.c, k); cam.d = mix(cam.d, g.d, k); let da = (g.a - cam.a) % (2 * Math.PI); if (da > Math.PI) da -= 2 * Math.PI; if (da < -Math.PI) da += 2 * Math.PI; cam.a += da * k; cam.e = mix(cam.e, g.e, k); };
  const step = dt => { S.sec += dt; if (S.play) { S.t += dt * S.speed; if (S.t > HOLD + 1.5) S.t = 0; } if (S.tour) toward(along(Math.min(S.t, HOLD)), film ? 1 : 1 - Math.exp(-dt * 2.2)); else if (goal) toward(goal, 1 - Math.exp(-dt * 4)); render(); words(); tags(); };
  // everything that is fitted at this moment, as triangles in millimetres. least: leave out smaller pieces. most: only so many of the largest pieces, as plain boxes. open: without the plates of the shelves, to look inside from above
  const model = (T, { least = 0, most = 0, floor = true, open = false } = {}) => {
    const out = [], L = [], F = [0, 2, 3, 0, 3, 1, 4, 5, 7, 4, 7, 6, 0, 1, 5, 0, 5, 4, 2, 6, 7, 2, 7, 3, 0, 4, 6, 0, 6, 2, 1, 3, 7, 1, 7, 5];
    const at = (p, r, o) => { const c = Math.cos(r), s = Math.sin(r); return q => [p[0] * 1000 + c * q[0] - s * q[1], p[1] * 1000 + s * q[0] + c * q[1], p[2] * 1000 + q[2]]; };
    const cube = (c, d, f) => { const v = []; for (let i = 0; i < 8; i++) v.push(f([0, 1, 2].map(k => c[k] + (i >> k & 1 ? .5 : -.5) * d[k]))); return F.map(i => v[i]); };
    const last = Math.max(...plan.frame.map(f => f[8]));
    for (const f of plan.frame) if (T >= mix(plan.erect[0], plan.erect[1], (f[8] + 1) / (last + 1)) && Math.hypot(...f.slice(4, 7)) >= least && !(open && f[4] > 300 && f[5] > 300 && f[6] < 60)) L.push([f[4] * f[5] + f[5] * f[6] + f[4] * f[6], () => cube([f[1] + f[4] / 2, f[2] + f[5] / 2, f[3] + f[6] / 2], f.slice(4, 7), q => q)]);
    for (const m of machines) { const [p, r] = where(m, T); if (!floor && p[1] < -.2) continue; const go = at(p, r), v = new Int16Array(raw, m.t.v, m.t.nv * 4), f = new Uint32Array(raw, m.t.f, m.t.nf);
      const ok = m.t.pieces.map((q, i) => T >= D[(m.base + i * 3) * 4 + 1] && Math.hypot(...q.slice(7)) >= least);
      if (most) m.t.pieces.forEach((q, i) => ok[i] && L.push([q[7] * q[8] + q[8] * q[9] + q[7] * q[9], () => cube(q.slice(4, 7), q.slice(7), go)]));
      else for (let i = 0; i < f.length; i++) { const k = f[i] * 4; if (ok[v[k + 3]]) out.push(go([v[k] / 10, v[k + 1] / 10, v[k + 2] / 10])); } }
    L.sort((a, b) => b[0] - a[0]); for (const [, f] of most ? L.slice(0, most) : L) out.push(...f()); return out; };
  const stl = V => { const n = V.length / 3, b = new DataView(new ArrayBuffer(84 + 50 * n)); b.setUint32(80, n, true); for (let i = 0; i < n; i++) { const [p, q, s] = V.slice(3 * i, 3 * i + 3), w = V3.norm(V3.cross(V3.sub(q, p), V3.sub(s, p))); [w, p, q, s].forEach((v, j) => v.forEach((x, k) => b.setFloat32(84 + 50 * i + 12 * j + 4 * k, x, true))); } return b.buffer; };
  $('#save').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([stl(model(Math.min(S.t, END)))], { type: 'model/stl' })); a.download = `assembler-day-${Math.min(S.t, END).toFixed(1)}.stl`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1e4); };

  window.SIM = { model, stl, S, cam, plan, machines, END, HOLD, step, along, at(t, sec, speed) { S.t = t; S.sec = sec; S.speed = speed ?? S.speed; Object.assign(cam, along(Math.min(t, HOLD))); render(); words(); tags(); } };
  if (film) { step(0); document.body.dataset.ready = '1'; return; }
  let last = performance.now(), slow = 0, seen = 0; const loop = now => { const gap = now - last, dt = clamp(gap / 1000, 0, .1); last = now;
    if (!document.hidden) { step(dt); if (gap < 400 && ++seen > 15) { slow = mix(slow, gap, .06); if (seen > 70 && slow > 30 && (level > 0 || fine > .75)) { if (level > 0) level--; else fine -= .25; seen = 0; slow = 0; } } } requestAnimationFrame(loop); }; requestAnimationFrame(loop); document.body.dataset.ready = '1';
})().catch(e => { console.error(e); document.body.dataset.ready = '1'; $('#now').textContent = 'The 3D view could not start: ' + e.message; });
