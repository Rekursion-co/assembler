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
const LIGHT = `
uniform highp sampler2DShadow uShadow; uniform vec3 uEye, uL; uniform float uFade;
float shade(vec4 s, float nl){ vec3 q = s.xyz * .5 + .5; if (q.x < 0. || q.x > 1. || q.y < 0. || q.y > 1. || q.z > 1.) return 1.;
  float b = .0006 + .0012 * (1. - nl), r = 0.; for (int x = -1; x < 2; x++) for (int y = -1; y < 2; y++) r += texture(uShadow, vec3(q.xy + vec2(x, y) / 2048., q.z - b)); return r / 9.; }
vec3 tone(vec3 c){ c *= .78; return pow(clamp((c * (2.51 * c + .03)) / (c * (2.43 * c + .59) + .14), 0., 1.), vec3(1. / 2.2)); }
vec3 air(vec3 c, vec3 p){ float d = length(p - uEye); return mix(vec3(.004, .030, .033), c, exp(-d * d * .0007 * uFade)); }`;
const FS = `#version 300 es
precision highp float; precision highp int;
in vec3 vP; in vec4 vS; flat in int vC; in float vNew; out vec4 o; uniform float uPick, uLive, uGo; uniform int uTint;
const vec3 C[13] = vec3[13](vec3(.03,.42,.36), vec3(.50,.54,.54), vec3(.16,.19,.21), vec3(.075,.095,.10), vec3(.022,.026,.03), vec3(.72,.23,.075), vec3(.66,.24,.09), vec3(.28,.55,.58), vec3(.62,.60,.52), vec3(.018,.042,.044), vec3(.85,.62,.36), vec3(.014,.036,.038), vec3(.03,.10,.13));
const float G[13] = float[13](.35,.5,.45,.3,.4,.2,.6,.9,.45,.12,.1,.1,.1);
${LIGHT}
void main(){
  vec3 n = normalize(cross(dFdx(vP), dFdy(vP))), v = normalize(uEye - vP); if (dot(n, v) < 0.) n = -n;
  int k = uTint > 0 ? uTint : vC; vec3 c = C[k]; float nl = max(dot(n, uL), 0.), s = shade(vS, nl), g = G[k];
  vec3 h = normalize(uL + v); float sp = pow(max(dot(n, h), 0.), mix(12., 70., g)) * g * 1.4;
  float up = n.z * .5 + .5; vec3 amb = mix(vec3(.035,.055,.06), vec3(.17,.27,.29), up) + vec3(.42,.19,.08) * max(-n.x * .6 + n.y * .5, 0.) ;
  vec3 r = reflect(-v, n); vec3 env = mix(vec3(.02,.05,.055), vec3(.55,.62,.6), smoothstep(-.1, .9, r.z)) * g * .45 * (.25 + pow(1. - max(dot(n, v), 0.), 4.));
  vec3 L = c * (amb + vec3(2.9, 2.25, 1.65) * nl * s) + vec3(1., .85, .65) * sp * s + env;
  L += c * vNew * .9; L = mix(L, vec3(1., .55, .25), uPick * (.22 + .5 * pow(1. - max(dot(n, v), 0.), 2.))); L *= .55 + .45 * smoothstep(0., .5, vP.z);
  L += c * uGo * (k == 0 ? 0. : 1.);
  if (k == 10) L = c * uLive;
  o = vec4(tone(air(L, vP)), 1.);
}`;
const FLOOR_VS = `#version 300 es
precision highp float; layout(location=0) in vec2 a; uniform mat4 uVP, uSun; out vec3 vP; out vec4 vS; void main(){ vP = vec3(a * 60., 0.); vS = uSun * vec4(vP, 1.); gl_Position = uVP * vec4(vP, 1.); }`;
const FLOOR_FS = `#version 300 es
precision highp float; in vec3 vP; in vec4 vS; out vec4 o; uniform vec4 uZone[4];
${LIGHT}
float line(vec2 p, vec4 z){ vec2 d = abs(p - (z.xy + z.zw) * .5) - (z.zw - z.xy) * .5; float e = max(d.x, d.y), w = fwidth(e); return 1. - smoothstep(.025, .025 + w * 1.5, abs(e)); }
void main(){
  vec2 g = abs(fract(vP.xy - .5) - .5) / fwidth(vP.xy); float k = (1. - min(min(g.x, g.y), 1.)) * .10;
  float s = shade(vS, 1.), z = 0.; for (int i = 0; i < 4; i++) z = max(z, line(vP.xy, uZone[i]));
  vec3 v = normalize(uEye - vP); vec3 r = reflect(-v, vec3(0, 0, 1)); float w = pow(1. - v.z, 4.);
  vec3 c = vec3(.016, .036, .038) * (1. + k * 3.); c = c * (.45 + 1.9 * s) + vec3(.35, .20, .10) * w * .45 * (.4 + .6 * s) + vec3(.03, .10, .10) * w; c = mix(c, vec3(.62, .30, .13), z * .55);
  o = vec4(tone(air(c, vP)), 1.);
}`;

(async () => {
  const gl = $('#c').getContext('webgl2', { antialias: true, preserveDrawingBuffer: Q.has('film') });
  if (!gl) { $('#now').textContent = 'This browser has no WebGL 2, so the 3D view cannot start. The film on the project page shows the same run.'; return; }
  const plan = JSON.parse(new TextDecoder().decode(await unpack(FACTORY.plan))), raw = await unpack(FACTORY.shapes);
  const film = Q.has('film'); if (film) document.body.classList.add('film');

  const prog = (v, f) => { const p = gl.createProgram(); for (const [k, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const h = gl.createShader(k); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(h)); gl.attachShader(p, h); }
    gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p));
    const U = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; U[n.replace('[0]', '')] = gl.getUniformLocation(p, n); } return { p, U }; };
  const main = prog(VS, FS), dark = prog(VS, '#version 300 es\nprecision highp float; void main(){}'), ground = prog(FLOOR_VS, FLOOR_FS);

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
  const inspect = [-5.4, -2.6, 1.05];

  const small = plan.machines.filter(m => m.type === 'N02'), big = plan.machines.filter(m => m.type !== 'N02').sort((a, b) => a.build[0] - b.build[0]);
  const spot = {};
  small.forEach((m, i) => spot[m.name] = [-3.35 + (i % 8) * .58, -1.45 - Math.floor(i / 8) * .62]);
  { let c = 0; const cells = []; for (let r = 0; r < 5; r++) for (let q = 0; q < 12; q++) { const x = -3.25 + q * 1.18, y = -6.6 + r * 1.2; if (!(r >= 3 && x < 1.4)) cells.push([x, y]); }
    cells.sort((a, b) => b[1] - a[1] || a[0] - b[0]); big.forEach(m => spot[m.name] = cells[c++] || [10.9, -6.6 + (c - cells.length) * 1.2]); }

  const machines = plan.machines.map(m => {
    const t = plan.types[m.type], base = texels.length / 4, n = t.pieces.length, w = m.type === 'N02' ? .46 : .95;
    t.vao ||= vao(new Int16Array(raw, t.v, t.nv * 4), new Uint32Array(raw, t.f, t.nf));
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
  const figure = () => { const P = [], F = [], base = texels.length / 4, N = 10; const tube = (L, c) => { const o = P.length / 4, id = texels.length / 12 - base / 3; texels.push(0, 0, 0, 0, 0, 0, 0, 0, 0, c, 0, 0);
      L.forEach(([x, y, z, a, b]) => { for (let i = 0; i < N; i++) { const w = 2 * Math.PI * i / N; P.push(...[x + a * Math.cos(w), y + b * Math.sin(w), z].map(v => Math.round(v * 1000)), id); } });
      for (let k = 0; k < L.length - 1; k++) for (let i = 0; i < N; i++) { const j = (i + 1) % N, a = o + k * N; F.push(a + i, a + j, a + N + j, a + i, a + N + j, a + N + i); } };
    for (const s of [-1, 1]) { tube([[.03, s * .1, 0, .13, .05], [.02, s * .1, .07, .11, .05], [0, s * .1, .12, .06, .06], [0, s * .1, .45, .07, .07], [0, s * .09, .85, .09, .085]], 12); tube([[0, s * .23, 1.38, .05, .045], [.06, s * .25, 1.1, .045, .045], [.3, s * .16, 1.04, .035, .035], [.36, s * .13, 1.05, .01, .01]], 12); }
    tube([[0, 0, .82, .11, .17], [0, 0, 1.0, .11, .16], [0, 0, 1.25, .12, .2], [0, 0, 1.4, .1, .22], [0, 0, 1.47, .05, .07], [0, 0, 1.53, .05, .05]], 12); tube([[0, 0, 1.16, .125, .187], [0, 0, 1.22, .128, .2]], 5); tube([[0, 0, 1.5, .04, .04], [.01, 0, 1.55, .085, .075], [.01, 0, 1.63, .105, .085], [.01, 0, 1.71, .09, .075], [.01, 0, 1.76, .01, .01]], 8);
    return { vao: vao(new Int16Array(P), new Uint32Array(F)), n: F.length, base }; };
  const WORK = [['MILL', 'Mill 1', -8.4, -6.2, 'mill'], ['MILL', 'Mill 2', -8.4, -4.5, 'mill'], ['MILL', 'Mill 3', -8.4, -2.8, 'mill'], ['TURN', 'Lathe', -8.4, -1.1, 'lathe'], ['SAWB', 'Saw', -8.4, .7, 'saw'], ['WELD', 'Welding', -8.4, 2.4, 'table'],
    ['FINISH', 'Edges', -5.5, -6.2, 'table'], ['POLYMER', 'Printers', -5.5, -4.5, 'print'], ['INSPECT', 'Inspection', -5.5, -2.8, 'table'], ['GATE', 'Goods in', -5.5, .7, 'rack'], ['BEAMFIT', 'Frame beams', -5.5, 2.4, 'table']];
  const shape = { mill: [[-.7, -.45, 0, 1.4, .9, .55, 11], [-.55, -.3, .62, 1.1, .5, .07, 1], [-.22, .2, .55, .44, .3, 1.25, 11], [-.2, -.25, 1.35, .4, .5, .42, 8], [-.05, -.08, 1.12, .1, .1, .25, 2]], lathe: [[-.8, -.3, 0, 1.6, .6, .7, 11], [-.75, -.22, .7, .4, .44, .42, 8], [-.35, -.06, .86, .7, .1, .1, 1], [.35, -.18, .7, .28, .36, .3, 2]],
    saw: [[-.9, -.25, 0, 1.8, .5, .6, 11], [-.15, -.3, .6, .3, .6, .7, 8], [-1.0, -.05, .62, 2.0, .1, .08, 1]], table: [[-.75, -.4, .72, 1.5, .8, .06, 8], [-.7, -.35, 0, .08, .7, .72, 11], [.62, -.35, 0, .08, .7, .72, 11], [-.4, -.2, .78, .5, .3, .06, 1]],
    print: [-.65, 0, .65].flatMap(x => [[x - .25, -.25, .7, .5, .5, .05, 11], [x - .25, .2, .75, .5, .05, .5, 11], [x - .1, -.1, .77, .2, .2, .12, 5], [x - .25, -.05, 1.12, .5, .08, .06, 8]]).concat([[-1, -.35, 0, 2, .7, .7, 9]]), rack: [[-.9, -.35, 0, .06, .7, 1.7, 0], [.84, -.35, 0, .06, .7, 1.7, 0], ...[.3, .85, 1.4].flatMap(z => [[-.9, -.35, z, 1.8, .7, .04, 9], [-.8, -.25, z + .04, .5, .45, .22, 1], [-.2, -.25, z + .04, .9, .4, .12, 2]])] };
  things.push(solid(WORK.flatMap(([, , x, y, k]) => shape[k].map(b => [x + b[0], y + b[1], ...b.slice(2)])), 9));
  const lamp = solid([[-.09, -.09, 0, .18, .18, .1]], 10), man = figure(), crate = solid([[-.17, -.12, 0, .34, .24, .12, 1]], 1);

  const H = Math.ceil(texels.length / 4096), tex = gl.createTexture(), D = new Float32Array(1024 * H * 4); D.set(texels); gl.bindTexture(gl.TEXTURE_2D, tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, 1024, H, 0, gl.RGBA, gl.FLOAT, D);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  const plane = gl.createVertexArray(); gl.bindVertexArray(plane); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const SKY = [.004, .030, .033].map(v => { v *= .78; return Math.pow(v * (2.51 * v + .03) / (v * (2.43 * v + .59) + .14), 1 / 2.2); });
  const SH = 2048, shadow = gl.createTexture(), fb = gl.createFramebuffer(); gl.bindTexture(gl.TEXTURE_2D, shadow); gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, SH, SH, 0, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadow, 0); gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  const SUN = V3.norm([.45, -.62, .95]), sunVP = M4.mul(M4.ortho(12.5, 9.5, 1, 45), M4.look(V3.add([.6, -1.8, 0], V3.mul(SUN, 22)), [.6, -1.8, 0]));

  // ---------------------------------------------------------- state
  const END = plan.end, HOLD = END + 1.2;
  const S = { t: clamp(+(Q.get('day') ?? 0), 0, END), play: !Q.has('day') && !film, speed: .35, sec: 0, tour: !Q.has('day'), pick: null };
  const VIEWS = { all: [[1.1, -2.2, .2], 14.2, -1.12, .47], shop: [[-6.4, -1.6, .5], 8.4, -.62, .42], floor: [[3.0, -4.1, .6], 7.0, -1.3, .42], line: [[3.1, 1.3, 1.2], 6.5, -1.25, .24] };
  const cam = { c: [...VIEWS.all[0]], d: VIEWS.all[1], a: VIEWS.all[2], e: VIEWS.all[3] }; let goal = null;
  const KEYS = [[0, 'shop', .05], [3.6, 'all', -.12], [7.4, 'all', .12], [10.5, 'floor', .12], [14.5, 'floor', -.06], [17.2, 'all', .02], [19.4, 'line', -.22], [HOLD, 'line', .3]];
  const along = t => { let i = 0; while (i < KEYS.length - 2 && KEYS[i + 1][0] <= t) i++; const [a, u, p] = KEYS[i], [b, v, q] = KEYS[i + 1], k = ease((t - a) / (b - a)), A = VIEWS[u], B = VIEWS[v]; return { c: V3.mix(A[0], B[0], k), d: mix(A[1], B[1], k), a: mix(A[2] + p, B[2] + q, k), e: mix(A[3], B[3], k) }; };

  const runs = (m, t) => m.test && t > m.test[0] && t < m.test[1] || t > plan.dry[0];
  const where = (m, t) => { const a = [...m.spot]; a[2] = m.top; if (!m.line || t < m.line[0]) return [a, 0, 0]; const w = Math.max(m.line[1] - m.line[0], S.speed * .9), k = clamp((t - m.line[0]) / w), up = Math.sin(Math.PI * k) * 2.2, e = ease(k); let r = m.turn; while (r > Math.PI) r -= 2 * Math.PI; const p = V3.mix(a, m.place, e); p[2] += up; return [p, r * e, k]; };
  const pose = (m, g, sec) => { const P = m.t.poses; if (P.length < 2) return [[0, 0, 0], 0]; const s = sec * 1.5 + m.base % 7, i = Math.floor(s) % P.length, k = ease((s % 1) * 1.35), a = P[i][g] || [0, 0, 0], b = P[(i + 1) % P.length][g] || [0, 0, 0]; return [[0, 1, 2].map(j => mix(a[j], b[j], k) / 1000), mix(a[3] || 0, b[3] || 0, k)]; };

  let W, Hh, VP, eye;
  const draw = pr => {
    const U = pr.U, T = S.t, fly = Math.max(.02, S.speed * .9); gl.useProgram(pr.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(U.uD, 0);
    gl.uniformMatrix4fv(U.uVP, false, pr === dark ? sunVP : VP); gl.uniform1f(U.uT, T); gl.uniform1f(U.uFly, fly); gl.uniform3fv(U.uFrom, inspect);
    if (pr === main) { gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, shadow); gl.uniform1i(U.uShadow, 1); gl.uniformMatrix4fv(U.uSun, false, sunVP); gl.uniform3fv(U.uEye, eye); gl.uniform3fv(U.uL, SUN); gl.uniform1f(U.uFade, 1); gl.uniform1f(U.uLive, 1.6); gl.uniform1f(U.uPick, 0); gl.uniform1f(U.uGo, 0); gl.uniform1i(U.uTint, 0); }
    const put = (o, p, r = 0, off = 0, n = o.n) => { gl.bindVertexArray(o.vao); gl.uniform1i(U.uBase, o.base); gl.uniform3fv(U.uPos, p); gl.uniform4f(U.uRot, Math.cos(r), Math.sin(r), 0, 0); gl.drawElements(gl.TRIANGLES, n, gl.UNSIGNED_INT, off * 4); };
    const still = () => { gl.uniform3f(U.uOff, 0, 0, 0); gl.uniform1f(U.uTurn, 0); gl.uniform3f(U.uAxis, 0, 0, 0); gl.uniform1i(U.uDir, 2); };
    still(); gl.uniform1f(U.uUnit, .001); gl.uniform3f(U.uSpot, 0, 0, 0); for (const o of things) put(o, [0, 0, 0]);
    for (const m of machines) { const k = m.line ? 1 - ease((T - m.line[1]) / Math.max(.25, fly)) : 1; if (k > 0) put(BENCHES[m.type === 'N02' ? 'small' : m.top < .1 ? 'low' : 'big'], [m.spot[0], m.spot[1], k < 1 ? -.8 * (1 - k) : 0]); }
    // people stand where the plan has work for them
    const who = []; const near = (x, y, i) => who.push([x + (i ? .74 : -.74), y - .1, i ? Math.PI : 0]);
    for (const m of machines) { if (T > m.build[0] && T < m.build[1]) near(m.spot[0], m.spot[1] - .1, m.base & 1); if (m.line && T > m.line[0] && T < m.line[1] && m.type !== 'N02') who.push([m.place[0] - .4, -.65, Math.PI / 2], [m.place[0] + .5, -.65, Math.PI / 2]); }
    if (T > plan.erect[0] && T < plan.erect[1]) who.push([1 + 4 * ((T * 3) % 1), -.6, Math.PI / 2], [4.6 - 3 * ((T * 2) % 1), 3.5, -Math.PI / 2]);
    if (T > plan.dry[0]) who.push([6.75, .7, Math.PI]);
    for (const [x, y, r] of who.slice(0, 12)) put(man, [x, y, 0], r);
    for (const [id, , x, y, k] of WORK) { const u = plan.use[id]?.[Math.floor(T / .05)] || 0; if (pr === main) { gl.uniform1f(U.uLive, .08 + 2.6 * Math.min(1, u)); put(lamp, [x + .0, y + (k === 'mill' ? .3 : .25), k === 'mill' ? 1.82 : k === 'rack' ? 1.72 : 1.28]); } if (u > .1) put(crate, [x + .55, y - .75, .02]); }
    if (pr === main) gl.uniform1f(U.uLive, 1.0);
    gl.uniform1f(U.uUnit, .0001);
    for (const m of machines) {
      const [p, r] = where(m, T), go = runs(m, T); gl.uniform3fv(U.uSpot, m.spot); if (pr === main) { gl.uniform1f(U.uPick, S.pick === m ? 1 : 0); gl.uniform1f(U.uGo, go ? .22 : .05); }
      for (const [g, off, n] of m.t.groups) { if (!n) continue; if (go && g !== 'fixed') { const [o, a] = pose(m, g, S.sec), s = m.t.spin[g]; gl.uniform3fv(U.uOff, o); if (s) { gl.uniform3fv(U.uAxis, V3.mul(s[1], .001)); gl.uniform1i(U.uDir, s[0]); gl.uniform1f(U.uTurn, (S.sec * 5) % 6.2832 || 1e-4); } else gl.uniform1f(U.uTurn, 0); } else still();
        put({ vao: m.t.vao, base: m.base }, p, r, off, n); }
    }
    still(); if (pr === main) gl.uniform1f(U.uGo, 0);
  };
  const render = () => {
    const c = gl.canvas, q = film ? 1 : Math.min(devicePixelRatio || 1, 1.75); W = Math.round(c.clientWidth * q); Hh = Math.round(c.clientHeight * q); if (c.width !== W || c.height !== Hh) { c.width = W; c.height = Hh; }
    eye = [cam.c[0] + cam.d * Math.cos(cam.e) * Math.cos(cam.a), cam.c[1] + cam.d * Math.cos(cam.e) * Math.sin(cam.a), Math.max(.15, cam.c[2] + cam.d * Math.sin(cam.e))];
    VP = M4.mul(M4.persp(W / Hh > 1 ? .72 : 1.15, W / Hh, .15, 90), M4.look(eye, cam.c));
    gl.enable(gl.DEPTH_TEST); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.viewport(0, 0, SH, SH); gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 3); draw(dark); gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, Hh); gl.clearColor(...SKY, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); draw(main);
    const U = ground.U; gl.useProgram(ground.p); gl.bindVertexArray(plane); gl.uniformMatrix4fv(U.uVP, false, VP); gl.uniformMatrix4fv(U.uSun, false, sunVP); gl.uniform3fv(U.uEye, eye); gl.uniform3fv(U.uL, SUN); gl.uniform1f(U.uFade, 1); gl.uniform1i(U.uShadow, 1); gl.uniform4fv(U.uZone, [...SHOP, ...PILE, ...BENCH, ...LINE]); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  };

  // ---------------------------------------------------------- words and numbers
  const count = (f, T) => machines.filter(m => m[f] && T >= m[f][1]).length, partsAt = T => { const d = plan.done; let i = 0; while (i < 200 && d[i + 1] <= T) i++; return T <= 0 ? 0 : i >= 200 ? plan.parts : Math.round((i + (T - d[i]) / Math.max(1e-6, d[i + 1] - d[i])) / 200 * plan.parts); };
  const story = T => { const b = machines.filter(m => T > m.build[0] && T < m.build[1]).length, l = machines.filter(m => m.line && T > m.line[0] && T < m.line[1]).length;
    return T >= END ? 'The line has run for 48 hours without a stop. In the plan, that is when it is finished.' : T > plan.dry[1] ? 'The whole line works for 48 hours without a stop.' : T > plan.dry[0] ? 'All machines move together for the first time.' : l ? 'Machines that passed their test go into the line.' : T > plan.erect[0] && T < plan.erect[1] ? 'Two people put up the frame. Others assemble the first machines.' : b ? `People assemble ${b === 1 ? 'one machine' : b + ' machines'} and test the finished ones on a bench.` : T > 14.6 ? 'Every part is made. The last machines are tested.' : 'The workshop cuts, mills and prints the parts. Each one lands on the bench of its machine.'; };
  const nf = new Intl.NumberFormat('en-AU');
  const words = () => { const T = Math.min(S.t, END); $('#day').textContent = `Day ${T.toFixed(1)}`; const s = story(T); if ($('#now').textContent !== s) $('#now').textContent = s;
    $('#count').innerHTML = `<div><strong>${nf.format(partsAt(T))}</strong><span>of ${nf.format(plan.parts)} workshop jobs done</span></div><div><strong>${count('build', T)}</strong><span>of ${machines.length} machines assembled</span></div><div><strong>${count('line', T)}</strong><span>in the line</span></div>`;
    const v = T / END * 1000; $('#t').value = v; $('#t').style.setProperty('--p', v / 10 + '%'); };
  const TAGS = [['Workshop', [-6.8, 3.6, 0]], ['Frame parts', [-2.25, 3.4, 0]], ['Assembly and tests', [3.4, -7.4, 0]], ['The line', [3, 3.5, 2.95]]].map(([n, p]) => { const e = document.createElement('div'); e.className = 'tag'; e.textContent = n; document.body.append(e); return [e, p]; });
  const project = p => { const v = VP, w = v[3] * p[0] + v[7] * p[1] + v[11] * p[2] + v[15]; return [(v[0] * p[0] + v[4] * p[1] + v[8] * p[2] + v[12]) / w, (v[1] * p[0] + v[5] * p[1] + v[9] * p[2] + v[13]) / w, w]; };
  const tags = () => TAGS.forEach(([e, p]) => { const [x, y, w] = project(p), ok = !film && w > 0 && !(e.textContent === 'Frame parts' && S.t > plan.erect[1]) && Math.abs(x) < .93 && Math.abs(y) < .8; e.hidden = !ok; if (ok) e.style.transform = `translate(${(x * .5 + .5) * innerWidth}px,${(.5 - y * .5) * innerHeight}px) translate(-50%,-50%)`; });

  // ---------------------------------------------------------- controls
  const c = gl.canvas, ptr = new Map(); let moved = 0, pinch = 0;
  const free = () => { S.tour = false; goal = null; $('#tour').classList.remove('on'); };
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
  const playing = v => { S.play = v; $('#play').textContent = v ? 'Pause' : 'Play'; $('#play').classList.toggle('on', v); };
  $('#play').onclick = () => { if (S.t >= END) S.t = 0; playing(!S.play); };
  $('#t').oninput = e => { S.t = e.target.value / 1000 * END; playing(false); };
  $('#speed').onchange = e => S.speed = +e.target.value;
  $('#tour').onclick = () => { S.tour = !S.tour; goal = null; $('#tour').classList.toggle('on', S.tour); };
  document.querySelectorAll('[data-view]').forEach(b => b.onclick = () => { free(); const v = VIEWS[b.dataset.view]; goal = { c: v[0], d: v[1], a: v[2], e: v[3] }; });
  if (Q.has('view')) { free(); const v = VIEWS[Q.get('view')] || VIEWS.all; Object.assign(cam, { c: [...v[0]], d: v[1], a: v[2], e: v[3] }); }
  if (Q.has('machine')) show(machines.find(m => m.name === Q.get('machine')) || null);
  playing(S.play); $('#tour').classList.toggle('on', S.tour);
  if (matchMedia('(prefers-reduced-motion: reduce)').matches && !film) { playing(false); free(); }

  const toward = (g, k) => { cam.c = V3.mix(cam.c, g.c, k); cam.d = mix(cam.d, g.d, k); let da = (g.a - cam.a) % (2 * Math.PI); if (da > Math.PI) da -= 2 * Math.PI; if (da < -Math.PI) da += 2 * Math.PI; cam.a += da * k; cam.e = mix(cam.e, g.e, k); };
  const step = dt => { S.sec += dt; if (S.play) { S.t += dt * S.speed; if (S.t > HOLD + 1.5) S.t = 0; } if (S.tour) toward(along(Math.min(S.t, HOLD)), film ? 1 : 1 - Math.exp(-dt * 2.2)); else if (goal) toward(goal, 1 - Math.exp(-dt * 4)); render(); words(); tags(); };
  // everything that is fitted at this moment, as triangles in millimetres. least: leave out smaller pieces. most: only so many of the largest pieces, as plain boxes
  const model = (T, { least = 0, most = 0, floor = true } = {}) => {
    const out = [], L = [], F = [0, 2, 3, 0, 3, 1, 4, 5, 7, 4, 7, 6, 0, 1, 5, 0, 5, 4, 2, 6, 7, 2, 7, 3, 0, 4, 6, 0, 6, 2, 1, 3, 7, 1, 7, 5];
    const at = (p, r, o) => { const c = Math.cos(r), s = Math.sin(r); return q => [p[0] * 1000 + c * q[0] - s * q[1], p[1] * 1000 + s * q[0] + c * q[1], p[2] * 1000 + q[2]]; };
    const cube = (c, d, f) => { const v = []; for (let i = 0; i < 8; i++) v.push(f([0, 1, 2].map(k => c[k] + (i >> k & 1 ? .5 : -.5) * d[k]))); return F.map(i => v[i]); };
    const last = Math.max(...plan.frame.map(f => f[8]));
    for (const f of plan.frame) if (T >= mix(plan.erect[0], plan.erect[1], (f[8] + 1) / (last + 1)) && Math.hypot(...f.slice(4, 7)) >= least) L.push([f[4] * f[5] + f[5] * f[6] + f[4] * f[6], () => cube([f[1] + f[4] / 2, f[2] + f[5] / 2, f[3] + f[6] / 2], f.slice(4, 7), q => q)]);
    for (const m of machines) { const [p, r] = where(m, T); if (!floor && p[1] < -.2) continue; const go = at(p, r), v = new Int16Array(raw, m.t.v, m.t.nv * 4), f = new Uint32Array(raw, m.t.f, m.t.nf);
      const ok = m.t.pieces.map((q, i) => T >= D[(m.base + i * 3) * 4 + 1] && Math.hypot(...q.slice(7)) >= least);
      if (most) m.t.pieces.forEach((q, i) => ok[i] && L.push([q[7] * q[8] + q[8] * q[9] + q[7] * q[9], () => cube(q.slice(4, 7), q.slice(7), go)]));
      else for (let i = 0; i < f.length; i++) { const k = f[i] * 4; if (ok[v[k + 3]]) out.push(go([v[k] / 10, v[k + 1] / 10, v[k + 2] / 10])); } }
    L.sort((a, b) => b[0] - a[0]); for (const [, f] of most ? L.slice(0, most) : L) out.push(...f()); return out; };
  const stl = V => { const n = V.length / 3, b = new DataView(new ArrayBuffer(84 + 50 * n)); b.setUint32(80, n, true); for (let i = 0; i < n; i++) { const [p, q, s] = V.slice(3 * i, 3 * i + 3), w = V3.norm(V3.cross(V3.sub(q, p), V3.sub(s, p))); [w, p, q, s].forEach((v, j) => v.forEach((x, k) => b.setFloat32(84 + 50 * i + 12 * j + 4 * k, x, true))); } return b.buffer; };
  $('#save').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([stl(model(Math.min(S.t, END)))], { type: 'model/stl' })); a.download = `assembler-day-${Math.min(S.t, END).toFixed(1)}.stl`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1e4); };

  window.SIM = { model, stl, S, cam, plan, machines, END, HOLD, step, along, at(t, sec, speed) { S.t = t; S.sec = sec; S.speed = speed ?? S.speed; Object.assign(cam, along(Math.min(t, HOLD))); render(); words(); tags(); } };
  if (film) { step(0); document.body.dataset.ready = '1'; return; }
  let last = performance.now(); const loop = now => { const dt = clamp((now - last) / 1000, 0, .1); last = now; if (!document.hidden) step(dt); requestAnimationFrame(loop); }; requestAnimationFrame(loop); document.body.dataset.ready = '1';
})().catch(e => { console.error(e); $('#now').textContent = 'The 3D view could not start: ' + e.message; });
