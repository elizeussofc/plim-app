// Testes das expressões do avatar: quais existem, como o boneco antigo as mostra e
// em que situações as caras triste e cansada podem aparecer (o Plim não dá bronca).
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { EXPRESSOES, OPCOES_ROSTO, OPCOES_ROUPA, PENTEADOS, avatarConfigPadrao, chaveAvatar, expressaoDoBonecoAntigo, normalizarAvatar, penteadoDe, roupaDe, roupaLiberada } from '../lib/avatar.ts';
import { FALAS } from '../lib/falas.ts';

const ANTIGAS = ['feliz', 'neutro', 'triste', 'animado'];

test('são sete expressões, sem repetir', () => {
  assert.equal(EXPRESSOES.length, 7);
  assert.equal(new Set(EXPRESSOES).size, 7);
  for (const e of ANTIGAS) assert.ok(EXPRESSOES.includes(e), `falta ${e}`);
});

test('o boneco antigo mostra cada cara nova como a que já mostrava naquelas situações', () => {
  assert.equal(expressaoDoBonecoAntigo('cansado'), 'neutro');
  assert.equal(expressaoDoBonecoAntigo('determinado'), 'feliz');
  assert.equal(expressaoDoBonecoAntigo('orgulhoso'), 'animado');
  for (const e of ANTIGAS) assert.equal(expressaoDoBonecoAntigo(e), e);
  for (const e of EXPRESSOES) assert.ok(ANTIGAS.includes(expressaoDoBonecoAntigo(e)), `${e} virou uma cara que o boneco antigo não tem`);
});

test('formato do rosto: guarda o que é válido e volta ao padrão no que não conhece', () => {
  assert.equal(avatarConfigPadrao.rosto, 'padrao');
  assert.deepEqual(OPCOES_ROSTO.map((o) => o.id), ['padrao', 'redondo', 'fino', 'grande']);
  for (const { id } of OPCOES_ROSTO) assert.equal(normalizarAvatar({ ...avatarConfigPadrao, rosto: id }).rosto, id);
  assert.equal(normalizarAvatar({ ...avatarConfigPadrao, rosto: 'quadrado' }).rosto, 'padrao');
  // avatar salvo antes de existir o formato de rosto
  const antigo = { ...avatarConfigPadrao };
  delete antigo.rosto;
  assert.equal(normalizarAvatar(antigo).rosto, 'padrao');
  // o retrato guardado em cache não pode ser o mesmo para rostos diferentes
  assert.notEqual(chaveAvatar({ ...avatarConfigPadrao, rosto: 'redondo' }, 'feliz'), chaveAvatar(avatarConfigPadrao, 'feliz'));
});

test('estilo de cabelo: vale o escolhido se for do boneco; senão, o padrão do boneco', () => {
  assert.equal(avatarConfigPadrao.penteado, '');
  assert.equal(PENTEADOS.curto[0].id, 'curto');
  assert.equal(PENTEADOS.coque[0].id, 'coque');
  assert.equal(penteadoDe({ cabelo: 'curto', penteado: '' }), 'curto');
  assert.equal(penteadoDe({ cabelo: 'coque' }), 'coque');
  assert.equal(penteadoDe({ cabelo: 'curto', penteado: 'topete' }), 'topete');
  // cabelo da boneca num boneco masculino (a pessoa trocou de boneco): cai no padrão dele
  assert.equal(penteadoDe({ cabelo: 'curto', penteado: 'longo' }), 'curto');
  assert.equal(normalizarAvatar({ ...avatarConfigPadrao, cabelo: 'coque', penteado: 'rabo' }).penteado, 'rabo');
  assert.equal(normalizarAvatar({ ...avatarConfigPadrao, cabelo: 'coque', penteado: 'moicano' }).penteado, '');
  // nenhum id repetido dentro de um boneco, e cada cabelo muda o retrato guardado em cache
  for (const lista of Object.values(PENTEADOS)) assert.equal(new Set(lista.map((o) => o.id)).size, lista.length);
  assert.notEqual(chaveAvatar({ ...avatarConfigPadrao, penteado: 'black' }, 'feliz'), chaveAvatar(avatarConfigPadrao, 'feliz'));
  assert.equal(chaveAvatar({ ...avatarConfigPadrao, penteado: 'curto' }, 'feliz'), chaveAvatar(avatarConfigPadrao, 'feliz'));
});

test('roupa do corpo: guarda a que é válida e volta ao moletom no que não conhece', () => {
  assert.deepEqual(OPCOES_ROUPA.map((o) => o.id), ['moletom', 'camiseta', 'jaqueta']);
  assert.equal(avatarConfigPadrao.roupa, 'moletom');
  for (const o of OPCOES_ROUPA) assert.equal(normalizarAvatar({ ...avatarConfigPadrao, roupa: o.id }).roupa, o.id);
  assert.equal(normalizarAvatar({ ...avatarConfigPadrao, roupa: 'terno' }).roupa, 'moletom');
  // Avatar salvo antes de existir o campo: continua de moletom.
  const { roupa: _fora, ...antigo } = avatarConfigPadrao;
  assert.equal(normalizarAvatar(antigo).roupa, 'moletom');
  // A roupa muda a imagem do boneco, então entra na chave do retrato.
  assert.notEqual(chaveAvatar({ ...avatarConfigPadrao, roupa: 'camiseta' }, 'feliz'), chaveAvatar(avatarConfigPadrao, 'feliz'));
});

test('cada roupa diz o nome certo das cores dela', () => {
  assert.equal(roupaDe('camiseta').baixo, 'Cor da bermuda');
  assert.equal(roupaDe('jaqueta').tenis, 'Cor do tênis e das mangas');
  assert.equal(roupaDe('moletom').cima, 'Cor do moletom');
  assert.equal(roupaDe('nada').id, 'moletom');
});

test('grátis tem o moletom e uma roupa a mais; as outras são do Pro', () => {
  const gratis = OPCOES_ROUPA.filter((o) => !o.pro).map((o) => o.id);
  assert.deepEqual(gratis, ['moletom', 'camiseta']);
  assert.equal(avatarConfigPadrao.roupa, 'moletom');
  assert.equal(roupaLiberada('camiseta', false), true);
  assert.equal(roupaLiberada('jaqueta', false), false);
  assert.equal(roupaLiberada('jaqueta', true), true);
  // Quem já está de jaqueta continua com ela: o app não tira nada de ninguém.
  assert.equal(roupaLiberada('jaqueta', false, 'jaqueta'), true);
  assert.equal(roupaLiberada('jaqueta', false, 'camiseta'), false);
});

test('toda fala usa uma expressão que existe', () => {
  for (const [situacao, falas] of Object.entries(FALAS)) {
    assert.ok(falas.length > 0, `${situacao} sem fala`);
    for (const f of falas) assert.ok(EXPRESSOES.includes(f.humor), `${situacao}: expressão desconhecida "${f.humor}"`);
  }
});

const situacoesCom = (humor) => Object.entries(FALAS).filter(([, falas]) => falas.some((f) => f.humor === humor)).map(([s]) => s).sort();

test('a cara triste só aparece em perda, e a cansada só em sono e cutucão', () => {
  assert.deepEqual(situacoesCom('triste'), ['missao_falhou', 'sequencia_quebrou']);
  assert.deepEqual(situacoesCom('cansado'), ['madrugada', 'sono_curta', 'toque_demais']);
});

test('quem pulou, parou ou estourou a conta nunca vê cara triste', () => {
  for (const s of ['pulou', 'pulou_varias', 'desfez', 'foco_parou', 'gym_parou', 'estudo_parou', 'estudo_esqueci', 'fin_estourou', 'resumo_fraca', 'noite_pendente', 'sem_rotina']) {
    assert.ok(FALAS[s], `situação ${s} não existe`);
    for (const f of FALAS[s]) assert.notEqual(f.humor, 'triste', `${s} não pode ter cara triste`);
  }
});

test('conquista grande deixa o avatar orgulhoso e começo deixa determinado', () => {
  for (const s of ['rotina_completa', 'sequencia_longa', 'nivel', 'conquista', 'missao_teto', 'gym_carga', 'fin_meta', 'estudo_em_dia', 'resumo_boa']) {
    for (const f of FALAS[s]) assert.equal(f.humor, 'orgulhoso', s);
  }
  for (const s of ['falta_uma', 'missao_inicio', 'gym_inicio', 'estudo_inicio']) {
    for (const f of FALAS[s]) assert.equal(f.humor, 'determinado', s);
  }
});
