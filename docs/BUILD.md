# Como o port nativo funciona

Este documento descreve o caminho que **deu certo**: montar um player Windows
nativo real a partir do APK, sem emulador e sem precisar de licenca do editor
Unity.

![Jogo rodando nativo em D3D11](nativo.png)

> 1366x768, Direct3D 11, GTX 1060 - o executable e `game/GTS.exe`, um player
> Unity 4.6.8f1 x64 de verdade. O overlay no canto e do MSI Afterburner.

---

## 1. Resumo

O Unity separa **dados** de **player**. Todo build desktop e a mesma pasta:

```
GTS.exe                  player (runtime) compilado pela Unity
GTS_Data/
  mainData               InputManager, QualitySettings, PlayerSettings
  level0..level3         cenas serializadas
  sharedassets*.assets   materiais, texturas, malhas, shaders
  Managed/*.dll          Assembly-CSharp, Assembly-UnityScript (CIL)
  Mono/                  runtime Mono do desktop
  Resources/             recursos internos do player
```

O APK ja traz os dados e as DLLs CIL (que sao independentes de plataforma),
mas o player dele e ARM/Android. A instalacao do Unity 4.6.8f1 inclui, em
`Data/PlaybackEngines/windowsstandalonesupport/`, o player x64 **ja compilado**
que a Unity copia para qualquer build Windows - exatamente o mesmo binario que
sairia de um `Build Settings`. Nao ha compilacao do editor envolvida, entao
**nao precisa de licenca**.

O trabalho e fazer os dados Android rodarem nesse player:

| Bloqueio | Solucao aplicada |
|---|---|
| Player ARM/Android | `player_win.exe` do PlaybackEngine (x64, D3D11) |
| 85 texturas em `ETC_RGB4` (so GPU movel) | convertidas para `RGB24` com mipmaps (`tools/07_desktopize.py`) |
| 34 shaders compilados so para GLES | substituidos por shaders desktop do `unity_builtin_extra` do editor (`tools/10_desktop_shaders.py`) |
| Header diz "Android" (build target 13) | campo reescrito para 19 = StandaloneWindows64 |
| `UnityEngine.dll` e `Mono/` do Android | trocados pelos do template do player |
| MSAA desligado | `antiAliasing` 4x nas QualitySettings (`tools/08_antialias.py`) |

Tudo isso esta automatizado em `tools/11_build_native.py`.

---

## 2. Montando a pasta (`python tools/11_build_native.py`)

Entrada: `work/Data` (saida de `01_extract.py`), que e o APK descompactado com
os `.splitN` remontados. Saida: `game/`.

1. **copia os dados** de `work/Data` para `game/GTS_Data`, ignorando backups
   (`.orig`, `.android`, `.gles`, `.bak`) e `.resS`.
2. **troca o runtime gerenciado**:
   - `Data/Managed/UnityEngine.dll` do template -> `GTS_Data/Managed/`
   - `Data/Mono/` do template -> `GTS_Data/Mono/`
   As DLLs do jogo (`Assembly-CSharp.dll`, `Assembly-UnityScript.dll`) ficam,
   porque CIL nao depende da plataforma.
3. **troca os recursos internos**:
   - `unity default resources` do template
   - `unity_builtin_extra` do editor (`<Unity>/Data/Resources/`) - e dele que
     saem os shaders desktop usados no passo 6.
4. **marca os arquivos serializados** como StandaloneWindows64 (secao 3).
5. **converte texturas** ETC_RGB4 -> RGB24 (secao 4).
6. **transplanta shaders** GLES -> desktop (secao 5).
7. **corrige os materiais do mundo** (`12_fix_world.py`).
8. **corrige materiais com alfa em shader opaco** (`13_fix_alpha_mats.py`).
8b. **reaponta 58 materiais para os shaders embutidos do desktop**
    (`15_fix_shader_refs.py`, secao 5).
9. **liga MSAA** (secao 6).

No fim, copia `player_win.exe` para `game/GTS.exe` se ainda nao existir.

```powershell
python tools\11_build_native.py                 # MSAA 4x
python tools\11_build_native.py --aa 8          # MSAA 8x
python tools\11_build_native.py --aa 0          # sem MSAA
python tools\11_build_native.py --unity "D:\Unity46"
```

Requisito: Unity 4.6.8f1 instalado (basta a pasta `PlaybackEngines`; o editor
nao precisa ser aberto nem ativado). O caminho padrao vem de `%UNITY46%`,
`C:\Users\<voce>\Unity46` ou `--unity`.

---

## 3. O campo de plataforma

O header de todo arquivo serializado do Unity 4 tem 48 bytes. O build target
fica no **offset 28**, como `int32` little-endian:

```
offset 0   u32 metadataSize
offset 4   u32 fileSize
offset 8   u32 version        (Unity 4 -> 9..17)
offset 12  u32 dataOffset
offset 16  u8  endianess
offset 20  char[12] unityVersion ("4.6.8f1\0...")
offset 28  int32 targetPlatform
```

`13` = Android, `19` = StandaloneWindows64. O player recusa dados marcados
para outra plataforma, entao o campo e reescrito.

**Cuidado:** e preciso escrever **4 bytes** (`struct.pack('<i', 19)`). Gravar um
unico byte `0x13 -> 0x13` deixa o valor como `19 | (13 << 8)` e o arquivo e
rejeitado (foi o primeiro erro que apareceu aqui: `-237`).

O `patch_platform()` valida cada arquivo antes de mexer: confere `fileSize`
contra o tamanho real, versao plausivel, `dataOffset` dentro do arquivo e o
prefixo `4.6` no campo de versao. Assim ele nao toca em `resources.assets.resS`
nem em arquivos que nao sejam serializados.

---

## 4. Texturas ETC -> RGB

`ETC_RGB4` (format `34`) so existe em GPUs moveis. No desktop o player entrega
a textura "seca" (branca/cinza). A conversao usa o proprio decoder do UnityPy:

- le a textura decodificada (RGBA),
- grava como `RGB24` (format `3`), que e o formato descomprimido aceito no
  desktop,
- regenera a cadeia de mipmaps inteira: `floor(log2(max(w,h))) + 1` niveis.

Resultado: **85 de 146** texturas convertidas, em 30 arquivos. Sem isso o
showroom fica com o caminhao branco chapado; com isso aparecem o cromado, a
lona vermelha, os pneus e as madeiras.

```powershell
python tools\07_desktopize.py --data game\GTS_Data            # converte
python tools\07_desktopize.py --data game\GTS_Data --revert   # restaura .android
```

Detalhe que custou uma rodada: o `SerializedFile.save()` le os objetos ainda nao
alterados do reader em disco. Se o arquivo de destino for truncado **antes** de
chamar `save()`, os objetos intocados vao junto. Por isso o payload e calculado
primeiro e so depois o arquivo e aberto para escrita (`wb`).

---

## 5. Shaders: por que "desmarcar o baked" nao basta

`m_ShaderIsBaked=False` nao resolve: o player nao recompila shader. Ele usa os
blocos `m_SubShaders`/`m_Passes` que ja estao no arquivo, e esses blocos do APK
contem apenas bytecode GLES. No D3D o pass falha com:

```
WARNING: Shader Unsupported: 'Car Paint Reflective' - Pass 'FORWARD' shader state not supported
```

A solucao e **transplantar** o typetree de um shader equivalente compilado para
desktop. O `unity_builtin_extra` instalado com o editor tem esses shaders ja
compilados para D3D11/OpenGL (e por isso funciona no player).

**Porem o transplante sozinho nao basta.** O campo `m_Dependencies` do shader
transplantado continua apontando para objetos locais (materiais) que nao existem
no player desktop; o D3D11 invalida o shader e o objeto aparece **branco** (foi
o caso do caminhao e do skydome). A solucao completa tem duas partes:

1. o shader existe compilado no `unity_builtin_extra` (transplante ou uso direto);
2. o **material** aponta `m_Shader` direto para esse shader embutido
   (`m_FileID = indice_externo + 1`, `m_PathID` do shader) - feito pelo
   `15_fix_shader_refs.py` (passo 8b). No desktop ele tambem converte
   `Reflect-*`/`CarPaintReflective*` para `Normal-Diffuse`, porque esses shaders
   renderizam branco no D3D11.

Mapeamento seguro (`tools/10_desktop_shaders.py`):

| shader do jogo | vira |
|---|---|
| `Mobile-Diffuse`, `TextureBlendx3`, `WaterPlus_Mobile_Lite` | `Mobile-Diffuse` |
| `Mobile-VertexLit` | `Mobile-VertexLit` |
| `Mobile-Particle-Add/Alpha`, `Particle Add`, `Particle Alpha Blend`, `Additive` | equivalentes de particula |
| `Alpha-Diffuse`, `Alpha-VertexLit`, `Illumin-Diffuse`, `Unlit-Alpha` | mesmos nomes |
| `CarPaintReflective` / `...Spec` | `Reflect-Diffuse` / `Reflect-BumpSpec` (aproximacao) |
| `Projector Multiply` | `Particle Multiply` |

```powershell
python tools\10_desktop_shaders.py --show       # ve o plano antes de aplicar
python tools\10_desktop_shaders.py --data game\GTS_Data
python tools\10_desktop_shaders.py --data game\GTS_Data --revert   # backups .gles
```

Os shaders de UI do NGUI (`Unlit - Transparent Colored`, `Unlit/Transparent`,
`Hidden/Unlit/...`) **nao** entram no mapeamento seguro: troca-los por
`UI-Unlit-Transparent` faz o texto do menu sumir (foi testado com `--all`).
Eles continuam com o shader original e imprimem aviso no log, mas o texto
renderiza normalmente - inclusive com o MSAA ligado.

### O que ainda aparece

- **Quads brancos/rosados** perto do caminhao: sao malhas de detalhe que usam
  shaders customizados sem equivalente desktop (o shader cai no default). Sao
  poucos objetos e nao afetam o jogo.
- **Car paint sem reflexo**: no desktop os shaders `Reflect-*` ficam brancos, por
  isso o `15` os troca por `Normal-Diffuse` (cor chapada). O visual fica
  proximo, mas sem o reflexo do original GLES. Um rebuild no editor resolveria.
- **Materiais com alfa em shader opaco** (5 restantes): o `14_audit_mats.py`
  lista; o `13_fix_alpha_mats.py` corrige os que tem recorte/transparencia.

---

## 6. Anti-serrilhado (MSAA)

O jogo foi feito para telas pequenas; em 1366x768+ as bordas ficam serrilhadas.
O Unity 4 guarda o MSAA em `QualitySettings.antiAliasing` (0/2/4/8). O
`tools/08_antialias.py` grava o valor em **todos** os niveis de qualidade, para
nao depender de qual nivel o jogo escolheu.

```powershell
python tools\08_antialias.py --show              # le o valor atual
python tools\08_antialias.py --samples 8
python tools\08_antialias.py --samples 4
```

Efeito medido no showroom: 4x muda 0,84% dos pixels (justamente as bordas) e
reduz ~6% da energia de borda. E sutil porque o jogo quase nao tem geometria de
alto contraste, mas o serrilhado dos vidros, grades e rodas melhora. 8x custa
mais GPU e o ganho visual sobre 4x e pequeno.

O MSAA tambem esta no painel (aba **Desempenho**, combo "MSAA") e o perfil
"Equilibrado" do `05_tune.py` desliga o AA - por isso o build nativo roda o
`08` **depois** do `05` e reaplica o valor escolhido.

---

## 7. Pipeline completo

```powershell
python make.py --native --aa 4     # extrai, inventaria, perfis, FPS, assets e monta game\
python make.py --skip-extract --native
```

Ou passo a passo:

```powershell
python tools\01_extract.py
python tools\05_tune.py --profile balanced
python tools\06_patch_fps.py --fps 120
python tools\11_build_native.py --aa 4
```

Distribuicao no Windows: `packaging\windows\make_bundle.ps1` monta
`release\GTS-Port-Windows\` com `GTS.exe`, `GTS_Data`, painel e configs.

---

## 8. Limitacoes conhecidas

| Item | Situacao |
|---|---|
| Quads sem shader customizado | cosmetico, poucos objetos |
| Car paint / vidro | aproximados por `Reflect-*` |
| Avisos de shader de UI no log | inofensivos, UI renderiza |
| `TypeLoadException: AndroidJavaClass` / `Facebook.AndroidFacebook` | codigo Android-only nunca chamado no desktop |
| Unity Ads "Platform not supported" | sem anuncios no desktop |
| Linux | a montagem roda igual, mas os shaders precisam ser recompilados para GL; nao testado (a AppImage tem de ser gerada no Linux) |
| Fidelidade 100% | exige recompilar no editor licenciado (ver secao 9) |

---

## 9. Se um dia houver editor licenciado

O transplante de shaders e uma aproximacao. Um rebuild no Unity 4.6.8f1
geraria os shaders exatos, DXT/BC para as texturas e os lightmaps corretos.
Para isso o editor precisa estar ativado, e a ativacao 4.x nesta maquina falha:

```
Error: Peer certificate cannot be authenticated with known CA certificates
for https://license.unity3d.com/update/start?tx_id=...
```

E TLS/CA antigo do Unity 4.6. As saidas sao: login pela GUI do editor, ou
gerar o `.alf` e enviar em https://license.unity3d.com/manual para receber o
`.ulf`. Sem licenca, a via nativa deste repositorio (player do PlaybackEngine
+ dados convertidos) e o melhor resultado possivel - e ja roda o jogo.
