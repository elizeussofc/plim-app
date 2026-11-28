# -*- coding: utf-8 -*-
"""Boneco v2, etapa 6: guarda-roupa, óculos e fone, reaproveitados do boneco antigo.

    python 06_roupas.py <entrada.blend> <plim_avatar.glb antigo> <06_roupas.blend> --estilo m|f

A entrada é o boneco com rosto e com todos os cabelos dele (um ou vários hair__<nome>__cabeca).
As peças foram modeladas para a cabeça grande e achatada do boneco antigo. Aqui cada uma é
levada para o boneco novo por medida: o crânio, o cabelo, o pescoço, as costas, os olhos e as
orelhas do boneco novo são medidos por raio, e cada grupo de peças tem a sua conta de encaixe.

  Uma vez por boneco (não dependem do cabelo):
    hat__bone / gorro                   assentam no crânio; o alto do cabelo some debaixo deles
    neck__cachecol / gravata / medalha  no pescoço e no peito
    back__mochila / capa                nas costas (as alças da mochila são refeitas aqui)
    acc__oculos                         nos olhos e nas orelhas

  Uma vez por cabelo (ficam por cima dele). O nome leva o cabelo: hat__coroa__<cabelo>__...
    hat__coroa / festa / laco / orelhas, acc__fone

Cada cabelo é dividido em dois: hair__<nome> (o que sobra com boné ou gorro) e hairtop__<nome>
(o que eles cobrem). AJUSTE guarda acertos à mão, feitos olhando o render de cada peça.
"""
import math
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
entrada, antigo, saida = args[0], args[1], args[2]
ESTILO = args[args.index('--estilo') + 1] if '--estilo' in args else 'm'
PADRAO = 'curto' if ESTILO == 'm' else 'coque'
TEM_COQUE = {'coque'}                                  # cabelos com um volume alto no topo: tiara e fone passam na frente dele

# Acertos à mão: {'peça' ou 'peça@cabelo': (sobe, vai para trás, escala extra)}
AJUSTE = {}

bpy.ops.wm.open_mainfile(filepath=entrada)
sc = bpy.context.scene
corpo = bpy.data.objects['corpo']
esq = bpy.data.objects['esqueleto']
cabelos = sorted((o for o in sc.objects if o.name.startswith('hair__')), key=lambda o: (o.name.split('__')[1] != PADRAO, o.name))

for o in [o for o in sc.objects if o.name.split('__')[0] in ('hat', 'neck', 'back', 'acc', 'hairtop')]:
    bpy.data.objects.remove(o, do_unlink=True)


def arvore(objs):
    bm = bmesh.new()
    for o in objs:
        t = bmesh.new()
        t.from_mesh(o.data)
        t.transform(o.matrix_world)
        me = bpy.data.meshes.new('_tmp')
        t.to_mesh(me)
        t.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    return bm, BVHTree.FromBMesh(bm)


_bm_pele, PELE = arvore([corpo])


def bate(arv, origem, direcao):
    loc, _n, _i, _d = arv.ray_cast(Vector(origem), Vector(direcao))
    return loc


def osso(nome):
    return esq.matrix_world @ esq.data.bones[nome].head_local


# ───────── medidas do boneco novo (sem cabelo) ─────────
TOPO = max((corpo.matrix_world @ v.co).z for v in corpo.data.vertices)
Z_ABA = TOPO - 0.07                                     # onde a aba do boné encosta na testa
FRENTE_ABA, TRAS_ABA = bate(PELE, (0, -1, Z_ABA), (0, 1, 0)).y, bate(PELE, (0, 1, Z_ABA), (0, -1, 0)).y
YC = (FRENTE_ABA + TRAS_ABA) / 2
LARG_ABA = bate(PELE, (1, YC, Z_ABA), (-1, 0, 0)).x
Z_ORELHA = osso('Head').z + 0.085
ORELHA = bate(PELE, (1, 0.02, Z_ORELHA), (-1, 0, 0))
PESCOCO = osso('neck') + Vector((0, 0, 0.035))
print(f'medidas: topo {TOPO:.3f} | aba z={Z_ABA:.3f} largura {LARG_ABA:.3f} frente {FRENTE_ABA:.3f} tras {TRAS_ABA:.3f} | '
      f'orelha x={ORELHA.x:.3f} z={Z_ORELHA:.3f} | pescoço {[round(v, 3) for v in PESCOCO]}')

# ───────── peças do boneco antigo, guardadas como moldes ─────────
antes = set(sc.objects)
bpy.ops.import_scene.gltf(filepath=antigo)
MOLDES = {}
for o in [o for o in sc.objects if o not in antes]:
    if o.type == 'MESH' and o.name.split('__')[0] in ('hat', 'neck', 'back', 'acc'):
        o.data.transform(o.matrix_world)
        MOLDES[o.name] = o
for o in [o for o in sc.objects if o not in antes and o.name not in MOLDES]:
    if o.type == 'MESH':
        bpy.data.objects.remove(o, do_unlink=True)
for nome, o in MOLDES.items():
    o.parent = None
    o.matrix_world = Matrix.Identity(4)
    o.name = '_molde_' + nome
for o in [o for o in sc.objects if o not in antes and o not in MOLDES.values()]:
    bpy.data.objects.remove(o, do_unlink=True)


def levar(item, conta, cabelo=None, so=None):
    """Copia as partes de uma peça (ex.: hat__bone__*) e aplica a conta de encaixe. Com `cabelo`, o nome leva o cabelo."""
    peca = item.split('__')[1]
    sobe, tras, esc = AJUSTE.get(f'{peca}@{cabelo}', AJUSTE.get(peca, (0.0, 0.0, 1.0)))
    moldes = [(n, o) for n, o in MOLDES.items() if n.startswith(item + '__') and (so is None or so(n))]
    if not moldes:
        print('PEÇA NÃO ENCONTRADA:', item)
        return []
    partes = []
    for nome, m in moldes:
        o = m.copy()
        o.data = m.data.copy()
        sc.collection.objects.link(o)
        slot, _p, resto = nome.split('__', 2)
        o.name = f'{slot}__{peca}__{cabelo}__{resto}' if cabelo else nome
        o.data.name = o.name
        partes.append(o)
    pts = [conta(v.co.copy()) for o in partes for v in o.data.vertices]
    centro = sum(pts, Vector()) / len(pts)
    for o in partes:
        for v in o.data.vertices:
            p = conta(v.co.copy())
            v.co = centro + (p - centro) * esc + Vector((0, tras, sobe))
        if 'custom_normal' in o.data.attributes:
            o.data.attributes.remove(o.data.attributes['custom_normal'])
        o.data.update()
    return partes


def encostar(partes, arv, folga=0.002):
    """Empurra a peça para a frente até o fundo dela encostar na superfície (peito, pescoço)."""
    pts = [v.co for o in partes for v in o.data.vertices]
    if not pts:
        return
    cx = sum(p.x for p in pts) / len(pts)
    cz = sum(p.z for p in pts) / len(pts)
    sup = bate(arv, (cx, -1, cz), (0, 1, 0))
    if sup is None:
        return
    d = (sup.y - folga) - max(p.y for p in pts)
    for o in partes:
        for v in o.data.vertices:
            v.co.y += d
        o.data.update()


def prender(partes, nome_osso):
    for o in partes:
        mundo = o.matrix_world.copy()
        o.parent = esq
        o.parent_type = 'BONE'
        o.parent_bone = nome_osso
        o.matrix_world = mundo
        for p in o.data.polygons:
            p.use_smooth = True


# ═════════ peças que não dependem do cabelo ═════════

# Boné e gorro assentam no crânio. No antigo: alto da cabeça em z=1,355, aba 0,11 abaixo,
# meia largura 0,282 e meia profundidade 0,267 em volta de y=0,012.
ESP = 0.010
SX, SY, SZ = (LARG_ABA + ESP) / 0.282, ((TRAS_ABA - FRENTE_ABA) / 2 + ESP) / 0.267, 0.07 / 0.11


def no_cranio(p):
    return Vector((p.x * SX, (p.y - 0.012) * SY + YC, TOPO + (p.z - 1.355) * SZ))


for item in ('hat__bone', 'hat__gorro'):
    prender(levar(item, no_cranio), 'Head')

# Pescoço. No antigo o centro do pescoço ficava em z=0,94.
S_PESCOCO = 0.54


def no_pescoco(p):
    return Vector((p.x * S_PESCOCO, p.y * S_PESCOCO + PESCOCO.y - 0.01, (p.z - 0.94) * S_PESCOCO + PESCOCO.z))


prender(levar('neck__cachecol', no_pescoco), 'Spine')
for item in ('neck__gravata', 'neck__medalha'):
    partes = levar(item, no_pescoco)
    encostar(partes, PELE)
    prender(partes, 'Spine')

# Costas.
Z_COSTAS = osso('Spine01').z
COSTAS = bate(PELE, (0, 1, Z_COSTAS - 0.06), (0, -1, 0)).y
LARG_TRONCO = bate(PELE, (0, COSTAS - 0.05, Z_COSTAS - 0.06), (1, 0, 0)).x      # de dentro para fora: de fora o raio bate no braço
CAPUZ = max(bate(PELE, (0, 1, z), (0, -1, 0)).y for z in (Z_COSTAS + 0.06, Z_COSTAS + 0.10, Z_COSTAS + 0.14, Z_COSTAS + 0.18))
print(f'costas: y={COSTAS:.3f} em z={Z_COSTAS - 0.06:.3f} | meia largura do tronco {LARG_TRONCO:.3f} | capuz até y={CAPUZ:.3f}')
MOCHILA_BAIXO, MOCHILA_ALT = Z_COSTAS - 0.19, 0.25


def na_mochila(p):
    return Vector((p.x * (LARG_TRONCO * 0.78) / 0.136, (p.y - 0.11) * 0.70 + COSTAS - 0.004, MOCHILA_BAIXO + (p.z - 0.548) * MOCHILA_ALT / 0.332))


# As alças antigas abraçavam o tronco antigo: saem do molde, e entram alças novas feitas sobre o tronco novo.
for n, o in MOLDES.items():
    if n.startswith('back__mochila__') and 'detail' in n:
        b = bmesh.new()
        b.from_mesh(o.data)
        bmesh.ops.delete(b, geom=[f for f in b.faces if f.calc_center_median().y < 0.10], context='FACES')
        b.to_mesh(o.data)
        b.free()
mochila = levar('back__mochila', na_mochila)


def alca(x0):
    """Alça: tira que sai do alto da mochila, passa por cima do ombro e desce pelo peito."""
    centro = Vector((x0, (COSTAS + bate(PELE, (x0, -1, Z_COSTAS + 0.05), (0, 1, 0)).y) / 2, Z_COSTAS + 0.02))
    linha = []
    for g in range(200, -41, -12):                       # de trás (200°) por cima (90°) até a frente embaixo (-40°)
        d = Vector((0, -math.cos(math.radians(g)), math.sin(math.radians(g))))
        p = bate(PELE, centro + d * 0.21, -d)             # o raio sai de perto do ombro: de longe ele bate na cabeça
        if p is not None:
            linha.append(p + d * 0.007)
    verts, faces, meia = [], [], 0.016
    for p in linha:
        verts += [(p.x - meia, p.y, p.z), (p.x + meia, p.y, p.z)]
    for i in range(len(linha) - 1):
        faces.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    me = bpy.data.meshes.new('alca')
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(f"back__mochila__alca_{'L' if x0 > 0 else 'R'}", me)
    sc.collection.objects.link(o)
    mod = o.modifiers.new('grossura', 'SOLIDIFY')
    mod.thickness = 0.008
    mod.offset = 1
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier='grossura')
    detalhe = next((s.material for n, pc in MOLDES.items() if n.startswith('back__mochila__') and 'detail' in n for s in pc.material_slots if s.material), None)
    if detalhe:
        o.data.materials.append(detalhe)
    return o


ombro = abs(osso('LeftArm').x)
prender(mochila + [alca(ombro * 0.68), alca(-ombro * 0.68)], 'Spine')

# Capa: o pano cai por trás do capuz; a gola e o fecho vão no pescoço.
Z_OMBRO = osso('LeftShoulder').z + 0.05
CAPA_BAIXO = osso('LeftLeg').z + 0.02


def no_pano(p):
    return Vector((p.x * (LARG_TRONCO + 0.035) / 0.316, (p.y - 0.074) * 0.75 + CAPUZ + 0.004, Z_OMBRO + (p.z - 0.898) * (Z_OMBRO - CAPA_BAIXO) / 0.65))


def na_gola(p):
    return Vector((p.x * 0.60, p.y * 0.60 + PESCOCO.y - 0.005, (p.z - 0.92) * 0.60 + PESCOCO.z + 0.005))


pano = levar('back__capa', no_pano, so=lambda n: n == 'back__capa__chest_extra')
gola = levar('back__capa', na_gola, so=lambda n: n != 'back__capa__chest_extra')
encostar([o for o in gola if 'gold' in o.name], PELE, 0.001)
prender(pano + gola, 'Spine')

# Óculos: no antigo os olhos ficavam a 0,097 do meio, em z=1,085, com a lente em y=-0,244.
iris = bpy.data.objects.get('eye__aberto__iris')
pi = [iris.matrix_world @ v.co for v in iris.data.vertices]
OLHO_X = sum(abs(p.x) for p in pi) / len(pi)
OLHO_Z = sum(p.z for p in pi) / len(pi)
LENTE_Y = min(p.y for p in pi) - 0.013
S_OCULOS = OLHO_X / 0.097
print(f'olhos: x={OLHO_X:.3f} z={OLHO_Z:.3f} | lente em y={LENTE_Y:.3f} | escala dos óculos {S_OCULOS:.3f}')
prender(levar('acc__oculos', lambda p: Vector((p.x * S_OCULOS, LENTE_Y + (p.y + 0.244) * (ORELHA.y + 0.01 - LENTE_Y) / 0.267, OLHO_Z + (p.z - 1.085) * S_OCULOS))), 'Head')


# ═════════ peças que ficam por cima do cabelo: uma cópia para cada cabelo ═════════

def vestir_cabelo(cabelo):
    nome = cabelo.name.split('__')[1]
    bm, TUDO = arvore([corpo, cabelo])
    vc = [cabelo.matrix_world @ v.co for v in cabelo.data.vertices]
    alto = [p for p in vc if p.z > Z_ORELHA] or vc        # cabelo comprido: só a parte da cabeça entra nas medidas
    larg = max(abs(p.x) for p in alto)
    frente = min(p.y for p in alto)
    mais_alto = max(vc, key=lambda p: p.z)

    def topo(y, x=0.0):
        p = bate(TUDO, (x, y, 3), (0, 0, -1))
        return p.z if p else TOPO

    def topo_medio(y, x=0.0):
        """Altura do cabelo em volta de um ponto, sem contar um fiapo isolado (a mediana de cinco raios)."""
        return sorted(topo(y + dy, x + dx) for dx, dy in ((0, 0), (0.03, 0), (-0.03, 0), (0, 0.03), (0, -0.03)))[2]

    def frente_do_coque():
        """Onde o coque começa, indo da testa para trás: o ponto em que o alto do cabelo sobe de repente."""
        ys = [frente + 0.015 + 0.006 * i for i in range(30)]
        zs = [topo(y) for y in ys]
        base = max(zs[:3])
        for y, z in zip(ys, zs):
            if z > base + 0.035:
                return y
        return None

    coque = frente_do_coque() if nome in TEM_COQUE else None
    print(f'cabelo {nome}: meia largura {larg:.3f} | frente y={frente:.3f} | topo {mais_alto.z:.3f} | coque começa em y={None if coque is None else round(coque, 3)}')

    # Coroa e chapéu de festa: em cima do cabelo (com coque, em cima dele e menores).
    y_coroa = YC if coque is None else mais_alto.y
    s_coroa = 0.50 if coque is None else 0.40
    z_coroa = topo_medio(y_coroa)
    prender(levar('hat__coroa', lambda p: Vector((p.x * s_coroa, (p.y - 0.012) * s_coroa + y_coroa, z_coroa - 0.014 + (p.z - 1.369) * s_coroa)), nome), 'Head')
    x_festa = 0.035 if coque is None else 0.0
    z_festa = topo_medio(y_coroa, x_festa)
    prender(levar('hat__festa', lambda p: Vector(((p.x - 0.079) * 0.55 + x_festa, (p.y + 0.02) * 0.55 + y_coroa, z_festa - 0.012 + (p.z - 1.326) * 0.55)), nome), 'Head')

    # Tiara das orelhas. No antigo o cabelo tinha meia largura 0,282 e topo em 1,44.
    y_faixa = (YC - 0.01) if coque is None else (coque - 0.022)
    topo_faixa = topo(y_faixa)
    z_base = Z_ORELHA + 0.06
    prender(levar('hat__orelhas', lambda p: Vector((p.x * (larg + 0.004) / 0.282, p.y * 0.6 + y_faixa,
                                                     z_base + (p.z - 1.197) * (topo_faixa + 0.004 - z_base) / (1.44 - 1.197))), nome), 'Head')

    # Laço: no antigo ficava em (0,157; -0,09; 1,43). No novo, onde um raio vindo de cima e de lado encontra o cabelo.
    alvo = bate(TUDO, (0.42, -0.28, TOPO + 0.30), Vector((-0.42 + 0.03, 0.28 + YC, -0.30 - 0.12)).normalized())
    alvo = alvo or Vector((larg * 0.6, frente + 0.03, mais_alto.z - 0.08))
    prender(levar('hat__laco', lambda p: alvo + (p - Vector((0.157, -0.09, 1.43))) * 0.55 + Vector((0.0, -0.012, 0.012)), nome), 'Head')

    # Fone: conchas nas orelhas (no antigo em z=1,085, x=0,331) e o arco por cima do cabelo.
    lado = bate(TUDO, (1, ORELHA.y, Z_ORELHA), (-1, 0, 0))            # se o cabelo cobre a orelha, a concha fica por fora dele
    x_orelha = max(abs(ORELHA.x), lado.x if lado else 0.0)
    y_arco = ORELHA.y if coque is None else (coque - 0.022)
    topo_arco = topo(y_arco) + 0.010
    inclina = math.atan2(ORELHA.y - y_arco, topo_arco - Z_ORELHA)     # com coque, o arco deita para a frente dele
    alt_arco = math.hypot(topo_arco - Z_ORELHA, ORELHA.y - y_arco)
    s_orelha, s_cabelo = (x_orelha + 0.016) / 0.331, (larg + 0.012) / 0.326

    def no_fone(p):
        # Na altura das orelhas o fone encosta nelas; subindo, o arco abre para passar por fora do cabelo.
        t = min(1.0, max(0.0, (p.z - 1.14) / 0.18))
        t = t * t * (3 - 2 * t)
        x = p.x * (s_orelha + (max(s_cabelo, s_orelha) - s_orelha) * t)
        sobe_ = (p.z - 1.085) * alt_arco / (1.473 - 1.085)
        fundo = (p.y - 0.016) * 0.55
        return Vector((x, ORELHA.y + fundo * math.cos(inclina) - sobe_ * math.sin(inclina), Z_ORELHA + sobe_ * math.cos(inclina) + fundo * math.sin(inclina)))

    prender(levar('acc__fone', no_fone, nome), 'Head')

    # O alto do cabelo, que some debaixo de boné e gorro.
    b = bmesh.new()
    b.from_mesh(cabelo.data)
    mw = cabelo.matrix_world
    ra, rb = LARG_ABA + ESP - 0.004, (TRAS_ABA - FRENTE_ABA) / 2 + ESP - 0.004

    def coberto(f):
        # Debaixo do boné e do gorro: tudo o que está dentro do contorno do chapéu, acima da aba.
        # Um pouco mais para fora, só o que passa da aba em mais de 4 cm (os fiapos que sobravam em volta).
        c = mw @ f.calc_center_median()
        r2 = (c.x / ra) ** 2 + ((c.y - YC) / rb) ** 2
        return (c.z > Z_ABA - 0.004 and r2 < 1.0) or (c.z > Z_ABA + 0.04 and r2 < 1.6)

    topo_bm = bmesh.new()
    topo_bm.from_mesh(cabelo.data)
    bmesh.ops.delete(topo_bm, geom=[f for f in topo_bm.faces if not coberto(f)], context='FACES')
    bmesh.ops.delete(b, geom=[f for f in b.faces if coberto(f)], context='FACES')
    me_topo = bpy.data.meshes.new(f'hairtop__{nome}__cabeca')
    topo_bm.to_mesh(me_topo)
    b.to_mesh(cabelo.data)
    topo_bm.free()
    b.free()
    hairtop = bpy.data.objects.new(me_topo.name, me_topo)
    sc.collection.objects.link(hairtop)
    for s in cabelo.material_slots:
        me_topo.materials.append(s.material)
    for p in me_topo.polygons:
        p.use_smooth = True
    hairtop.matrix_world = cabelo.matrix_world.copy()
    mundo = hairtop.matrix_world.copy()
    hairtop.parent = esq
    hairtop.parent_type = 'BONE'
    hairtop.parent_bone = 'Head'
    hairtop.matrix_world = mundo
    print(f'  {len(cabelo.data.polygons)} faces ficam, {len(me_topo.polygons)} somem debaixo de boné e gorro')
    bm.free()
    return nome


NOMES = [vestir_cabelo(c) for c in cabelos]

# Os moldes saem do arquivo.
for o in MOLDES.values():
    bpy.data.objects.remove(o, do_unlink=True)
_bm_pele.free()

# No arquivo de trabalho ficam à mostra só o corpo, o rosto e o cabelo padrão (o app escolhe o resto).
for o in sc.objects:
    p = o.name.split('__')
    if p[0] in ('hat', 'neck', 'back', 'acc') or (p[0] in ('hair', 'hairtop') and p[1] != PADRAO):
        o.hide_render = True
        o.hide_viewport = True
pecas = sorted({'__'.join(o.name.split('__')[:2]) for o in sc.objects if o.name.split('__')[0] in ('hat', 'neck', 'back', 'acc')})
print('cabelos:', ', '.join(NOMES))
print('peças no boneco:', ', '.join(pecas))
bpy.ops.wm.save_as_mainfile(filepath=saida)
print('salvo:', saida)
