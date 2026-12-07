# Grand Truck Simulator — port nativo para Windows e Linux

**Status: em desenvolvimento ativo** — última atualização: 07/12/2026

[![status](https://img.shields.io/badge/status-em%20desenvolvimento-orange)](#-status-do-projeto)
[![unity](https://img.shields.io/badge/Unity-4.6.8f1-black)](https://unity.com)
[![windows](https://img.shields.io/badge/Windows-x64%20nativo-2ea44f)](#-baixar)
[![linux](https://img.shields.io/badge/Linux-AppImage%20em%20constru%C3%A7%C3%A3o-yellow)](#-baixar)
[![licença](https://img.shields.io/badge/c%C3%B3digo-MIT-blue)](LICENSE)

Este repositório leva o APK `grand-truck-simulator-1-13.apk`
(Unity **4.6.8f1**, Mono, Android/GLES 2.0) para **desktop nativo** — sem
BlueStacks, WSA ou qualquer emulador. O jogo roda no player Unity x64 do
Windows com D3D11, com as texturas, shaders e materiais convertidos do Android.

Além do port, o repositório traz o **toolkit** que faz a conversão: remapeamento
de teclado, perfis de qualidade, remoção do limite de FPS, MSAA, extração e
exportação de assets, correção de materiais quebrados e um painel gráfico em
`.exe`.

![Jogo rodando nativo](docs/nativo.png)

*O jogo rodando em `game/GTS.exe` — player Unity 4.6.8f1 x64, D3D11, 1366×768.
O overlay do canto é do MSI Afterburner; texto e caminhão são renderizados pelo
player nativo, com as texturas convertidas do APK.*

![Painel de controle](docs/screenshot.png)

---

## 🚦 Status do projeto

O port **funciona e é jogável**, mas ainda tem pontas soltas — é um projeto em
desenvolvimento, não um lançamento. O que está pronto e o que falta:

| Área | Estado | Observação |
|---|---|---|
| Player Windows nativo (`GTS.exe`) | ✅ pronto | Unity 4.6.8f1 x64, D3D11, ~120 FPS numa GTX 1060 |
| Texturas Android (`ETC_RGB4`) no D3D | ✅ pronto | 85 texturas convertidas para RGB24 com mipmaps |
| Shaders GLES → desktop | ✅ pronto | mapeamento seguro para os shaders que a cena usa |
| Teclado (W acelera, setas, C/E/H/L/K/M/P/T/X) | ✅ pronto | mapa configurável em `config/keymap.json` |
| Anti-aliasing (MSAA 2x/4x/8x) | ✅ pronto | aba **Desempenho** do painel |
| Correção de materiais do mundo | ✅ pronto | grama, 6 asfalto, skidmarks, água |
| Correção de alfa (folhagem/vidro) | ✅ pronto | arco de árvores e vidro do caminhão |
| Algumas texturas ainda erradas (posto, 3ª pessoa) | 🚧 em andamento | mapeando material por material |
| Modo gráfico realista (opcional) | 🚧 planejado | padrão continua o visual original |
| Retrovisores no modo realista | 🚧 planejado | só depois do modo realista |
| AppImage Linux jogável | 🚧 em construção | precisa de player Linux (ver [limitações](#-limitações-conhecidas)) |

A escuridão em certas capturas **não é bug**: o save do jogo estava de noite. O
`SunManager` guarda o ângulo do sol em `PlayerPrefs` (`degrees`).

---

## 📦 Baixar

Os binários ficam na aba **[Releases](../../releases)**:

| Arquivo | O que é | Estado |
|---|---|---|
| `GTS-Desktop.exe` | painel gráfico (controles, desempenho, ferramentas) | ✅ |
| `GTS-Port-Toolkit-<versão>.zip` | painel + scripts + config + docs | ✅ |
| `GTS-Port-<versão>-x86_64.AppImage` | painel para Linux | 🚧 |
| `gts-port-<versão>-source.zip` | código-fonte da release | ✅ |

> **Por que o build jogável não está publicado?**
> Os arquivos `GTS_Data/` são os **assets originais do jogo**, que é pago e
> pertence à Pulsar. Publicá-los aqui seria redistribuir o jogo. O que este
> repositório distribui é a **ferramenta** que monta o port a partir da sua
> própria cópia do APK — o processo leva poucos minutos e está descrito abaixo.
> Se você tem o APK, o resultado é idêntico.

### Requisitos para jogar (Windows)

- Windows 10/11 x64
- GPU com DirectX 11
- O APK original `grand-truck-simulator-1-13.apk`

### Requisitos para montar o port

- Python 3.10+ com `UnityPy`, `Pillow`, `dnfile` (e `pyinstaller` para o `.exe`)
- Unity **4.6.8f1** instalado — instalador oficial:
  <https://beta.unity3d.com/download/UnitySetup-4.6.8.exe>
  (o port usa só o *player* x64 do template; não precisa de licença de editor)

---

## 🚀 Montar o port do zero (5 passos)

```powershell
git clone https://github.com/SavioDesenvolver/gts-desktop-port
cd gts-desktop-port

# 1. extrai o APK (aponte para a sua cópia) e monta o inventário
python tools\01_extract.py --apk "C:\caminho\grand-truck-simulator-1-13.apk"
python tools\02_inventory.py

# 2. perfil de qualidade + teclado + sem cap de FPS
python tools\05_tune.py --profile balanced
python tools\04_keymap.py apply config\keymap.json
python tools\06_patch_fps.py --dll work\Data\Managed\Assembly-UnityScript.dll --fps 120

# 3. monta o player nativo em game\  (exige Unity 4.6.8f1 em C:\Users\<voce>\Unity46)
python tools\11_build_native.py --aa 4

# 4. joga
game\GTS.exe
```

O `11_build_native.py` já aplica, em sequência: teclado, DLLs/Mono desktop,
recursos internos do Unity, troca do *build target* Android (13) →
StandaloneWindows64 (19), conversão de texturas ETC_RGB4 → RGB24, mapeamento de
shaders, correção dos materiais do mundo (`12_fix_world.py`) e das texturas com
alfa (`13_fix_alpha_mats.py`). Um comando só, resultado reprodutível.

Detalhes de header, offsets e limitações: [docs/BUILD.md](docs/BUILD.md).

---

## 🛠️ Como você mesmo pode fazer as mudanças

Todo o port é feito por scripts Python que leem e gravam os arquivos serializados
do Unity com **UnityPy**. Não existe projeto Unity, não precisa do editor
licenciado: você edita os dados, roda o build e testa. Guia completo com receitas:
**[docs/MODDING.md](docs/MODDING.md)**. Resumo:

### Trocar teclas

O mapa fica em `config/keymap.json`. Depois de editar:

```powershell
python tools\04_keymap.py apply config\keymap.json
python tools\04_keymap.py show         # confere o que ficou gravado
python tools\11_build_native.py        # reaplica no build do jogo
```

Formato: `"Ação": {"positive": "tecla", "alt": "tecla alternativa"}`. O passo
`1b` do build reaplica o arquivo automaticamente, então a mudança não se perde.

### Corrigir/ajustar uma textura

1. Descubra qual material usa a textura:

   ```powershell
   python tools\03_export_assets.py --types textures
   python tools\13_fix_alpha_mats.py --show   # acha material opaco com textura alfa
   ```

2. Edite o PNG em `desktop\Assets\Extracted\Textures\`.

3. Reimporte com o script de materiais (padrão em `tools\12_fix_world.py`:
   troca de shader + `_MainTex`) — ou grave a textura de volta com UnityPy.

### Consertar um material quebrado

Os erros visuais quase sempre são **material com shader errado para o tipo de
textura**, não a textura em si. O padrão usado no projeto:

| Situação | Shader |
|---|---|
| Textura opaca normal | `Normal-Diffuse` |
| Textura com alfa e recorte (folhagem, cerca) | `AlphaTest-Diffuse` |
| Textura com transparência real (vidro, fumaça) | `Alpha-VertexLit` ou `Alpha-Diffuse` |
| Decalque no chão (marcas de pneu) | `Alpha-Diffuse` |

```powershell
python tools\12_fix_world.py --show      # lista o que será corrigido
python tools\13_fix_alpha_mats.py --show # materiais opacos com textura transparente
python tools\12_fix_world.py --data game\GTS_Data
python tools\13_fix_alpha_mats.py --data game\GTS_Data
```

Cada script cria backup (`.world`, `.alpha`) e aceita `--revert`.

### Mudar FPS, luzes, sombras e MSAA

```powershell
python tools\05_tune.py --profile performance    # 4 luzes, sombras curtas
python tools\05_tune.py --profile quality        # 16 luzes, sombras longas
python tools\08_antialias.py --samples 8         # MSAA 8x no build já montado
python tools\06_patch_fps.py --fps 144           # remove o cap de 25/32 FPS
```

### Mexer no painel gráfico

- `app/gts_gui.py` — interface Tk (4 abas: Controles, Desempenho, Ferramentas, Registro)
- `app/gts_core.py` — operações; chama os scripts de `tools/` por nome
- `app/build_exe.py` — empacota com PyInstaller em `dist\GTS Desktop.exe`

Para adicionar um botão novo: crie a ação em `gts_core.py` e chame no `gts_gui.py`.
Para publicar: `powershell -File packaging\windows\make_bundle.ps1`.

### Criar um script de correção novo

Copie a estrutura de `tools/12_fix_world.py`:

```python
from lib_unity4 import assert_game_closed, save_serialized

def run(data_dir, dry_run=False):
    ...
    assert_game_closed()          # nunca grave com o jogo aberto
    save_serialized(sf, original) # gravação atômica
```

Depois encaixe no `11_build_native.py` (passo `7/9` ou `8/9`) para que o fix
entre em todo build.

### Regras de ouro (aprendidas na dor)

- **Nunca** grave assets com o `GTS.exe` aberto: o arquivo fica em uso e a
  gravação trunca (já aconteceu — `sharedassets1.assets` caiu para 4 KB e o jogo
  ficou magenta). Os scripts agora abortam e gravam de forma atômica.
- Sempre faça backup antes (`.orig`, `.world`, `.alpha`) — é o que o botão
  **Restaurar padrão** usa.
- **Não** edite cenas (`level0`, `level1`…) com `save_typetree`: quebra o arquivo.
  Corrija materiais em `sharedassets*.assets`.
- **Não** use `10_desktop_shaders.py --all` nem `--ui`: o `--ui` quebra textos e
  ícones do NGUI (caixas pretas). O modo seguro é o padrão.
- `Shader Unsupported: ''` no `player.log` = ponteiro de shader inválido **ou**
  asset truncado. Confira o tamanho do `sharedassets1.assets` (~77 MB).

---

## 🧱 Como o port funciona (resumo técnico)

O Unity separa **dados** (`GTS_Data/`) de **player** (`GTS.exe`). O APK traz os
dados e as DLLs CIL (independentes de plataforma), mas o player dele é ARM. A
instalação do Unity 4.6.8f1 inclui o player x64 em
`Data/PlaybackEngines/windowsstandalonesupport/` — e esse binário não exige
licença de editor.

`tools/11_build_native.py` junta as duas metades:

1. copia `work/Data` → `game/GTS_Data`;
2. aplica o mapa de teclado;
3. troca `Managed/UnityEngine.dll` e `Mono/` pelos do template desktop;
4. troca `unity default resources` e `unity_builtin_extra`;
5. reescreve o *build target* Android (13) → StandaloneWindows64 (19);
6. converte as texturas `ETC_RGB4` → `RGB24` com mipmaps;
7. transpõe shaders GLES por equivalentes desktop já compilados;
8. corrige materiais do mundo e texturas com alfa;
9. liga MSAA (2x/4x/8x).

---

## 📁 Estrutura

```
gts-port/
  make.py                      pipeline completo
  app/
    gts_gui.py                 painel Tk
    gts_core.py                operações (carrega os tools por nome)
    build_exe.py               PyInstaller -> dist/GTS Desktop.exe
  tools/
    01_extract.py              APK -> work/Data (remonta .splitN, confere header)
    02_inventory.py            inventário JSON de assets
    03_export_assets.py        texturas -> PNG, malhas -> OBJ, áudio, texto
    04_keymap.py               lê/grava os 31 eixos do InputManager
    05_tune.py                 QualitySettings + PlayerSettings + PlayerPrefs
    06_patch_fps.py            patch de IL no cap de FPS
    07_desktopize.py           ETC_RGB4 -> RGB24 com mipmaps
    08_antialias.py            MSAA nas QualitySettings
    09_seed_prefs.py           PlayerPrefs de desktop
    10_desktop_shaders.py      mapeamento de shaders (modo seguro)
    11_build_native.py         monta game/ (player x64 + dados convertidos)
    12_fix_world.py            corrige materiais do mundo
    13_fix_alpha_mats.py       texturas com alfa em shader opaco
    lib_unity4.py              helpers UnityPy compartilhados
  config/                      keymap.json, playerprefs.json, asset_inventory.json
  packaging/windows/           bundle portátil + zip
  packaging/linux/             AppImage
  docs/BUILD.md                o passo do player/Unity, em detalhe
  docs/MODDING.md              receitas para alterar o port
```

`apk/`, `work/`, `game/`, `dist/` e `release/` são gerados e **não** vão para o
Git (veja `.gitignore`).

---

## 📚 Documentação

- [docs/BUILD.md](docs/BUILD.md) — build nativo passo a passo, headers, offsets
- [docs/MODDING.md](docs/MODDING.md) — como alterar teclas, texturas, shaders,
  materiais, FPS e o painel
- [docs/releases/v0.1.0.md](docs/releases/v0.1.0.md) — notas da release atual

---

## ⚠️ Limitações conhecidas

- **AppImage jogável**: o Unity 4.6 não tem player Linux. O caminho realista é
  empacotar o build Windows + Wine dentro do AppImage (compatibilidade, não
  emulação). O script está em `packaging/linux/build_appimage.sh` com esse modo
  experimental (`GTS_WITH_GAME=1`); ainda não há binário publicado.
- **Algumas texturas ainda erradas** (posto de combustível, visão em terceira
  pessoa). São materiais específicos, sendo corrigidos um a um.
- **Avisos não fatais** no `player.log`: `Unlit/Transparent*` do NGUI,
  fallbacks `Reflective/*`, `AndroidJavaClass`/`Facebook` e Unity Ads. Nenhum
  afeta o jogo.
- **Retrovisores** e **modo realista** ainda não implementados.
- Sem suporte a multiplayer (depende dos serviços da Pulsar).

## 🗺️ Roadmap

- [x] Player Windows nativo + texturas + teclado + MSAA
- [x] Correção dos materiais do mundo
- [x] Correção de folhagem (arco) e vidro
- [ ] Zerar as texturas quebradas restantes (posto, 3ª pessoa)
- [ ] Modo gráfico realista opcional (texturas HD, AA, iluminação)
- [ ] Retrovisores funcionais no modo realista
- [ ] Build reprodutível com um comando (`make.py all`)
- [ ] AppImage Linux (via Wine) publicada
- [ ] Releases automatizadas pelo GitHub Actions

---

## ⚖️ Licença e escopo

O **código** deste repositório é MIT (veja [LICENSE](LICENSE)).

Os assets, marcas e a lógica do jogo pertencem à **Pulsar** (Grand Truck
Simulator). Este repositório **não distribui o jogo**: ele contém ferramentas
que manipulam uma cópia local que **você** fornece. Use apenas com uma cópia
legal do APK.

*Projeto de fã, sem vínculo com a Pulsar. Não abra issues pedindo o APK ou os
assets — eles não serão distribuídos.*
