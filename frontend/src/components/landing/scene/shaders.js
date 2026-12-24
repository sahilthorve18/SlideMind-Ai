export const VERT = `
attribute vec4 a0, a1, a2, a3, a4, seed;
uniform float uStep, uTime, uSpin, uAspect, uDpr, uIntro, uFit, uEnergy, uWaveAge, uScroll;
uniform vec2 uRing, uOffset, uTilt;
uniform vec3 uMouse, uWave;
varying vec3 vColor;
varying float vAlpha;

const float DIST = 12.0;

vec3 spinY(vec3 p, float a) {
  float c = cos(a), s = sin(a);
  return vec3(p.x * c + p.z * s, p.y, p.z * c - p.x * s);
}
vec3 spinX(vec3 p, float a) {
  float c = cos(a), s = sin(a);
  return vec3(p.x, p.y * c - p.z * s, p.y * s + p.z * c);
}

vec4 shape(float i) {
  if (i < 0.5) {
    float r = length(a0.xz);
    vec3 p = spinY(a0.xyz, uSpin * 0.9 / (r * r));
    p.y += sin(atan(p.z, p.x) * 3.0 + uTime * 0.5) * 0.035;
    p = spinX(p * vec3(uRing.x, uRing.x, uRing.x), uRing.y);
    float c = cos(0.16), s = sin(0.16);
    p.xy = vec2(p.x * c - p.y * s, p.x * s + p.y * c);
    return vec4(p * mix(0.15, 1.0, uIntro), a0.w);
  }
  if (i < 1.5) return vec4(a1.xyz * uFit, a1.w);
  if (i < 2.5) return vec4(spinX(spinY(a2.xyz, uSpin * 1.3), 0.35) * min(uFit * 1.12, 0.92) - vec3(0.0, 0.25, 0.0), a2.w);
  if (i < 3.5) return vec4(spinY(a3.xyz, -0.28 + sin(uTime * 0.4) * 0.12) * uFit, a3.w);
  return vec4(a4.xyz * uFit * 0.92, a4.w);
}

void main() {
  float i = min(floor(uStep), 3.0);
  float f = uStep - i;
  float m = smoothstep(seed.x * 0.45, seed.x * 0.45 + 0.55, f);
  vec4 from = shape(i), to = shape(i + 1.0);
  // between two scenes the old shape lifts away and the new one rises in behind it, slower than the text in front
  if (i > 0.5) {
    from.xyz *= 1.0 - f * 0.08;
    from.y += f * f * 1.1;
    to.xyz *= 0.9 + f * 0.1;
    to.y -= (1.0 - f) * (1.0 - f) * 1.5;
  }
  vec3 p = mix(from.xyz, to.xyz, m);
  float accent = mix(from.w, to.w, m);

  // travelling particles swirl instead of moving in straight lines
  float loose = sin(m * 3.14159);
  vec3 q = p * 0.7 + seed.yzw * 6.0;
  p += loose * vec3(sin(q.y * 1.7 + uTime), cos(q.z * 1.5 + uTime * 0.8), sin(q.x * 1.3 - uTime * 0.9)) * (0.5 + seed.w * 1.3) * max(uFit, 0.5);
  // nothing is ever perfectly still
  p += vec3(sin(uTime * 0.9 + seed.y * 40.0), cos(uTime * 0.8 + seed.z * 40.0), sin(uTime + seed.w * 40.0)) * 0.018;

  // scrolling drags the field: near particles more than far ones
  p.y += uScroll * (0.12 + seed.w * seed.w * 0.75);

  p = spinX(spinY(p, uTilt.x), uTilt.y);
  p.xy += uOffset;

  // the cursor parts the field
  vec2 d = p.xy - uMouse.xy;
  float near = exp(-dot(d, d) / 0.9) * uMouse.z;
  p.xy += normalize(d + 0.0001) * near * 0.75;
  p.z += near * 2.2 * (seed.w - 0.2);

  // a click sends a ripple through it
  vec2 w = p.xy - uWave.xy;
  float band = exp(-pow(length(w) - uWaveAge * 9.0, 2.0) * 1.6) * exp(-uWaveAge * 1.5) * uWave.z;
  p.xy += normalize(w + 0.0001) * band * 0.9;
  p.z += band * 1.6;

  float depth = DIST - p.z;
  gl_Position = vec4(p.x * 3.0 / uAspect, p.y * 3.0, 0.0, depth);
  if (depth < 1.0) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);

  // out-of-focus points grow and dim, like a lens
  float blur = clamp(abs(p.z) * 0.16 - 0.12, 0.0, 1.6);
  float base = (1.5 + seed.y * seed.y * 2.4) * mix(0.72, 1.0, smoothstep(0.3, 0.9, uFit));
  gl_PointSize = base * (1.0 + blur * 1.7) * (DIST / depth) * uDpr;

  vec2 ndc = gl_Position.xy / gl_Position.w;
  ndc.x -= uOffset.x * 3.0 / (uAspect * DIST); // the quiet zone follows the scene's centre
  float hero = 1.0 - smoothstep(0.0, 0.6, uStep);
  float clear = mix(1.0, mix(uAspect < 1.0 ? 0.1 : 0.16, 1.0, smoothstep(0.45, 0.95, length(ndc * vec2(uAspect < 1.0 ? 0.5 : 1.0, 0.95)))), hero);
  float twinkle = 0.75 + 0.25 * sin(uTime * (1.0 + seed.z * 2.0) + seed.x * 60.0);
  vAlpha = (0.55 + seed.w * 0.55) * twinkle * clear / (1.0 + blur * 2.4);
  vAlpha *= 1.0 + near * 1.2 + band * 2.5 + uEnergy * 0.5;

  vec3 cool = mix(vec3(0.96, 0.90, 0.83), vec3(0.72, 0.62, 0.52), seed.z);
  vColor = mix(cool, vec3(0.97, 0.52, 0.12), clamp(accent + band + near * 0.4, 0.0, 1.0));
}
`

export const FRAG = `
precision mediump float;
uniform float uAlpha;
varying vec3 vColor;
varying float vAlpha;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  float a = (1.0 - smoothstep(0.25, 1.0, d)) * vAlpha * uAlpha;
  gl_FragColor = vec4(vColor * a, a * 0.35);
}
`
