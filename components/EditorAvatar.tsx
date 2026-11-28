import { useRef, useState, type ReactNode } from 'react';
import { Animated, Easing, Image, PanResponder, Platform, Pressable, View } from 'react-native';
import AvatarPersonagem from '@/components/AvatarPersonagem';
import { Botao, Selo } from '@/components/plim';
import { Text } from '@/components/Texto';
import {
  BONECO_NOVO, OPCOES_BONECO, OPCOES_CALCA, OPCOES_COR_CABELO, OPCOES_FUNDO, OPCOES_MOLETOM, OPCOES_PELE, OPCOES_RAIO, OPCOES_ROSTO,
  OPCOES_ROUPA, OPCOES_TENIS, PENTEADOS, avatarConfigPadrao, penteadoDe, roupaDe, roupaLiberada, type AvatarConfig, type Roupa,
} from '@/lib/avatar';
import { somPasso, somPenteado, somProvaPro, somRosto, somRoupa, somToque, somVestir } from '@/lib/sons';
import { C, F, R } from '@/lib/theme';

/** Na web, com o boneco novo, os cartões mostram o retrato dele em vez da imagem fixa do antigo. */
const RETRATO_NOVO = BONECO_NOVO && Platform.OS === 'web';

const RETRATO = BONECO_NOVO
  ? { curto: require('../assets/avatar/busto-curto-v2.webp'), coque: require('../assets/avatar/busto-coque-v2.webp') }
  : { curto: require('../assets/avatar/busto-curto.webp'), coque: require('../assets/avatar/busto-coque.webp') };

/** Cada roupa em cada boneco, nas cores padrão (feitas por tools/avatar/v2, a partir dos mesmos arquivos do app). */
const FOTO_ROUPA = {
  curto: {
    moletom: require('../assets/avatar/roupa-m-moletom.webp'),
    camiseta: require('../assets/avatar/roupa-m-camiseta.webp'),
    jaqueta: require('../assets/avatar/roupa-m-jaqueta.webp'),
  },
  coque: {
    moletom: require('../assets/avatar/roupa-f-moletom.webp'),
    camiseta: require('../assets/avatar/roupa-f-camiseta.webp'),
    jaqueta: require('../assets/avatar/roupa-f-jaqueta.webp'),
  },
};

/** Fileira de cores para escolher (pele, cabelo, roupa, fundo). */
export function Cores({ titulo, opcoes, atual, aoEscolher }: { titulo: string; opcoes: string[]; atual: string; aoEscolher: (hex: string) => void }) {
  return (
    <View style={{ marginBottom: 18 }}>
      <Text style={{ fontFamily: F.display, fontSize: 15, color: C.text, marginBottom: 8 }}>{titulo}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
        {opcoes.map((hex) => {
          const ativo = atual.toUpperCase() === hex.toUpperCase();
          return (
            <Pressable
              key={hex}
              onPress={() => aoEscolher(hex)}
              accessibilityRole="radio"
              aria-checked={ativo}
              accessibilityState={{ checked: ativo }}
              accessibilityLabel={`${titulo}: cor ${hex}`}
              hitSlop={4}
              style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: `#${hex}`, borderWidth: ativo ? 4 : 2, borderColor: ativo ? C.primary : C.border, alignItems: 'center', justifyContent: 'center' }}
            >
              {ativo && <View style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: C.surface, borderWidth: 2, borderColor: C.primary }} />}
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

export function Opcao({ ativo, rotulo, aoTocar }: { ativo: boolean; rotulo: string; aoTocar: () => void }) {
  return (
    <Pressable
      onPress={aoTocar}
      accessibilityRole="button"
      accessibilityState={{ selected: ativo }}
      style={({ pressed }) => ({
        flex: 1,
        minHeight: 48,
        alignItems: 'center',
        justifyContent: 'center',
        borderRadius: R.md,
        backgroundColor: ativo ? C.primary : C.surface,
        borderWidth: 2,
        borderBottomWidth: pressed ? 2 : 5,
        marginTop: pressed ? 3 : 0,
        borderColor: ativo ? C.primaryDim : C.border,
      })}
    >
      <Text style={{ fontFamily: F.display, fontSize: 15, color: ativo ? C.onPrimary : C.textSub }}>{rotulo}</Text>
    </Pressable>
  );
}

/** Cartão de uma opção, com uma figura em cima (retrato ou foto) e o nome embaixo. */
function Cartao({ grupo, rotulo, ativo, aoTocar, children, emProva = false, selo }: {
  grupo: string; rotulo: string; ativo: boolean; aoTocar: () => void; children?: ReactNode;
  /** A pessoa está só provando esta opção (ainda não é dela). */
  emProva?: boolean;
  selo?: ReactNode;
}) {
  return (
    <Pressable
      onPress={aoTocar}
      accessibilityRole="radio"
      aria-checked={ativo}
      accessibilityState={{ checked: ativo }}
      accessibilityLabel={`${grupo}: ${rotulo.toLowerCase()}${selo ? ', do Plim Pro' : ''}${emProva ? ', provando' : ''}`}
      style={({ pressed }) => ({
        flex: 1,
        alignItems: 'center',
        paddingTop: children ? 10 : 12,
        paddingBottom: children ? 8 : 12,
        paddingHorizontal: 4,
        borderRadius: R.lg,
        backgroundColor: ativo ? C.glass : C.surface,
        borderWidth: 2,
        borderBottomWidth: pressed ? 2 : 5,
        marginTop: pressed ? 3 : 0,
        borderColor: ativo ? C.primary : emProva ? C.accent : C.border,
      })}
    >
      {children}
      <Text numberOfLines={2} style={{ fontFamily: F.display, fontSize: 14, lineHeight: 17, textAlign: 'center', color: ativo ? C.primaryLight : C.textSub, marginTop: children ? 6 : 0 }}>{rotulo}</Text>
      {selo && <View style={{ marginTop: 4 }}>{selo}</View>}
    </Pressable>
  );
}

/** Retrato do boneco masculino ou feminino, para o cartão de escolha. */
function RetratoBoneco({ id, fundo }: { id: keyof typeof RETRATO; fundo: string }) {
  if (RETRATO_NOVO) return <AvatarPersonagem config={{ ...avatarConfigPadrao, cabelo: id, fundo }} size={84} />;
  return (
    <View style={{ width: 84, height: 84, borderRadius: 42, overflow: 'hidden', backgroundColor: `#${fundo}` }}>
      <Image source={RETRATO[id]} style={{ width: '100%', height: '100%' }} resizeMode="cover" />
    </View>
  );
}

type PassoId = 'boneco' | 'rosto' | 'cabelo' | 'roupa' | 'tenis' | 'toques';
const TODOS_OS_PASSOS: { id: PassoId; nome: string; dica: string }[] = [
  { id: 'boneco', nome: 'Boneco', dica: 'Escolha o boneco e o tom de pele.' },
  { id: 'rosto', nome: 'Rosto', dica: 'Escolha o formato do rosto.' },
  { id: 'cabelo', nome: 'Cabelo', dica: 'Escolha o cabelo e a cor dele.' },
  { id: 'roupa', nome: 'Roupa', dica: 'Escolha a roupa e as cores dela.' },
  { id: 'tenis', nome: 'Tênis', dica: 'Escolha a cor do tênis e do raio do peito.' },
  { id: 'toques', nome: 'Toques', dica: 'Óculos, fone e o fundo do retrato.' },
];
/** O formato do rosto só existe no boneco novo. */
const PASSOS = TODOS_OS_PASSOS.filter((p) => BONECO_NOVO || p.id !== 'rosto');
const ANDA = 26; // quantos pontos o passo desliza ao entrar

/**
 * Montagem do boneco em passos, um de cada vez: boneco, rosto, cabelo, roupa, tênis e toques
 * finais. A cor de cada coisa fica no mesmo passo dela (o tom de pele junto do boneco, a cor
 * do cabelo junto do cabelo...). Avança pelos botões, tocando no número do passo ou arrastando
 * para o lado. Cada escolha vale na hora: não há nada para salvar no fim.
 *
 * Usado no Perfil (folha "mudar visual", com `aoConcluir` para o botão "Pronto" do último passo)
 * e na criação do boneco, logo depois das perguntas de entrada.
 *
 * Roupa do Pro: quem não assina pode provar. A prova não muda o avatar salvo; a tela de fora
 * recebe o que está sendo provado por `aoProvar` e mostra no boneco dela. Ao sair do passo da
 * roupa, a prova acaba. `aoPedirPro` abre a tela do Plim Pro (na entrada do app ela não existe).
 */
export default function EditorAvatar({ avatar, aoMudar, aoConcluir, parado = false, ehPro = false, aoProvar, aoPedirPro }: {
  avatar: AvatarConfig;
  aoMudar: (parcial: Partial<AvatarConfig>) => void;
  aoConcluir?: () => void;
  parado?: boolean;
  ehPro?: boolean;
  aoProvar?: (parcial: Partial<AvatarConfig> | null) => void;
  aoPedirPro?: (motivo: string) => void;
}) {
  const [indice, setIndice] = useState(0);
  const indiceAtual = useRef(0);
  const desliza = useRef(new Animated.Value(0)).current;
  const passo = PASSOS[indice];
  const ultimo = indice === PASSOS.length - 1;
  /** Roupa do Pro que a pessoa está só provando. */
  const [provando, setProvando] = useState<Roupa | null>(null);
  const roupa = roupaDe(provando ?? avatar.roupa);

  const cor = (parcial: Partial<AvatarConfig>) => { aoMudar(parcial); somToque(); };

  function provar(r: Roupa | null) {
    setProvando(r);
    aoProvar?.(r ? { roupa: r } : null);
  }

  function tocarRoupa(id: Roupa) {
    if (roupaLiberada(id, ehPro, avatar.roupa)) {
      if (provando) provar(null);
      if (avatar.roupa !== id) { aoMudar({ roupa: id }); somRoupa(); }
      return;
    }
    provar(provando === id ? null : id);
    somProvaPro();
  }

  function ir(novo: number) {
    const de = indiceAtual.current;
    if (novo < 0 || novo >= PASSOS.length || novo === de) return;
    if (provando) provar(null);
    indiceAtual.current = novo;
    setIndice(novo);
    somPasso(novo > de);
    if (parado) return;
    desliza.setValue(novo > de ? ANDA : -ANDA);
    Animated.timing(desliza, { toValue: 0, duration: 200, easing: Easing.out(Easing.cubic), useNativeDriver: Platform.OS !== 'web' }).start();
  }
  const irRef = useRef(ir);
  irRef.current = ir;

  // Arrastar para o lado troca de passo. Só pega o gesto quando ele é claramente horizontal,
  // para não atrapalhar o toque nas opções nem a rolagem da tela.
  const arrasto = useRef(PanResponder.create({
    onMoveShouldSetPanResponder: (_e, g) => Math.abs(g.dx) > 16 && Math.abs(g.dx) > Math.abs(g.dy) * 2,
    onPanResponderRelease: (_e, g) => {
      if (g.dx <= -44) irRef.current(indiceAtual.current + 1);
      else if (g.dx >= 44) irRef.current(indiceAtual.current - 1);
    },
  })).current;

  return (
    <View>
      {/* Trilha dos passos: o atual aparece com o nome; os outros, só com o número. */}
      <View accessibilityRole="tablist" style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 6 }}>
        {PASSOS.map((p, i) => {
          const ativo = i === indice;
          const passou = i < indice;
          return (
            <Pressable
              key={p.id}
              onPress={() => ir(i)}
              accessibilityRole="tab"
              aria-selected={ativo}
              accessibilityState={{ selected: ativo }}
              accessibilityLabel={`Passo ${i + 1} de ${PASSOS.length}: ${p.nome}`}
              hitSlop={5}
              style={{
                flexDirection: 'row',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 6,
                height: 36,
                minWidth: 36,
                flexGrow: ativo ? 1 : 0,
                paddingHorizontal: ativo ? 14 : 0,
                borderRadius: R.pill,
                backgroundColor: ativo ? C.primary : passou ? C.glassStrong : C.surface,
                borderWidth: 2,
                borderColor: ativo ? C.primaryDim : passou ? C.borderPrimary : C.border,
              }}
            >
              <Text style={{ fontFamily: F.displayX, fontSize: 14, color: ativo ? C.onPrimary : passou ? C.primaryLight : C.textMuted }}>{i + 1}</Text>
              {ativo && <Text numberOfLines={1} style={{ fontFamily: F.display, fontSize: 15, color: C.onPrimary }}>{p.nome}</Text>}
            </Pressable>
          );
        })}
      </View>
      <Text style={{ fontSize: 13, color: C.textSub, marginBottom: 14 }}>{passo.dica}</Text>

      <Animated.View
        {...arrasto.panHandlers}
        style={{
          minHeight: 150,
          transform: [{ translateX: desliza }],
          opacity: desliza.interpolate({ inputRange: [-ANDA, 0, ANDA], outputRange: [0, 1, 0] }),
        }}
      >
        {passo.id === 'boneco' && (
          <>
            <View accessibilityRole="radiogroup" style={{ flexDirection: 'row', gap: 12, marginBottom: 18 }}>
              {OPCOES_BONECO.map((op) => (
                <Cartao key={op.id} grupo="Boneco" rotulo={op.label} ativo={avatar.cabelo === op.id} aoTocar={() => { if (avatar.cabelo !== op.id) { aoMudar({ cabelo: op.id }); somVestir(); } }}>
                  <RetratoBoneco id={op.id} fundo={avatar.fundo} />
                </Cartao>
              ))}
            </View>
            <Cores titulo="Tom de pele" opcoes={OPCOES_PELE} atual={avatar.pele} aoEscolher={(h) => cor({ pele: h })} />
          </>
        )}

        {passo.id === 'rosto' && (
          <View accessibilityRole="radiogroup" style={{ flexDirection: 'row', gap: 8, marginBottom: 18 }}>
            {OPCOES_ROSTO.map((op) => (
              <Cartao key={op.id} grupo="Formato do rosto" rotulo={op.label} ativo={avatar.rosto === op.id} aoTocar={() => { if (avatar.rosto !== op.id) { aoMudar({ rosto: op.id }); somRosto(); } }}>
                {RETRATO_NOVO && <AvatarPersonagem config={{ ...avatar, rosto: op.id, chapeu: '' }} size={58} />}
              </Cartao>
            ))}
          </View>
        )}

        {passo.id === 'cabelo' && (
          <>
            {BONECO_NOVO && (
              <View accessibilityRole="radiogroup" style={{ flexDirection: 'row', gap: 8, marginBottom: 18 }}>
                {PENTEADOS[avatar.cabelo].map((op) => {
                  const ativo = penteadoDe(avatar) === op.id;
                  return (
                    <Cartao key={op.id} grupo="Cabelo" rotulo={op.label} ativo={ativo} aoTocar={() => { if (!ativo) { aoMudar({ penteado: op.id }); somPenteado(); } }}>
                      {RETRATO_NOVO && <AvatarPersonagem config={{ ...avatar, penteado: op.id, chapeu: '' }} size={58} />}
                    </Cartao>
                  );
                })}
              </View>
            )}
            <Cores titulo="Cor do cabelo" opcoes={OPCOES_COR_CABELO} atual={avatar.corCabelo} aoEscolher={(h) => cor({ corCabelo: h })} />
          </>
        )}

        {passo.id === 'roupa' && (
          <>
            {BONECO_NOVO && (
              <View accessibilityRole="radiogroup" style={{ flexDirection: 'row', gap: 8, marginBottom: 18 }}>
                {OPCOES_ROUPA.map((op) => (
                  <Cartao
                    key={op.id}
                    grupo="Roupa"
                    rotulo={op.label}
                    ativo={!provando && avatar.roupa === op.id}
                    emProva={provando === op.id}
                    selo={!roupaLiberada(op.id, ehPro, avatar.roupa) ? <Selo texto="Pro" icone="coroa" tinta="ouro" /> : undefined}
                    aoTocar={() => tocarRoupa(op.id)}
                  >
                    <Image source={FOTO_ROUPA[avatar.cabelo][op.id]} style={{ width: 82, height: 118 }} resizeMode="contain" />
                  </Cartao>
                ))}
              </View>
            )}
            {provando && (
              <View style={{ backgroundColor: C.goldSoft, borderRadius: R.lg, padding: 14, marginBottom: 18 }}>
                <Text style={{ fontFamily: F.display, fontSize: 16, color: C.text }}>Provando: {roupaDe(provando).label}</Text>
                <Text style={{ fontSize: 13, color: C.textSub, lineHeight: 19, marginTop: 2 }}>
                  Esta roupa é de quem assina o Plim Pro. {aoPedirPro ? 'Pode provar à vontade: ao sair deste passo, o boneco volta para a roupa dele.' : 'Dá para assinar depois, no Perfil. Ao sair deste passo, o boneco volta para a roupa dele.'}
                </Text>
                {aoPedirPro && <Botao rotulo="Conhecer o Plim Pro" icone="coroa" cor="roxo" pequeno onPress={() => aoPedirPro(`${roupaDe(provando).label} do boneco`)} estilo={{ marginTop: 10 }} />}
              </View>
            )}
            <Cores titulo={BONECO_NOVO ? roupa.cima : 'Cor do moletom'} opcoes={OPCOES_MOLETOM} atual={avatar.corMoletom} aoEscolher={(h) => cor({ corMoletom: h })} />
            <Cores titulo={BONECO_NOVO ? roupa.baixo : 'Cor da calça'} opcoes={OPCOES_CALCA} atual={avatar.corCalca} aoEscolher={(h) => cor({ corCalca: h })} />
          </>
        )}

        {passo.id === 'tenis' && (
          <>
            <Cores titulo={BONECO_NOVO ? roupa.tenis : 'Cor do tênis'} opcoes={OPCOES_TENIS} atual={avatar.corTenis} aoEscolher={(h) => cor({ corTenis: h })} />
            <Cores titulo="Cor do raio" opcoes={OPCOES_RAIO} atual={avatar.corRaio} aoEscolher={(h) => cor({ corRaio: h })} />
          </>
        )}

        {passo.id === 'toques' && (
          <>
            <View style={{ flexDirection: 'row', gap: 10, marginBottom: 18 }}>
              <Opcao ativo={avatar.oculos} rotulo="Óculos" aoTocar={() => cor({ oculos: !avatar.oculos })} />
              <Opcao ativo={avatar.fone} rotulo="Fone" aoTocar={() => cor({ fone: !avatar.fone })} />
            </View>
            <Cores titulo="Fundo do retrato" opcoes={OPCOES_FUNDO} atual={avatar.fundo} aoEscolher={(h) => cor({ fundo: h })} />
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, marginBottom: 18 }}>
              <AvatarPersonagem config={avatar} size={56} />
              <Text style={{ flex: 1, fontSize: 13, color: C.textSub, lineHeight: 19 }}>É assim que o seu retrato aparece no início e na barra de baixo. Chapéu, cachecol e mochila ficam no Guarda-roupa.</Text>
            </View>
          </>
        )}
      </Animated.View>

      <View style={{ flexDirection: 'row', gap: 10 }}>
        {indice > 0 && <Botao rotulo="Voltar" cor="claro" onPress={() => ir(indice - 1)} estilo={{ flex: 1 }} />}
        {!ultimo && <Botao rotulo="Avançar" cor={aoConcluir ? 'roxo' : 'suave'} onPress={() => ir(indice + 1)} accessibilityLabel={`Avançar para ${PASSOS[indice + 1].nome}`} estilo={{ flex: 2 }} />}
        {ultimo && aoConcluir && <Botao rotulo="Pronto" onPress={aoConcluir} estilo={{ flex: 2 }} />}
      </View>
    </View>
  );
}
