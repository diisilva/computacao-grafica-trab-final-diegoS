"""
Enhanced Sphere Tracing — implementação didática mais completa

Trabalho 3.1 e 3.2 - Tópicos Especiais em Computação Gráfica
Autores do trabalho: Miruna Onofrei e Diego Silva

Artigo-base:
    Enhanced Sphere Tracing
    Benjamin Keinert, Henry Schäfer, Johann Korndörfer, Urs Ganse, Marc Stamminger
    Smart Tools and Apps for Graphics - Eurographics Italian Chapter Conference, 2014
    DOI: https://doi.org/10.2312/stag.20141233

Objetivo da implementação:
    Demonstrar, em Python + PyOpenGL + GLSL, a ideia central do artigo:
    acelerar e melhorar o Sphere Tracing clássico aplicado a superfícies implícitas/SDF.

Técnicas do artigo contempladas nesta versão:
    1. Sphere Tracing clássico, para comparação.
    2. Over-relaxation com omega em [1, 2), limitado em 1.95 no código.
    3. Fallback conservativo inspirado no Listing 2 do artigo:
       detecta falha quando as unbounding spheres consecutivas deixam de se sobrepor.
    4. Seleção de candidato de interseção por métrica em screen-space.
    5. Dynamic epsilon aplicado aos raios secundários de sombra como demonstração do conceito
       de evitar self-intersection usando epsilon local.
    6. Redução de descontinuidade por fixed-point iteration, aplicada como pós-processamento
       do ponto encontrado pelo marching.
    7. Modo didático de bounding volume convexo: usa uma esfera de bounding para limitar
       a região de marcha de um objeto convexo.

Dependências:
    pip install PyOpenGL PyOpenGL_accelerate

Linux/Ubuntu/WSL:
    sudo apt update
    sudo apt install freeglut3-dev

Windows:
    Instale PyOpenGL via pip. Em algumas instalações pode ser necessário instalar FreeGLUT
    ou usar uma distribuição Python que já inclua suporte OpenGL/GLUT.

Execução:
    python enhanced_sphere_tracing_full.py

Controles:
    C ou R      alterna comparação lado a lado: clássico | enhanced
    H           alterna heatmap de iterações
    M           alterna seleção screen-space do ponto de interseção
    F           alterna fixed-point discontinuity reduction
    E           alterna dynamic epsilon nos raios secundários de sombra
    B           alterna demonstração com bounding volume convexo
    + / -       aumenta/diminui omega em [1.00, 1.95]
    W / S       move luz no eixo Y
    A / D       move luz no eixo X
    Setas       move luz nos eixos X/Z
    ESC         sai
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass

from OpenGL.GL import *
from OpenGL.GLUT import *


@dataclass
class AppState:
    width: int = 900
    height: int = 700
    omega: float = 1.35
    compare: bool = True
    heatmap: bool = False
    use_screen_metric: bool = True
    use_fixed_point: bool = True
    use_dynamic_epsilon: bool = True
    bounds_demo: bool = False
    light_x: float = 3.0
    light_y: float = 5.0
    light_z: float = 3.0
    start_time: float = 0.0
    shader_program: int | None = None


STATE = AppState()


VERT_SRC = r"""
#version 120
void main() {
    gl_Position = gl_Vertex;
}
"""


FRAG_SRC = r"""
#version 120

uniform float u_time;
uniform vec2  u_resolution;
uniform vec3  u_light;
uniform float u_omega;
uniform bool  u_compare;
uniform bool  u_heatmap;
uniform bool  u_use_screen_metric;
uniform bool  u_use_fixed_point;
uniform bool  u_use_dynamic_epsilon;
uniform bool  u_bounds_demo;

const int   MAX_STEPS = 96;
const float T_MAX     = 24.0;
const float HIT_EPS   = 0.0008;
const float PI        = 3.14159265359;

// -----------------------------------------------------------------------------
// Signed Distance Functions - SDFs
// -----------------------------------------------------------------------------
float sdSphere(vec3 p, float r) {
    return length(p) - r;
}

float sdBox(vec3 p, vec3 b) {
    vec3 q = abs(p) - b;
    return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0);
}

float sdTorus(vec3 p, vec2 t) {
    vec2 q = vec2(length(p.xz) - t.x, p.y);
    return length(q) - t.y;
}

float sdCapsule(vec3 p, vec3 a, vec3 b, float r) {
    vec3 pa = p - a;
    vec3 ba = b - a;
    float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
    return length(pa - ba * h) - r;
}

float sdPlane(vec3 p) {
    return p.y + 1.45;
}

float smin(float a, float b, float k) {
    float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0);
    return mix(b, a, h) - k * h * (1.0 - h);
}

vec2 opUnion(vec2 a, vec2 b) {
    return (a.x < b.x) ? a : b;
}

// Cena principal: uma composição de primitivas SDF com animação simples.
vec2 mapMainScene(vec3 p) {
    float t = u_time * 0.65;

    vec3 sp = p - vec3(sin(t) * 0.85, abs(sin(t * 1.15)) * 0.55 - 0.72, cos(t) * 0.75);
    float dSphere = sdSphere(sp, 0.50);

    vec3 tor = p - vec3(0.0, -0.82, 0.0);
    tor.xz *= mat2(cos(t * 0.35), -sin(t * 0.35), sin(t * 0.35), cos(t * 0.35));
    float dTorus = sdTorus(tor, vec2(0.58, 0.20));

    float dBlend = smin(dSphere, dTorus, 0.25);
    vec2 obj = vec2(dBlend, 2.0);

    float dBox = sdBox(p - vec3(-1.35, -0.75, -0.25), vec3(0.28, 0.55, 0.28));
    obj = opUnion(obj, vec2(dBox, 3.0));

    float dCapsule = sdCapsule(p, vec3(1.05, -1.10, -0.45), vec3(1.55, -0.35, 0.40), 0.16);
    obj = opUnion(obj, vec2(dCapsule, 4.0));

    vec2 plane = vec2(sdPlane(p), 1.0);
    return opUnion(plane, obj);
}

// Modo de demonstração para a técnica de convex bounding volume:
// o objeto é um cubo SDF convexo contido em uma esfera de bounding.
vec2 mapBoundedConvexObject(vec3 p) {
    vec3 q = p - vec3(0.0, -0.35, 0.0);
    q.xz *= mat2(cos(0.6), -sin(0.6), sin(0.6), cos(0.6));
    float d = sdBox(q, vec3(0.75, 0.75, 0.75));
    return vec2(d, 3.0);
}

vec2 map(vec3 p) {
    if (u_bounds_demo) {
        return mapBoundedConvexObject(p);
    }
    return mapMainScene(p);
}

// -----------------------------------------------------------------------------
// Utilitários geométricos
// -----------------------------------------------------------------------------
vec2 intersectBoundingSphere(vec3 ro, vec3 rd, vec3 center, float radius) {
    vec3 oc = ro - center;
    float b = dot(oc, rd);
    float c = dot(oc, oc) - radius * radius;
    float h = b * b - c;
    if (h < 0.0) return vec2(-1.0, -1.0);
    h = sqrt(h);
    return vec2(-b - h, -b + h);
}

void getTraceRange(vec3 ro, vec3 rd, out float tMin, out float tMax, out float canTrace) {
    tMin = 0.0;
    tMax = T_MAX;
    canTrace = 1.0;

    if (u_bounds_demo) {
        vec2 hit = intersectBoundingSphere(ro, rd, vec3(0.0, -0.35, 0.0), 1.35);
        if (hit.y < 0.0 || hit.x > T_MAX) {
            canTrace = 0.0;
        } else {
            tMin = max(hit.x, 0.0);
            tMax = min(hit.y, T_MAX);
        }
    }
}

vec3 calcNormal(vec3 p) {
    float e = 0.001;
    return normalize(vec3(
        map(p + vec3( e, 0.0, 0.0)).x - map(p - vec3( e, 0.0, 0.0)).x,
        map(p + vec3(0.0,  e, 0.0)).x - map(p - vec3(0.0,  e, 0.0)).x,
        map(p + vec3(0.0, 0.0,  e)).x - map(p - vec3(0.0, 0.0,  e)).x
    ));
}

float pixelRadiusAtOne() {
    // Raio aproximado de um pixel no plano de projeção em t = 1.
    return 1.0 / max(u_resolution.y, 1.0);
}

float fixedPointRefine(vec3 ro, vec3 rd, float t, float tMax) {
    // Artigo, seção 3.4: p_{i+1} = p_i + d * ( f(p_i) - err(||p_i-o||) ).
    // Aqui err(dist) é aproximado por pixelRadius * dist.
    float px = pixelRadiusAtOne();
    for (int j = 0; j < 3; ++j) {
        vec3 p = ro + rd * t;
        float f = map(p).x;
        float allowedError = px * max(length(p - ro), 0.0001);
        t += (f - allowedError);
        t = clamp(t, 0.0, tMax);
    }
    return t;
}

// -----------------------------------------------------------------------------
// Ray casting: clássico e enhanced
// Retorno: vec4(t, materialId, hitFlag, iterationCount)
// -----------------------------------------------------------------------------
vec4 traceClassic(vec3 ro, vec3 rd) {
    float tMin, tMax, canTrace;
    getTraceRange(ro, rd, tMin, tMax, canTrace);
    if (canTrace < 0.5) return vec4(T_MAX, 0.0, 0.0, 0.0);

    float t = tMin;
    float mat = 0.0;
    float iter = 0.0;

    for (int i = 0; i < MAX_STEPS; ++i) {
        iter = float(i + 1);
        vec2 res = map(ro + rd * t);
        float radius = abs(res.x);
        mat = res.y;

        if (radius < HIT_EPS) {
            return vec4(t, mat, 1.0, iter);
        }

        t += max(res.x, HIT_EPS);
        if (t > tMax) break;
    }
    return vec4(t, mat, 0.0, iter);
}

vec4 traceEnhanced(vec3 ro, vec3 rd) {
    float tMin, tMax, canTrace;
    getTraceRange(ro, rd, tMin, tMax, canTrace);
    if (canTrace < 0.5) return vec4(T_MAX, 0.0, 0.0, 0.0);

    // Listing 2 do artigo usa omega em [1, 2). O Python limita em 1.95.
    float localOmega = clamp(u_omega, 1.0, 1.95);
    float t = tMin;
    float previousRadius = 0.0;
    float stepLength = 0.0;
    float candidateError = 1.0e20;
    float candidateT = t;
    float candidateMat = 0.0;
    float iter = 0.0;
    float px = pixelRadiusAtOne();

    float initialF = map(ro + rd * t).x;
    float functionSign = (initialF < 0.0) ? -1.0 : 1.0;

    for (int i = 0; i < MAX_STEPS; ++i) {
        iter = float(i + 1);
        vec2 res = map(ro + rd * t);
        float signedRadius = functionSign * res.x;
        float radius = abs(signedRadius);

        // Critério do paper: se as esferas consecutivas deixam de se sobrepor,
        // a relaxação pode ter ultrapassado uma superfície.
        bool sorFail = (localOmega > 1.0001) && ((radius + previousRadius) < stepLength);

        if (sorFail) {
            // Fallback fiel ao Listing 2 do paper:
            // retrocede ao ponto seguro anterior (t_prev) e avança pelo raio
            // conservativo (previousRadius), desligando a over-relaxation.
            t -= stepLength;           // volta a t_prev
            stepLength = previousRadius; // passo conservativo a partir de t_prev
            localOmega = 1.0;
        } else {
            stepLength = signedRadius * localOmega;
        }

        previousRadius = radius;

        float safeT = max(t, 0.0001);
        float error = radius / safeT;
        if (!sorFail && error < candidateError) {
            candidateT = t;
            candidateError = error;
            candidateMat = res.y;
        }

        bool convergedByScreen = u_use_screen_metric && (error < px);
        bool convergedByEps = (!u_use_screen_metric) && (radius < HIT_EPS);
        if ((!sorFail && (convergedByScreen || convergedByEps)) || t > tMax) {
            break;
        }

        t += stepLength;
        if (t < 0.0) break;
    }

    float finalT = u_use_screen_metric ? candidateT : t;
    finalT = clamp(finalT, tMin, tMax);

    if (u_use_fixed_point) {
        finalT = fixedPointRefine(ro, rd, finalT, tMax);
    }

    vec2 finalRes = map(ro + rd * finalT);
    float finalRadius = abs(finalRes.x);
    float finalError = finalRadius / max(finalT, 0.0001);

    // Em modo screen-space, aceitar candidato subpixel. Sem esse modo, exigir HIT_EPS.
    bool hit = u_use_screen_metric ? (candidateError < px * 1.5 || finalRadius < HIT_EPS * 4.0)
                                  : (finalRadius < HIT_EPS * 2.0);

    if (finalT >= tMax) hit = false;
    return vec4(finalT, finalRes.y, hit ? 1.0 : 0.0, iter);
}

// -----------------------------------------------------------------------------
// Iluminação
// -----------------------------------------------------------------------------
vec3 skyColor(vec3 rd) {
    float t = clamp(rd.y * 0.5 + 0.5, 0.0, 1.0);
    vec3 horizon = vec3(0.05, 0.08, 0.20);
    vec3 zenith  = vec3(0.01, 0.015, 0.05);
    return mix(horizon, zenith, t * t);
}

float softShadow(vec3 ro, vec3 rd, float mint, float maxt, float k) {
    float res = 1.0;
    float t = mint;
    for (int i = 0; i < 36; ++i) {
        float h = map(ro + rd * t).x;
        if (h < 0.0008) return 0.0;
        res = min(res, k * h / max(t, 0.0001));
        t += clamp(h, 0.015, 0.22);
        if (t > maxt) break;
    }
    return clamp(res, 0.0, 1.0);
}

float calcAO(vec3 pos, vec3 nor) {
    float occ = 0.0;
    float sca = 1.0;
    for (int i = 0; i < 5; ++i) {
        float hr = 0.01 + 0.12 * float(i) / 4.0;
        float dd = map(pos + nor * hr).x;
        occ += (hr - dd) * sca;
        sca *= 0.92;
    }
    return clamp(1.0 - 3.0 * occ, 0.0, 1.0);
}

vec3 materialColor(float matId, vec3 pos) {
    if (matId < 1.5) {
        vec2 grid = floor(pos.xz * 1.5);
        float checker = mod(grid.x + grid.y, 2.0);
        return mix(vec3(0.08, 0.08, 0.11), vec3(0.18, 0.18, 0.23), checker);
    }
    if (matId < 2.5) return vec3(0.95, 0.55, 0.08);
    if (matId < 3.5) return vec3(0.22, 0.70, 0.95);
    return vec3(0.80, 0.35, 0.95);
}

vec3 shade(vec3 ro, vec3 rd, vec4 tr) {
    if (tr.z < 0.5) {
        return pow(skyColor(rd), vec3(0.4545));
    }

    vec3 pos = ro + rd * tr.x;
    vec3 nor = calcNormal(pos);
    vec3 base = materialColor(tr.y, pos);

    vec3 ldir = normalize(u_light - pos);
    float diff = max(dot(nor, ldir), 0.0);
    vec3 refl = reflect(-ldir, nor);
    float spec = pow(max(dot(-rd, refl), 0.0), 96.0);

    // Se ativado, usa epsilon dinâmico inspirado na seção 3.3 do artigo.
    // No paper ele é usado para refração; aqui é adaptado ao raio secundário de sombra.
    float localDist = abs(map(pos).x);
    float epsMin = 0.0015;
    float epsDynamic = 2.0 * max(epsMin, localDist);
    float shadowEps = u_use_dynamic_epsilon ? epsDynamic : epsMin;

    float sha = softShadow(pos + nor * shadowEps, ldir, 0.02, 12.0, 18.0);
    float ao = calcAO(pos, nor);

    vec3 ambient = 0.12 * base * ao;
    vec3 rim = vec3(0.10, 0.40, 1.0) * pow(clamp(1.0 - dot(nor, -rd), 0.0, 1.0), 4.0) * 0.45 * ao;
    vec3 col = ambient + base * diff * sha + vec3(1.0, 0.93, 0.75) * spec * sha + rim;

    float fog = 1.0 - exp(-tr.x * 0.045);
    col = mix(col, skyColor(rd), fog);
    return pow(clamp(col, 0.0, 1.0), vec3(0.4545));
}

vec3 heatColor(float iterCount, float hitFlag) {
    float x = clamp(iterCount / float(MAX_STEPS), 0.0, 1.0);
    vec3 low  = vec3(0.05, 0.18, 0.60);
    vec3 mid  = vec3(0.08, 0.80, 0.72);
    vec3 high = vec3(1.00, 0.72, 0.05);
    vec3 c = (x < 0.5) ? mix(low, mid, x * 2.0) : mix(mid, high, (x - 0.5) * 2.0);
    if (hitFlag < 0.5) c *= 0.35;
    return c;
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution.xy) / u_resolution.y;

    vec3 ro = vec3(0.0, 0.85, 3.35);
    vec3 target = vec3(0.0, -0.55, 0.0);
    if (u_bounds_demo) {
        ro = vec3(0.0, 0.7, 3.0);
        target = vec3(0.0, -0.35, 0.0);
    }

    vec3 forward = normalize(target - ro);
    vec3 right = normalize(cross(forward, vec3(0.0, 1.0, 0.0)));
    vec3 up = cross(right, forward);
    vec3 rd = normalize(uv.x * right + uv.y * up + 1.75 * forward);

    vec4 tr;
    bool leftPanel = gl_FragCoord.x < u_resolution.x * 0.5;

    if (u_compare) {
        if (leftPanel) tr = traceClassic(ro, rd);
        else           tr = traceEnhanced(ro, rd);
    } else {
        tr = traceEnhanced(ro, rd);
    }

    vec3 color = u_heatmap ? heatColor(tr.w, tr.z) : shade(ro, rd, tr);

    // Linha divisória na comparação.
    if (u_compare && abs(gl_FragCoord.x - u_resolution.x * 0.5) < 1.2) {
        color = vec3(1.0, 0.82, 0.15);
    }

    // Vinheta leve.
    float vignette = smoothstep(1.3, 0.25, length(uv));
    color *= mix(0.78, 1.0, vignette);

    gl_FragColor = vec4(color, 1.0);
}
"""


def compile_shader(src: str, shader_type: int) -> int:
    shader = glCreateShader(shader_type)
    glShaderSource(shader, src)
    glCompileShader(shader)
    ok = glGetShaderiv(shader, GL_COMPILE_STATUS)
    if not ok:
        log = glGetShaderInfoLog(shader).decode("utf-8", errors="replace")
        raise RuntimeError(f"Erro ao compilar shader:\n{log}")
    return shader


def build_program() -> int:
    vertex = compile_shader(VERT_SRC, GL_VERTEX_SHADER)
    fragment = compile_shader(FRAG_SRC, GL_FRAGMENT_SHADER)
    program = glCreateProgram()
    glAttachShader(program, vertex)
    glAttachShader(program, fragment)
    glLinkProgram(program)
    ok = glGetProgramiv(program, GL_LINK_STATUS)
    if not ok:
        log = glGetProgramInfoLog(program).decode("utf-8", errors="replace")
        raise RuntimeError(f"Erro ao linkar programa GLSL:\n{log}")
    return program


def uniform(name: str) -> int:
    assert STATE.shader_program is not None
    return glGetUniformLocation(STATE.shader_program, name)


def draw_fullscreen_quad() -> None:
    glBegin(GL_QUADS)
    glVertex2f(-1.0, -1.0)
    glVertex2f( 1.0, -1.0)
    glVertex2f( 1.0,  1.0)
    glVertex2f(-1.0,  1.0)
    glEnd()


def draw_text(x: int, y: int, text: str) -> None:
    glRasterPos2f(float(x), float(y))
    for ch in text:
        glutBitmapCharacter(GLUT_BITMAP_8_BY_13, ord(ch))


def draw_hud() -> None:
    glUseProgram(0)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    glOrtho(0, STATE.width, 0, STATE.height, -1, 1)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    glDisable(GL_DEPTH_TEST)
    glColor3f(0.92, 0.92, 0.92)

    line1 = (
        f"Enhanced Sphere Tracing | omega={STATE.omega:.2f} | "
        f"compare={'ON' if STATE.compare else 'OFF'} | "
        f"heatmap={'ON' if STATE.heatmap else 'OFF'} | "
        f"screen={'ON' if STATE.use_screen_metric else 'OFF'} | "
        f"fixed={'ON' if STATE.use_fixed_point else 'OFF'} | "
        f"dyn-eps={'ON' if STATE.use_dynamic_epsilon else 'OFF'} | "
        f"bounds={'ON' if STATE.bounds_demo else 'OFF'}"
    )
    draw_text(12, STATE.height - 22, line1)

    if STATE.compare:
        draw_text(18, STATE.height - 45, "ESQUERDA: Sphere Tracing classico")
        draw_text(STATE.width // 2 + 18, STATE.height - 45, "DIREITA: Enhanced Sphere Tracing")

    glColor3f(0.75, 0.75, 0.75)
    draw_text(12, 18, "C/R compare | H heatmap | M screen metric | F fixed-point | E dynamic epsilon | B bounds demo | +/- omega | ESC sair")

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


def display() -> None:
    assert STATE.shader_program is not None
    glViewport(0, 0, STATE.width, STATE.height)
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glUseProgram(STATE.shader_program)

    elapsed = time.time() - STATE.start_time
    glUniform1f(uniform("u_time"), elapsed)
    glUniform2f(uniform("u_resolution"), float(STATE.width), float(STATE.height))
    glUniform3f(uniform("u_light"), STATE.light_x, STATE.light_y, STATE.light_z)
    glUniform1f(uniform("u_omega"), STATE.omega)
    glUniform1i(uniform("u_compare"), int(STATE.compare))
    glUniform1i(uniform("u_heatmap"), int(STATE.heatmap))
    glUniform1i(uniform("u_use_screen_metric"), int(STATE.use_screen_metric))
    glUniform1i(uniform("u_use_fixed_point"), int(STATE.use_fixed_point))
    glUniform1i(uniform("u_use_dynamic_epsilon"), int(STATE.use_dynamic_epsilon))
    glUniform1i(uniform("u_bounds_demo"), int(STATE.bounds_demo))

    draw_fullscreen_quad()
    draw_hud()
    glutSwapBuffers()


def reshape(width: int, height: int) -> None:
    STATE.width = max(1, width)
    STATE.height = max(1, height)
    glViewport(0, 0, STATE.width, STATE.height)


def keyboard(key: bytes, _x: int, _y: int) -> None:
    k = key.decode("utf-8", errors="ignore").lower()

    if key == b"\x1b":
        sys.exit(0)
    if k in {"c", "r"}:
        STATE.compare = not STATE.compare
    elif k == "h":
        STATE.heatmap = not STATE.heatmap
    elif k == "m":
        STATE.use_screen_metric = not STATE.use_screen_metric
    elif k == "f":
        STATE.use_fixed_point = not STATE.use_fixed_point
    elif k == "e":
        STATE.use_dynamic_epsilon = not STATE.use_dynamic_epsilon
    elif k == "b":
        STATE.bounds_demo = not STATE.bounds_demo
    elif k in {"+", "="}:
        STATE.omega = min(1.95, STATE.omega + 0.05)
    elif k in {"-", "_"}:
        STATE.omega = max(1.00, STATE.omega - 0.05)
    elif k == "w":
        STATE.light_y += 0.25
    elif k == "s":
        STATE.light_y -= 0.25
    elif k == "a":
        STATE.light_x -= 0.25
    elif k == "d":
        STATE.light_x += 0.25

    glutPostRedisplay()


def special(key: int, _x: int, _y: int) -> None:
    if key == GLUT_KEY_LEFT:
        STATE.light_x -= 0.25
    elif key == GLUT_KEY_RIGHT:
        STATE.light_x += 0.25
    elif key == GLUT_KEY_UP:
        STATE.light_z -= 0.25
    elif key == GLUT_KEY_DOWN:
        STATE.light_z += 0.25
    glutPostRedisplay()


def idle() -> None:
    glutPostRedisplay()


def main() -> None:
    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGBA | GLUT_DEPTH)
    glutInitWindowSize(STATE.width, STATE.height)
    glutCreateWindow(b"Enhanced Sphere Tracing - Miruna Onofrei e Diego Silva")

    glClearColor(0.02, 0.025, 0.04, 1.0)
    STATE.start_time = time.time()
    STATE.shader_program = build_program()

    glutDisplayFunc(display)
    glutReshapeFunc(reshape)
    glutKeyboardFunc(keyboard)
    glutSpecialFunc(special)
    glutIdleFunc(idle)

    print(__doc__)
    glutMainLoop()


if __name__ == "__main__":
    main()
