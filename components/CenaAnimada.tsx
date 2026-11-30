import { useUserStore } from '@/stores/userStore';
import { useState } from 'react';
import { Image, Platform, View, type StyleProp, type ViewStyle } from 'react-native';

// As cenas que ganharam vida. "escala" é o tamanho do boneco dentro do arquivo animado em relação
// ao da ilustração parada. Desde 28/11/2026 as duas saem do mesmo enquadramento, então a escala
// é 1: a animada troca de lugar com a parada sem mudar de tamanho.
//   ola, vitoria: os bonecos novos, renderizados por tools/avatar/v2/08_cenas.py.
//   foco, calma, ler: ilustrações geradas (boneca no notebook, meditando, lendo) e animadas no
//   MAGI-2; a parada sai da mesma imagem, no enquadramento da animada (receitas/plim/cena_parada.py).
// "proporcao" é largura / altura do arquivo, para quem precisa montar a caixa da cena.
const CENAS = {
  ola: { parada: require('../assets/cenas/ola.webp'), viva: require('../assets/cenas/ola-animado.webp'), escala: 1, proporcao: 0.96 },
  vitoria: { parada: require('../assets/cenas/vitoria.webp'), viva: require('../assets/cenas/vitoria-animado.webp'), escala: 1, proporcao: 0.87 },
  foco: { parada: require('../assets/cenas/foco.webp'), viva: require('../assets/cenas/foco-animado.webp'), escala: 1, proporcao: 0.734 },
  calma: { parada: require('../assets/cenas/calma.webp'), viva: require('../assets/cenas/calma-animado.webp'), escala: 1, proporcao: 0.734 },
  ler: { parada: require('../assets/cenas/ler.webp'), viva: require('../assets/cenas/ler-animado.webp'), escala: 1, proporcao: 0.891 },
} as const;

export type Cena = keyof typeof CENAS;

/** Largura da cena para uma altura dada, respeitando a proporção do arquivo. */
export const larguraDaCena = (cena: Cena, altura: number) => Math.round(altura * CENAS[cena].proporcao);

function sistemaPedeMenosMovimento(): boolean {
  return typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
}

/**
 * Ilustração do Plim que se mexe em laço (os bonecos acenando, a comemoração).
 * Fica parada com "Menos movimento", no modo calmo, quando o aparelho pede menos movimento
 * e fora da web. A parada aparece primeiro; a animada entra por cima quando termina de carregar.
 */
export default function CenaAnimada({ cena, largura, altura, estilo, parada = false }: {
  cena: Cena; largura: number; altura: number; estilo?: StyleProp<ViewStyle>;
  /** Segura a cena parada (ex.: durante a respiração guiada, para ela não competir com o ritmo da tela). */
  parada?: boolean;
}) {
  const prefs = useUserStore((s) => s.profile.preferencias);
  const [pronta, setPronta] = useState(false);
  const c = CENAS[cena];
  const viva = !parada && Platform.OS === 'web' && !prefs?.reduzir_animacoes && !prefs?.modo_baixo_estimulo && !sistemaPedeMenosMovimento();
  const l = largura / c.escala;
  const a = altura / c.escala;

  // A animada passa um pouco da caixa (o pulo, o confete). Uma folga embaixo evita que encoste no título.
  const folga = viva ? Math.round((a - altura) / 4) : 0;

  return (
    <View style={[{ width: largura, height: altura, marginBottom: folga }, estilo]} accessible={false}>
      {!(viva && pronta) && <Image source={c.parada} style={{ width: largura, height: altura }} resizeMode="contain" accessible={false} />}
      {viva && (
        <Image
          source={c.viva}
          onLoad={() => setPronta(true)}
          style={{ position: 'absolute', width: l, height: a, left: (largura - l) / 2, top: (altura - a) / 2, opacity: pronta ? 1 : 0 }}
          resizeMode="contain"
          accessible={false}
        />
      )}
    </View>
  );
}
