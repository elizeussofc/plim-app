# -*- coding: utf-8 -*-
"""Boneco v2, etapa 9: outra roupa no mesmo boneco (corpo novo na cabeça que já existe).

    python 09_enxerto.py <05_cabelos.blend do boneco> <textura2 do boneco> <pasta da roupa> <saida.blend>
                         [--margem 0.006] [--faixa 0.025] [--inclina <b>]

Cada roupa é um corpo inteiro gerado por IA (com a cabeça dele). Se cada roupa viesse com a sua
cabeça, o rosto e o encaixe dos cabelos mudariam um pouco a cada troca. Aqui a cabeça é sempre a
do boneco: o corpo novo é cortado no pescoço e costurado nela.

<pasta da roupa> já passou pelas etapas 1 a 3 (01_medidas.json, textura2/prova_padrao.blend,
textura2/corpo_mapa.png, textura2/corpo_pos.npy). O que esta etapa faz:

  1. acha, no boneco, a borda da pele do pescoço (onde começa o capuz);
  2. põe a cabeça do corpo novo em cima da cabeça do boneco: a escala e o deslocamento (só para
     os lados e para a frente; os pés não saem do chão) saem do casamento ponto a ponto das duas
     cabeças. As cabeças geradas não são iguais (ficam a uns 6 mm uma da outra), por isso a
     cabeça do boneco é a que fica;
  3. escolhe o plano do corte. Ele fica --margem acima da borda da pele em todas as direções e
     pode inclinar (mais baixo na frente, mais alto na nuca). Cada inclinação é testada de verdade
     nos dois modelos, com o corpo novo andando para os lados até o contorno dele ficar centrado
     no do boneco; ganha a que dá um contorno só em cada um e a menor diferença entre os dois.
     --inclina fixa a inclinação à mão. No masculino o capuz encosta no queixo dos lados, então
     ali o contorno do boneco é mais largo que um pescoço: a diferença vira a parte de baixo do
     queixo. Atrás, a gola das roupas novas sobe até a altura do corte: ela fica encostada na nuca;
  4. corta os dois no plano: do boneco fica a cabeça, do corpo novo fica o resto;
  5. leva o contorno do corte novo para cima do contorno do boneco (a diferença some em --faixa
     metros pescoço abaixo), iguala os pontos dos dois contornos e costura;
  6. no esqueleto do boneco, os ossos do corpo vão para o lugar das juntas do corpo novo; os do
     pescoço e da cabeça ficam, porque cabelo, rosto e chapéus são presos e medidos por eles;
  7. no mapa do corpo novo, a sombra da pele perto da emenda acompanha a da cabeça.

O corpo sai com dois materiais: 'cabeca' (mapa do boneco) e 'corpo' (mapa da roupa). Saídas em
<pasta da roupa>/textura2: corpo_mapa_enxerto.png (o que vai para o app) e prova_enxerto.png.
"""
import bisect
import json
import math
import os
import sys

import bpy
import bmesh  # precisa vir depois do bpy (no bpy instalado pelo pip)
import numpy as np
from mathutils import Matrix, Vector, kdtree
from PIL import Image

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]


def opc(nome, padrao):
    if nome in args:
        i = args.index(nome)
        v = float(args[i + 1])
        del args[i:i + 2]
        return v
    return padrao


MARGEM, FAIXA, INCLINA = opc('--margem', 0.006), opc('--faixa', 0.025), opc('--inclina', -1.0)
velho, tex_velha, pasta, saida = args[:4]
tex_nova = os.path.join(pasta, 'textura2')
CABECA = ('neck', 'Head', 'head_end', 'headfront')       # ossos que não saem do lugar
RAIO = 0.17                                               # o pescoço e o queixo cabem neste raio em volta do eixo

bpy.ops.wm.open_mainfile(filepath=velho)
sc = bpy.context.scene
corpo = bpy.data.objects['corpo']
esq = bpy.data.objects['esqueleto']
for o in sc.objects:
    o.hide_set(False)
    o.hide_viewport = False


def osso(e, nome):
    return e.matrix_world @ e.data.bones[nome].head_local


def amostra(mapa, uv):
    """(sombra de 0 a 1, região) do mapa no ponto uv."""
    n = mapa.shape[0]
    x = min(max(int(uv[0] * n), 0), n - 1)
    y = min(max(int((1 - uv[1]) * n), 0), n - 1)
    return mapa[y, x, 0] / 255.0, int(round(mapa[y, x, 1] / 36.0))


def regiao_da_face(f, uvl, mapa):
    u = Vector((0.0, 0.0))
    for l in f.loops:
        u += l[uvl].uv
    return amostra(mapa, u / len(f.loops))[1]


def encher(bm, inicio, vale):
    """Faces ligadas a `inicio`, andando só pelas que passam em `vale`."""
    vistos = {inicio.index}
    pilha = [inicio]
    while pilha:
        f = pilha.pop()
        for e in f.edges:
            for g in e.link_faces:
                if g.index not in vistos and vale(g):
                    vistos.add(g.index)
                    pilha.append(g)
    return vistos


def face_do_topo(bm):
    return max(bm.verts, key=lambda v: v.co.z).link_faces[0]


def meio_da_cabeca(pts):
    """Meio da cabeça em x (entre as orelhas) e em y (entre a testa e a nuca)."""
    return Vector(((min(p.x for p in pts) + max(p.x for p in pts)) / 2, (min(p.y for p in pts) + max(p.y for p in pts)) / 2, 0.0))


mapa_v = np.array(Image.open(os.path.join(tex_velha, 'corpo_mapa.png')).convert('RGB'))
mapa_n = np.array(Image.open(os.path.join(tex_nova, 'corpo_mapa.png')).convert('RGB'))

# ───────── 1) a borda da pele do pescoço, no boneco ─────────
bv = bmesh.new()
bv.from_mesh(corpo.data)
bv.transform(corpo.matrix_world)
bv.faces.ensure_lookup_table()
uv_v = bv.loops.layers.uv.active
pele_v = {f.index for f in bv.faces if regiao_da_face(f, uv_v, mapa_v) == 1}
pele_cabeca = encher(bv, face_do_topo(bv), lambda g: g.index in pele_v)
z_pesc, z_cab = osso(esq, 'neck').z, osso(esq, 'Head').z
eixo = (osso(esq, 'neck') + osso(esq, 'Head')) / 2
N_FATIAS = 72
fundo = [None] * N_FATIAS                                 # por direção, o ponto mais baixo da borda da pele
for i in pele_cabeca:
    for e in bv.faces[i].edges:
        if sum(1 for g in e.link_faces if g.index in pele_cabeca) != 1:
            continue
        pa, pb = e.verts[0].co, e.verts[1].co
        for p in (pa, (pa + pb) / 2, pb):
            if math.hypot(p.x - eixo.x, p.y - eixo.y) > 0.13 or not (z_pesc - 0.08 < p.z < z_cab + 0.03):
                continue
            k = int((math.atan2(p.y - eixo.y, p.x - eixo.x) + math.pi) / (2 * math.pi) * N_FATIAS) % N_FATIAS
            if fundo[k] is None or p.z < fundo[k].z:
                fundo[k] = p.copy()
borda = [p for p in fundo if p is not None]
if len(borda) < N_FATIAS * 0.6:
    raise SystemExit(f'Borda da pele do pescoço incompleta: {len(borda)} de {N_FATIAS} direções.')
print(f'borda da pele do pescoço: de z={min(p.z for p in borda):.3f} (frente) a z={max(p.z for p in borda):.3f} | '
      f'osso do pescoço em z={z_pesc:.3f}, da cabeça em z={z_cab:.3f}')
meio_v = meio_da_cabeca([v.co for v in bv.verts if v.co.z > z_cab + 0.04])

# ───────── 2) o corpo novo, no lugar ─────────
with bpy.data.libraries.load(os.path.join(tex_nova, 'prova_padrao.blend')) as (de, para):
    para.objects = [n for n in de.objects if n in ('corpo', 'esqueleto')]
corpo_n = next(o for o in para.objects if o.type == 'MESH')
esq_n = next(o for o in para.objects if o.type == 'ARMATURE')
for o in (corpo_n, esq_n):
    sc.collection.objects.link(o)
bpy.context.view_layer.update()
Z_CASA = max(p.z for p in borda) + 0.012                  # daqui para cima as duas cabeças são só pele
pts_v = list({v for i in pele_cabeca for v in bv.faces[i].verts if v.co.z > Z_CASA})
arv = kdtree.KDTree(len(pts_v))
for i, v in enumerate(pts_v):
    arv.insert(v.co, i)
arv.balance()
N0 = np.array([corpo_n.matrix_world @ v.co for v in corpo_n.data.vertices], np.float64)
ESC = z_cab / osso(esq_n, 'Head').z                       # primeiro palpite: osso da cabeça e meio da cabeça
d0 = meio_v - meio_da_cabeca([Vector(p) for p in N0 * ESC if p[2] > z_cab + 0.04])
desl = np.array([d0.x, d0.y, 0.0])
erro = 0.0
for _ in range(30):
    Q = N0 * ESC + desl
    quais = np.where(Q[:, 2] > Z_CASA + 0.004)[0][::2]
    perto = [arv.find(Vector(Q[i])) for i in quais]
    dist = np.array([p[2] for p in perto])
    vale = dist < max(0.004, min(0.02, 2.5 * float(np.median(dist))))
    de, para_ = N0[quais[vale]], np.array([p[0] for p in perto])[vale]
    # Escala e deslocamento em x e y. Em z o corpo não anda: os pés ficam no chão (z = 0).
    md, mp = de.mean(0), para_.mean(0)
    md[2] = mp[2] = 0.0
    ESC = float(((de - md) * (para_ - mp)).sum() / ((de - md) ** 2).sum())
    desl = mp - ESC * md
    erro = float(np.sqrt((dist[vale] ** 2).mean()))
desl = Vector(desl)
LEVA = Matrix.Translation(desl) @ Matrix.Scale(ESC, 4)    # do corpo novo como veio para o lugar final
bn = bmesh.new()
bn.from_mesh(corpo_n.data)
bn.transform(LEVA @ corpo_n.matrix_world)
bn.faces.ensure_lookup_table()
uv_n = bn.loops.layers.uv.active
print(f'corpo novo: escala {ESC:.4f} | deslocamento x {desl.x * 1000:+.1f} mm, y {desl.y * 1000:+.1f} mm, z {desl.z * 1000:+.1f} mm | '
      f'as duas cabeças ficam a {erro * 1000:.2f} mm uma da outra (média) | pés em z={min(v.co.z for v in bn.verts) * 1000:+.1f} mm')

# ───────── 3) o plano do corte ─────────
PA, PB = 0.0, 0.0                                         # z = PA + PB * (y - eixo.y); PB > 0 sobe para a nuca


def altura(x, y):
    return PA + PB * (y - eixo.y)


def lado(p):
    """Quanto o ponto está acima (+) ou abaixo (-) do corte."""
    return p.z - altura(p.x, p.y)


def cortar(bm):
    """Corta a malha no plano, só em volta do pescoço, e devolve as faces de cima (a cabeça).

    O plano inteiro pegaria ombro e peito. Para cortar só perto do eixo e com um plano
    horizontal, cada ponto desce o quanto o plano sobe no lugar dele; depois do corte, tudo volta.
    """
    for v in bm.verts:
        v.co.z -= altura(v.co.x, v.co.y) - PA
    faces = [f for f in bm.faces if all(math.hypot(v.co.x - eixo.x, v.co.y - eixo.y) < RAIO and abs(v.co.z - PA) < 0.11 for v in f.verts)]
    geom = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + faces
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=Vector((0, 0, PA)), plane_no=Vector((0, 0, 1)), clear_inner=False, clear_outer=False)
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    acima = encher(bm, face_do_topo(bm), lambda g: g.calc_center_median().z > PA)
    for v in bm.verts:
        v.co.z += altura(v.co.x, v.co.y) - PA
    return acima


def contorno(bm):
    """Os pontos do corte, em ordem, andando no sentido anti-horário visto de cima."""
    es = [e for e in bm.edges if len(e.link_faces) == 1 and all(abs(lado(v.co)) < 3e-5 for v in e.verts)]
    viz = {}
    for e in es:
        a, b = e.verts
        viz.setdefault(a, []).append(b)
        viz.setdefault(b, []).append(a)
    if not es or any(len(x) != 2 for x in viz.values()):
        raise ValueError(f'contorno aberto ({len(es)} arestas)')
    ini = es[0].verts[0]
    ordem, ant, at = [ini], None, ini
    while True:
        prox = viz[at][0] if viz[at][0] is not ant else viz[at][1]
        if prox is ini:
            break
        ordem.append(prox)
        ant, at = at, prox
    if len(ordem) != len(es):
        raise ValueError(f'mais de um contorno ({len(ordem)} de {len(es)} arestas no primeiro)')
    area = sum(a.co.x * b.co.y - b.co.x * a.co.y for a, b in zip(ordem, ordem[1:] + ordem[:1]))
    if area < 0:
        ordem.reverse()
    return ordem


class Anel:
    """Contorno fechado do corte; `u` conta os pontos (3,25 = a um quarto do caminho do ponto 3 ao 4)."""

    def __init__(self, verts):
        self.verts = verts
        self.pos = [v.co.copy() for v in verts]
        self.n = len(verts)
        self.A = np.array(self.pos, np.float64)
        self.D = np.roll(self.A, -1, 0) - self.A
        self.L2 = np.maximum((self.D ** 2).sum(1), 1e-18)

    def u_perto(self, p):
        """(u, distância) do ponto do contorno mais próximo de p."""
        p = np.array(p, np.float64)
        t = np.clip(((p - self.A) * self.D).sum(1) / self.L2, 0, 1)
        d = np.linalg.norm(self.A + t[:, None] * self.D - p, axis=1)
        i = int(d.argmin())
        return i + float(t[i]), float(d[i])

    def u_perto_varios(self, pts):
        """O mesmo para muitos pontos de uma vez (matriz m x 3)."""
        us = np.zeros(len(pts))
        for a in range(0, len(pts), 2000):
            p = pts[a:a + 2000, None, :]
            t = np.clip(((p - self.A) * self.D).sum(2) / self.L2, 0, 1)
            d = np.linalg.norm(self.A + t[..., None] * self.D - p, axis=2)
            i = d.argmin(1)
            us[a:a + 2000] = i + t[np.arange(len(i)), i]
        return us

    def em(self, u, lista=None):
        lista = self.pos if lista is None else lista
        i = int(math.floor(u)) % self.n
        t = u - math.floor(u)
        return lista[i] * (1 - t) + lista[(i + 1) % self.n] * t

    def perimetro(self):
        return float(np.sqrt(self.L2).sum())


def pedacos_soltos(bm):
    """Pedaços pequenos encostados no corte e soltos do resto (a pontinha do queixo que passa do plano)."""
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    vistos, tirar = set(), []
    for f in bm.faces:
        if f.index in vistos or not any(abs(lado(v.co)) < 3e-5 for v in f.verts):
            continue
        pedaco = encher(bm, f, lambda g: True)
        vistos |= pedaco
        if len(pedaco) < 400:
            tirar += [bm.faces[i] for i in pedaco]
    return tirar


def cortar_velho(bm):
    """Deixa só a cabeça do boneco e devolve o contorno do corte."""
    cab = cortar(bm)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in cab], context='FACES')
    return contorno(bm)


def cortar_novo(bm):
    """Tira a cabeça do corpo novo e devolve o contorno do corte."""
    cab = cortar(bm)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index in cab], context='FACES')
    soltos = pedacos_soltos(bm)
    if soltos:
        bmesh.ops.delete(bm, geom=soltos, context='FACES')
    return contorno(bm)


def meio_do_contorno(pts):
    """Centro da área do contorno, visto de cima."""
    area = cx = cy = 0.0
    for a, b in zip(pts, pts[1:] + pts[:1]):
        w = a.x * b.y - b.x * a.y
        area += w
        cx += (a.x + b.x) * w
        cy += (a.y + b.y) * w
    return Vector((cx / (3 * area), cy / (3 * area), 0.0))


def na_ordem(A, verts):
    """Põe o contorno novo no mesmo sentido e começo do contorno A do boneco.

    Devolve (pontos, u de cada um em A, quantos estavam fora de ordem). O sentido não sai da
    área vista de cima: com o plano inclinado passando debaixo do queixo, o contorno pode
    dobrar sobre si mesmo nessa vista. Vale o sentido em que os pontos seguem a ordem de A.
    """
    melhor_ = None
    for lista in (verts, verts[::-1]):
        us = [A.u_perto(v.co)[0] for v in lista]
        k0 = min(range(len(us)), key=us.__getitem__)
        lista, us = lista[k0:] + lista[:k0], us[k0:] + us[:k0]
        fora = 0
        for j in range(1, len(us)):
            if us[j] <= us[j - 1]:
                us[j] = min(us[j - 1] + 1e-4, A.n - 1e-6)
                fora += 1
        if melhor_ is None or fora < melhor_[2]:
            melhor_ = (lista, us, fora)
    return melhor_


def ensaio(b):
    """Corta cópias dos dois modelos com a inclinação b e diz o que deu."""
    global PA, PB
    PB = b
    PA = max(p.z + MARGEM - b * (p.y - eixo.y) for p in borda)
    r = {'b': b, 'a': PA, 'ok': False, 'anda': [0.0, 0.0]}
    cv = bv.copy()
    try:
        A = Anel(cortar_velho(cv))
        uvl = cv.loops.layers.uv.active
        r['volta_v'] = A.perimetro()
        r['roupa_v'] = sum(1 for f in cv.faces if regiao_da_face(f, uvl, mapa_v) != 1)
        meio_a = meio_do_contorno(A.pos)
        anda = Vector((0.0, 0.0, 0.0))
        for vez in range(3):                              # o corpo novo anda até o contorno dele ficar centrado no do boneco
            cn = bn.copy()
            cn.transform(Matrix.Translation(anda))
            try:
                an = cortar_novo(cn)
                B = Anel(an)
                if vez < 2:
                    anda += meio_a - meio_do_contorno(B.pos)
                else:
                    uvl = cn.loops.layers.uv.active
                    r['volta_n'] = B.perimetro()
                    r['roupa_n'] = sum(1 for v in an for f in v.link_faces if regiao_da_face(f, uvl, mapa_n) != 1) / max(1, sum(len(v.link_faces) for v in an))
                    dif = [A.u_perto(q)[1] for q in B.pos]
                    r['dif'] = float(np.mean(dif))
                    r['dif_max'] = max(dif)
                    r['anda'] = [anda.x, anda.y]
                    r['fora'] = na_ordem(A, an)[2] / len(an)
            finally:
                cn.free()
        r['ok'] = r['roupa_v'] <= 4 and 0.75 < r['volta_n'] / r['volta_v'] < 1.35 and r['dif_max'] < 0.03 and r['fora'] < 0.08
    except ValueError as erro:
        r['erro'] = str(erro)
    cv.free()
    return r


ensaios = [ensaio(b) for b in ([INCLINA] if INCLINA >= 0 else [0.0, 0.1, 0.2, 0.3, 0.4])]
for r in ensaios:
    if 'erro' in r:
        print(f"  inclinação {r['b']:.1f} (z={r['a']:.3f} no eixo): {r['erro']}")
    else:
        print(f"  inclinação {r['b']:.1f} (z={r['a']:.3f} no eixo): volta {r['volta_v'] * 100:.1f} cm no boneco e {r['volta_n'] * 100:.1f} cm no corpo novo | "
              f"diferença média {r['dif'] * 1000:.1f} mm, maior {r['dif_max'] * 1000:.1f} mm | corpo anda x {r['anda'][0] * 1000:+.1f}, y {r['anda'][1] * 1000:+.1f} mm | "
              f"roupa: {r['roupa_v']} faces na cabeça, {r['roupa_n'] * 100:.0f}% do corte novo | {r['fora'] * 100:.0f}% fora de ordem{'' if r['ok'] else '  (não serve)'}")
bons = [r for r in ensaios if r['ok']]
if not bons:
    raise SystemExit('Nenhuma inclinação deu um corte limpo nos dois modelos.')
# A nota junta a diferença entre os contornos e quanto do corte novo passa por tecido (corte só em pele é melhor).
melhor = min(bons, key=lambda r: r['dif_max'] + r['dif'] + 0.03 * r['roupa_n'])
PA, PB = melhor['a'], melhor['b']
anda_ = Vector((melhor['anda'][0], melhor['anda'][1], 0.0))
bn.transform(Matrix.Translation(anda_))
desl = desl + anda_
LEVA = Matrix.Translation(desl) @ Matrix.Scale(ESC, 4)
print(f'plano escolhido: z = {PA:.4f} + {PB:.1f} * (y - {eixo.y:.3f}), inclinação de {math.degrees(math.atan(PB)):.0f}°')

# ───────── 4) os cortes ─────────
AV = Anel(cortar_velho(bv))
centro = sum(AV.pos, Vector()) / AV.n
anel_n = cortar_novo(bn)
anel_n, us, fora_de_ordem = na_ordem(AV, anel_n)
AN = Anel(anel_n)
print(f'cabeça do boneco: {len(bv.faces)} faces, contorno com {AV.n} pontos | corpo novo: {len(bn.faces)} faces, contorno com {AN.n} pontos '
      f'({fora_de_ordem} fora de ordem, acertados)')

# ───────── 5) contorno novo em cima do contorno do boneco ─────────
dl_v = bv.verts.layers.deform.verify()
dl_n = bn.verts.layers.deform.verify()
nome_v = {g.index: g.name for g in corpo.vertex_groups}
idx_n = {g.name: g.index for g in corpo_n.vertex_groups}
pesos_anel = [{nome_v[g]: w for g, w in v[dl_v].items() if w > 0} for v in AV.verts]


def pesos_em(u):
    i = int(math.floor(u)) % AV.n
    t = u - math.floor(u)
    a, b = pesos_anel[i], pesos_anel[(i + 1) % AV.n]
    return {n: a.get(n, 0.0) * (1 - t) + b.get(n, 0.0) * t for n in set(a) | set(b)}


def por_pesos(v, alvo, quanto):
    """Mistura os pesos do ponto com `alvo` (por nome de osso); quanto = 1 troca tudo."""
    atual = {g: w for g, w in v[dl_n].items()}
    novo = {g: w * (1 - quanto) for g, w in atual.items()}
    for n, w in alvo.items():
        if n in idx_n:
            novo[idx_n[n]] = novo.get(idx_n[n], 0.0) + w * quanto
    total = sum(novo.values()) or 1.0
    v[dl_n].clear()
    for g, w in novo.items():
        if w > 1e-5:
            v[dl_n][g] = w / total


def suave(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


no_anel = set(anel_n)
faixa, fila = set(anel_n), list(anel_n)
while fila:
    v = fila.pop()
    for e in v.link_edges:
        w = e.other_vert(v)
        if w not in faixa and 0 <= -lado(w.co) < FAIXA and math.hypot(w.co.x - centro.x, w.co.y - centro.y) < RAIO:
            faixa.add(w)
            fila.append(w)
u_novo, anda = {}, []
for v, u in zip(anel_n, us):
    if abs(u - round(u)) < 1e-3:                          # caiu em cima de um ponto do boneco
        u = float(round(u))
    u_novo[v] = u
    anda.append(AV.em(u) - v.co)
for v in faixa - no_anel:                                 # cada ponto da faixa acompanha o ponto do contorno mais perto dele
    un = AN.u_perto(v.co)[0]
    q = suave(1 + lado(v.co) / FAIXA)
    leva = AN.em(un, anda)
    por_pesos(v, pesos_em(AV.u_perto(AN.em(un) + leva)[0]), q)
    v.co += leva * q
for v in anel_n:
    v.co = AV.em(u_novo[v])
    por_pesos(v, pesos_em(u_novo[v]), 1.0)
print(f'faixa de ajuste: {len(faixa)} pontos do corpo novo, até {FAIXA * 100:.1f} cm abaixo do corte | o contorno novo andou em média '
      f'{np.mean([a.length for a in anda]) * 1000:.1f} mm (o ponto que mais andou, {max(a.length for a in anda) * 1000:.1f} mm)')


def dividir(aresta, de, ate, frac, lugar):
    """Põe um ponto na aresta (de → ate), a `frac` do caminho, e devolve (ponto novo, o resto da aresta até `ate`)."""
    _e, novo = bmesh.utils.edge_split(aresta, de, frac)
    novo.co = lugar
    resto = next(e for e in novo.link_edges if e.other_vert(novo) is ate)
    return novo, resto


def aresta_entre(a, b):
    return next(e for e in a.link_edges if e.other_vert(a) is b)


# Os dois contornos passam a ter os mesmos pontos: cada um ganha os pontos do outro.
criados_n = 0
for j, a in enumerate(anel_n):
    b = anel_n[(j + 1) % len(anel_n)]
    ua, ub = u_novo[a], u_novo[b]
    if j == len(anel_n) - 1:
        ub += AV.n
    if ub <= ua + 1e-9:
        continue
    meio = [m for m in range(int(math.floor(ua)) + 1, int(math.ceil(ub))) if ua + 1e-6 < m < ub - 1e-6]
    e, de, u_de = aresta_entre(a, b), a, ua
    for m in meio:
        novo, e = dividir(e, de, b, (m - u_de) / (ub - u_de), AV.pos[m % AV.n].copy())
        por_pesos(novo, pesos_anel[m % AV.n], 1.0)
        de, u_de = novo, m
        criados_n += 1
criados_v = 0
por_trecho = {}
for v, u in u_novo.items():
    if abs(u - round(u)) > 1e-6:
        por_trecho.setdefault(int(math.floor(u)) % AV.n, []).append(u % AV.n)
for i, us_ in por_trecho.items():
    a, b = AV.verts[i], AV.verts[(i + 1) % AV.n]
    e, de, t_de = aresta_entre(a, b), a, 0.0
    for u in sorted(set(us_)):
        t = u - i
        novo, e = dividir(e, de, b, (t - t_de) / (1 - t_de), AV.em(u))
        de, t_de = novo, t
        criados_v += 1
print(f'pontos acrescentados para igualar os contornos: {criados_n} no corpo novo, {criados_v} na cabeça')
for bm in (bv, bn):
    perto = [f for f in bm.faces if len(f.verts) > 3 and any(abs(lado(v.co)) < 3e-5 for v in f.verts)]
    bmesh.ops.triangulate(bm, faces=perto, quad_method='BEAUTY', ngon_method='BEAUTY')

# ───────── costura ─────────
sombra_anel = [amostra(mapa_v, v.link_loops[0][uv_v].uv)[0] for v in AV.verts]
bv.to_mesh(corpo.data)
bn.to_mesh(corpo_n.data)
bv.free()
bn.free()
corpo_n.matrix_world = Matrix.Identity(4)
corpo.data.materials[0].name = 'cabeca'
corpo_n.data.materials[0].name = 'corpo'
bpy.ops.object.select_all(action='DESELECT')
corpo_n.select_set(True)
corpo.select_set(True)
bpy.context.view_layer.objects.active = corpo
bpy.ops.object.join()
antes = len(corpo.data.vertices)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.remove_doubles(threshold=0.00001)
bpy.ops.object.mode_set(mode='OBJECT')
me = corpo.data
if 'custom_normal' in me.attributes:
    me.attributes.remove(me.attributes['custom_normal'])
for p in me.polygons:
    p.use_smooth = True
conf = bmesh.new()
conf.from_mesh(me)
abertas = [e for e in conf.edges if len(e.link_faces) == 1 and all(abs(lado(v.co)) < 1e-3 for v in e.verts)]
conf.free()
print(f'costura: {antes - len(me.vertices)} pontos unidos | arestas abertas na emenda: {len(abertas)} | '
      f'corpo com {len(me.vertices)} pontos e {len(me.polygons)} faces, materiais {[m.name for m in me.materials]}')
if abertas:
    raise SystemExit('A emenda não fechou.')

# ───────── 6) esqueleto: juntas do corpo novo, cabeça no lugar ─────────
juntas = {b.name: (LEVA @ b.head_local, LEVA @ b.tail_local, b.matrix_local.to_3x3() @ Vector((0, 0, 1))) for b in esq_n.data.bones}
bpy.ops.object.select_all(action='DESELECT')
esq.select_set(True)
bpy.context.view_layer.objects.active = esq
bpy.ops.object.mode_set(mode='EDIT')
ebs = esq.data.edit_bones
guarda = {n: (ebs[n].head.copy(), ebs[n].tail.copy(), ebs[n].roll) for n in CABECA if n in ebs}
maior = 0.0
for eb in ebs:
    eb.use_connect = False
for eb in ebs:
    if eb.name in guarda or eb.name not in juntas:
        continue
    h, t, z = juntas[eb.name]
    maior = max(maior, (eb.head - h).length)
    eb.head, eb.tail = h, t
    eb.align_roll(z)
for n, (h, t, r) in guarda.items():
    ebs[n].head, ebs[n].tail, ebs[n].roll = h, t, r
bpy.ops.object.mode_set(mode='OBJECT')
bpy.data.objects.remove(esq_n, do_unlink=True)
print(f'esqueleto: {len(juntas) - len(guarda)} ossos do corpo no lugar das juntas novas (a maior mudança foi de {maior * 100:.1f} cm); pescoço e cabeça ficaram')

# ───────── 7) sombra da pele perto da emenda ─────────
P = np.load(os.path.join(tex_nova, 'corpo_pos.npy')).astype(np.float64) * ESC + np.array(desl)
prof = PA + PB * (P[..., 1] - eixo.y) - P[..., 2]         # quanto cada ponto do mapa está abaixo do corte
raio = np.hypot(P[..., 0] - centro.x, P[..., 1] - centro.y)
reg_n = np.round(mapa_n[..., 1] / 36.0).astype(np.uint8)
alvo = (prof > -0.004) & (prof < FAIXA) & (raio < RAIO) & (reg_n == 1) & (np.abs(P - np.array(desl)).sum(-1) > 1e-6)
ys, xs = np.where(alvo)
sombra_n = mapa_n[..., 0].astype(np.float32) / 255
junto = alvo & (prof < 0.004)
antes_s = float(sombra_n[junto].mean()) if junto.any() else 0.0
us_mapa = AV.u_perto_varios(P[ys, xs])
for y, x, u in zip(ys, xs, us_mapa):
    q = suave(1 - max(0.0, prof[y, x]) / FAIXA)
    sombra_n[y, x] = sombra_n[y, x] * (1 - q) + AV.em(float(u), sombra_anel) * q
print(f'sombra na emenda: cabeça {np.mean(sombra_anel):.3f} (de {min(sombra_anel):.3f} a {max(sombra_anel):.3f}) | '
      f'corpo novo antes {antes_s:.3f} | {len(ys)} pontos do mapa acertados')
mapa_e = mapa_n.copy()
mapa_e[..., 0] = np.clip(sombra_n * 255, 0, 255).astype(np.uint8)
Image.fromarray(mapa_e, 'RGB').save(os.path.join(tex_nova, 'corpo_mapa_enxerto.png'), optimize=True)
tab = np.zeros((7, 3), np.float32)
for k, h in {1: 'C98A5E', 2: '7C3AED', 3: 'F97316', 4: '3A4250', 5: 'F4F4F5', 6: 'F97316'}.items():
    tab[k] = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
prova = os.path.join(tex_nova, 'prova_enxerto.png')
Image.fromarray((tab[np.minimum(reg_n, 6)] * sombra_n[..., None]).astype(np.uint8), 'RGB').save(prova)
mat = next(m for m in me.materials if m.name == 'corpo')
no = next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE')
no.image = bpy.data.images.load(prova)

json.dump({'plano': {'a': PA, 'b': PB, 'y': eixo.y}, 'escala': ESC, 'deslocamento': list(desl), 'contorno_cm': AV.perimetro() * 100,
           'andou_mm': {'media': float(np.mean([a.length for a in anda])) * 1000, 'maior': max(a.length for a in anda) * 1000}, 'cabecas_mm': erro * 1000, 'ensaios': ensaios},
          open(os.path.join(pasta, 'enxerto.json'), 'w', encoding='utf-8'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=saida)
print('salvo:', saida)
