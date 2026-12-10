# Grand Truck Simulator — port nativo para Windows (e Linux via Wine)

**Status: em desenvolvimento ativo** — última atualização: 09/12/2026

[![status](https://img.shields.io/badge/status-em%20desenvolvimento-orange)](#-status-do-projeto)
[![unity](https://img.shields.io/badge/Unity-4.6.8f1-black)](https://unity.com)
[![windows](https://img.shields.io/badge/Windows-x64%20nativo-2ea44f)](#-baixar)
[![linux](https://img.shields.io/badge/Linux-AppImage%20via%20Wine-yellow)](#-baixar)
[![licença](https://img.shields.io/badge/código-MIT-blue)](LICENSE)

Este repositório converte o APK **`grand-truck-simulator-1-13.apk`**
(Unity **4.6.8f1**, Mono, Android/GLES 2.0) em um **executável nativo de
Windows x64**, rodando no player Unity com **Direct3D 11** — sem BlueStacks, WSA,
Waydroid ou qualquer emulador.

O APK traz os dados e o código CIL; o que falta é o *player* da plataforma. A
instalação do Unity 4.6.8f1 inclui o player x64 já compilado, e o projeto ensina
os dados Android a rodar nele: troca de plataforma, texturas ETC → RGB, shaders
GLES → desktop, correção de materiais e configuração de teclado/qualidade.

Além do port, o repositório distribui o **toolkit** que faz a conversão:
remapeamento de teclado, perfis de qualidade, remoção do limite de FPS, MSAA,
extração/exportação de assets, auditoria e correção de materiais, e um painel
gráfico em `.exe`.

> **O que este repositório NÃO é:** não é um fork do jogo, não contém os assets
> da Pulsar e não é um emulador de Android. É uma ferramenta que monta o port a
> partir de **uma cópia legal do APK que você fornece**.

![Jogo rodando nativo](docs/nativo.png)

*O jogo rodando em `game/GTS.exe` — player Unity 4.6.8f1 x64, D3D11, 1366×768.
O overlay do canto é do MSI Afterburner; texto e caminhão são renderizados pelo
player nativo, com as texturas convertidas do APK.*

![Painel de controle](docs/screenshot.png)

---

## 🚦 Status do projeto

O port **funciona e é jogável**, mas ainda tem pontas soltas — é um projeto em
desenvolvimento, não um lançamento. O build limpo mais recente foi validado
(showroom com o caminhão texturizado, UI/NGUI intacta, sem magenta no log).

| Área | Estado | Observação |
|---|---|---|
| Player Windows nativo (`GTS.exe`) | ✅ pronto | Unity 4.6.8f1 x64, D3D11, ~120 FPS numa GTX 1060 |
| Texturas Android (`ETC_RGB4`) no D3D | ✅ pronto | 85 texturas convertidas para RGB24 com mipmaps |
| Shaders GLES → desktop | ✅ pronto | mapeamento seguro + repoint para os shaders embutidos do desktop |
| Teclado (W/S, setas, A/D, R/E/C/H/L/K/M/P/T/X) | ✅ pronto | mapa configurável em `config/keymap.json` |
| Anti-aliasing (MSAA 2x/4x/8x) | ✅ pronto | aba **Desempenho** do painel |
| Correção de materiais do mundo | ✅ pronto | grama, 6 asfalto, skidmarks, água |
| Correção de alfa (folhagem/vidro) | ✅ pronto | arco de árvores e vidro do caminhão |
| Repoint de 58 materiais p/ shaders desktop | ✅ pronto | corrige caminhão/skydome brancos (passo `8b`) |
| Auditoria de materiais | ✅ pronto | 5.199 renderers, 144 materiais, 46 alertas |
| **Ciclo dia/noite travado à noite** | ⚠️ **bug confirmado** | o save sempre volta para `degrees ≈ 0`; o sol não anda |
| 5 materiais com alfa em shader opaco | 🚧 em andamento | `PeterbiltChrome`, interiores Scavia/Actros |
| Artefatos de terreno a distância | 🚧 em andamento | manchas arco-íris e faixas verde/preto |
| Texturas do posto e 3ª pessoa | 🚧 em andamento | reportadas com print; ainda não reproduzidas |
| Modo gráfico realista (opcional) | 🚧 planejado | padrão continua o visual original |
| Retrovisores no modo realista | 🚧 planejado | só depois do modo realista |
| Qualidade/upscale das texturas | 🚧 planejado | conversão de formato já feita; upscale não |
| AppImage Linux jogável | 🚧 em construção | Unity 4.6 não tem player Linux; só via Wine |

### Novidades desta rodada

- **`tools/15_fix_shader_refs.py`** (passo `8b` do build): 58 materiais
  (25 em `sharedassets1`, 33 em `sharedassets2`) passaram a apontar
  `m_Shader` **direto** para o shader em `Resources/unity_builtin_extra`.
  Isso corrigiu o tanque/caminhão e o skydome que apareciam como bloco branco.
- **`tools/14_audit_mats.py`**: lê todos os renderers e classifica materiais
  suspeitos (alfa em opaco, shader não-desktop, textura ausente).
- **Gravação atômica** dos assets com fechamento do reader do UnityPy antes do
  `replace` — fim do `PermissionError [WinError 5/32]`.
- **Build limpo reprodutível** validado de ponta a ponta.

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

# 0. dependências
pip install -r requirements.txt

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

O `11_build_native.py` já aplica, em sequência, **tudo** o que o port precisa.
Um comando só, resultado reprodutível.

### O que o build faz (9 passos + `8b`)

| Passo | O que faz | Script |
|---|---|---|
| `1` | copia `work/Data` → `game/GTS_Data` (≈331 arquivos) | — |
| `1b` | reaplica o mapa de teclado | `04_keymap.py` |
| `2` | troca `UnityEngine.dll` e `Mono/` pelos do player desktop | — |
| `3` | troca `unity default resources` e `unity_builtin_extra` | — |
| `4` | reescreve o *build target* Android (13) → StandaloneWindows64 (19) | — |
| `5` | converte texturas `ETC_RGB4` → `RGB24` com mipmaps | `07_desktopize.py` |
| `6` | transpõe shaders GLES por equivalentes desktop seguros | `10_desktop_shaders.py` |
| `7` | corrige os 9 materiais do mundo (grama/asfalto/água) | `12_fix_world.py` |
| `8` | corrige materiais com textura alfa em shader opaco | `13_fix_alpha_mats.py` |
| **`8b`** | **aponta 58 materiais para os shaders embutidos do desktop** | **`15_fix_shader_refs.py`** |
| `9` | liga MSAA (2x/4x/8x) nas QualitySettings | `08_antialias.py` |

Detalhes de header, offsets e limitações: [docs/BUILD.md](docs/BUILD.md).

---

## ⌨️ Teclas padrão

O mapa completo está em `config/keymap.json`. Padrão de fábrica do port:

| Ação | Tecla |
|---|---|
| Acelerar | `W` ou `↑` |
| Frear / ré | `S` / `↓` (ré também `R`) |
| Virar | `A` / `D` ou `←` / `→` |
| Ligar/desligar motor | `E` |
| Buzina | `H` |
| Câmera (1ª/3ª pessoa) | `C` |
| Faróis | `L` |
| Farol alto | `K` |
| Mapa/GPS | `M` |
| Pausa | `P` |
| Engatar/desengatar reboque | `T` |
| Cruise control | `X` |

O jogo também aceita controle (joystick) nos botões mapeados no JSON.

---

## 🎮 Qualidade e desempenho

| Perfil | Luzes | Sombras | Uso |
|---|---|---|---|
| `performance` | 4 | curtas | máquinas fracas |
| `balanced` | 8 | médias | padrão |
| `quality` | 16 | longas | máquinas fortes |

```powershell
python tools\05_tune.py --profile performance
python tools\05_tune.py --profile quality
python tools\08_antialias.py --samples 8   # MSAA 8x no build já montado
python tools\06_patch_fps.py --fps 144     # remove o cap de 25/32 FPS
```

O limite de FPS original (25/32) é um patch de IL em
`Assembly-UnityScript.dll`; o `06_patch_fps.py` troca a constante. Não mexa no
`.dll` à mão.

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

Formato: `"Ação": {"positive": "tecla", "alt_positive": "tecla alternativa"}`.
O passo `1b` do build reaplica o arquivo automaticamente, então a mudança não se
perde. Deixe um slot de fora para limpar o binding.

### Corrigir/ajustar uma textura

1. Descubra qual material usa a textura:

   ```powershell
   python tools\03_export_assets.py --types textures
   python tools\14_audit_mats.py --data game\GTS_Data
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
| Detalhe/emissivo (faróis, painel) | `Illumin-Diffuse` |
| Partícula aditiva (luzes de trânsito) | `Particle Add` |

```powershell
python tools\12_fix_world.py --show         # lista o que será corrigido
python tools\13_fix_alpha_mats.py --show    # materiais opacos com textura transparente
python tools\14_audit_mats.py --data game\GTS_Data
python tools\15_fix_shader_refs.py --show   # shaders apontando p/ objetos locais

python tools\12_fix_world.py --data game\GTS_Data
python tools\13_fix_alpha_mats.py --data game\GTS_Data
python tools\15_fix_shader_refs.py --data game\GTS_Data
```

Cada script cria backup (`.world`, `.alpha`, `.shref`) e aceita `--revert`.

### Por que às vezes o shader precisa ser "reapontado" (script 15)

Trocar só o `m_Script` do shader não basta: o campo `m_Dependencies` continua
apontando para objetos locais (materiais) que não existem no player desktop e o
D3D11 invalida o shader — o objeto aparece **branco** (foi o que acontecia com o
caminhão e o skydome).

A solução é o material apontar `m_Shader` **direto** para o shader de
`Resources/unity_builtin_extra`, usando `m_FileID = índice_externo + 1` (no
projeto, `3`) e `m_PathID` do shader embutido:

| Shader embutido | `m_PathID` |
|---|---|
| `Normal-Diffuse` | 7 |
| `Illumin-Diffuse` | 10 |
| `Reflect-Diffuse` | 20 |
| `Reflect-BumpSpec` | 23 |
| `Alpha-Diffuse` | 30 |
| `Alpha-VertexLit` | 34 |
| `AlphaTest-Diffuse` | 51 |
| `Particle Add` | 200 |
| `Mobile-VertexLit` | 10701 |
| `Mobile-Diffuse` | 10703 |
| `Unlit-Alpha` | 10750 |

No desktop D3D11, os shaders `Reflect-*`/`CarPaintReflective*` renderizam
**branco**; por isso o `15_fix_shader_refs.py` os converte para `Normal-Diffuse`
(os cubemaps do APK são válidos — o problema é o shader).

### Auditar o que ainda está suspeito

```powershell
python tools\14_audit_mats.py --data game\GTS_Data --json "%TEMP%\gts_mat.json"
```

Ele imprime categorias como:

- `ALFA-EM-OPACO(45%)` — textura tem alfa mas o shader é opaco (corrigível com `13`);
- `SHADER-NAO-DESKTOP` — shader `Mobile-*`/`Unlit` (muitos existem no desktop,
  então confira visualmente antes de tratar como bug);
- textura ausente / `_MainTex` vazio.

### Hora do dia (bug conhecido e como contornar)

O jogo guarda o ângulo do sol em `PlayerPrefs` (`degrees`). O `SunManager` do
menu tem `degrees ≈ 0` e `rotSpeed ≈ 0`, então o `SaveManager` grava `0` ao
entrar no nível e o jogo **fica de noite para sempre**.

Contorno manual (Windows): com o jogo **fechado**, grave `55.5` em:

```powershell
# 0x425E0000 = float 55.5
Set-ItemProperty "HKCU:\Software\Pulsar\Grand Truck Simulator" `
  -Name "degrees_h2631614722" -Value 0x425E0000 -Type DWord
```

Isso **não resolve de forma definitiva**: ao clicar em *Drive*, o `SaveManager`
grava de volta o valor do `SunManager` do menu (~0) e o jogo volta à noite
(testado). A correção real é editar o `degrees` serializado do `SunManager` do
menu — está no roadmap. Apagar a chave também não basta: o jogo volta a gravar o
valor do menu.

### Mexer no painel gráfico

- `app/gts_gui.py` — interface Tk (abas: Controles, Desempenho, Ferramentas, Registro)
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

Depois encaixe no `11_build_native.py` para que o fix entre em todo build.

### Regras de ouro (aprendidas na dor)

- **Nunca** grave assets com o `GTS.exe` aberto: o arquivo fica em uso e a
  gravação trunca (já aconteceu — `sharedassets1.assets` caiu para 4 KB e o jogo
  ficou magenta). Os scripts abortam e gravam de forma atômica.
- Sempre faça backup antes (`.orig`, `.world`, `.alpha`, `.shref`) — é o que o
  botão **Restaurar padrão** usa.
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
5. reescreve o *build target* Android (13) → StandaloneWindows64 (19) em cada
   arquivo serializado;
6. converte as texturas `ETC_RGB4` → `RGB24` com mipmaps;
7. transpõe shaders GLES por equivalentes desktop já compilados (modo seguro);
8. corrige materiais do mundo, materiais com alfa e reaponta 58 materiais para
   os shaders embutidos;
9. liga MSAA (2x/4x/8x).

### Por que o build target importa

O header de cada `.assets` tem um campo de plataforma. O player Windows recusa
carregar dados marcados como Android; o passo `4` reescreve esse campo em todos
os 275 arquivos serializados. As DLLs CIL são as mesmas — só o player muda.

### Texturas

O APK usa `ETC_RGB4` (formato comprimido de GPU móvel), que o D3D11 não lê. O
passo `5` decodifica o ETC e regrava como `RGB24` com a cadeia de mipmaps
preservada. As texturas que já estão em `RGBA32`/`ARGB32` passam intactas.

### Shaders e materiais

Shaders do APK são compilados para GLES; o player Windows não usa. Duas coisas
são necessárias:

1. o **shader** precisa existir compilado para D3D11 — vem do
   `unity_builtin_extra` desktop do Unity 4.6.8f1;
2. o **material** precisa apontar para ele de forma válida — `m_Shader` direto
   para o objeto embutido, por causa do problema de `m_Dependencies` descrito
   acima.

Sem o passo `8b`, materiais com `Reflect-*`/`CarPaint*` renderizam branco no
D3D11 (mesmo com o shader transplantado). Com ele, o caminhão e o céu voltam ao
normal.

### Save e PlayerPrefs

No Windows, o jogo grava em:

```
HKCU\Software\Pulsar\Grand Truck Simulator
```

As chaves têm um hash no nome (ex.: `degrees_h2631614722`,
`truck4PosX_h2765173118`). `SetInt` grava DWORD inteiro; `SetFloat` grava os
bits IEEE-754 do float. É por isso que `degrees = 0xA0000000` significa
`-1.08e-19` (noite) e `0x425E0000` significa `55.5` (dia).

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
    14_audit_mats.py           audita materiais/renderers e gera JSON
    15_fix_shader_refs.py      reaponta materiais p/ shaders embutidos desktop
    lib_unity4.py              helpers UnityPy compartilhados
  config/                      keymap.json, playerprefs.json, asset_inventory.json
  packaging/windows/           bundle portátil + zip
  packaging/linux/             AppImage
  docs/BUILD.md                o passo do player/Unity, em detalhe
  docs/MODDING.md              receitas para alterar o port
  docs/releases/               notas de versão
```

`apk/`, `work/`, `game/`, `dist/` e `release/` são gerados e **não** vão para o
Git (veja `.gitignore`).

---

## 📚 Documentação

- [docs/BUILD.md](docs/BUILD.md) — build nativo passo a passo, headers, offsets
- [docs/MODDING.md](docs/MODDING.md) — como alterar teclas, texturas, shaders,
  materiais, FPS, hora do dia e o painel
- [docs/releases/v0.2.0.md](docs/releases/v0.2.0.md) — notas atuais (shaders,
  auditoria, bug dia/noite)
- [docs/releases/v0.1.0.md](docs/releases/v0.1.0.md) — notas da primeira release
- [ESTADO_PROJETO.txt](ESTADO_PROJETO.txt) — handoff completo: decisões,
  experimentos, o que está quebrado e qual é o próximo passo

---

## ⚠️ Limitações conhecidas

- **Ciclo dia/noite travado**: o sol começa em ~0 e não avança; o save sobrescreve
  o `degrees` a cada entrada no nível. É o bug visual mais impactante hoje
  (deixa tudo escuro). Diagnóstico e contorno em
  [Hora do dia](#hora-do-dia-bug-conhecido-e-como-contornar).
- **5 materiais com alfa em shader opaco**: `PeterbiltChrome` (45%),
  `interiorScavia360` (23%), `interiorScavia360Chasis`, `interiorScavia580`,
  `interiorActros` (31%). Podem sair chapados/opacos.
- **41 materiais ainda em shaders `Mobile-*`/`Unlit`** do APK. Eles existem no
  desktop; o alerta do auditor é conservador, mas falta conferir um a um.
- **Artefatos de terreno a distância**: manchas arco-íris e faixas verde/preto
  nas bordas de estrada ainda não foram zeradas.
- **Posto de combustível e visão em 3ª pessoa**: reportados com print, mas o
  print não chegou ao desenvolvimento; ainda não reproduzidos.
- **AppImage jogável**: o Unity 4.6 não tem player Linux. O caminho realista é
  empacotar o build Windows + Wine dentro do AppImage (compatibilidade, não
  emulação). O script está em `packaging/linux/build_appimage.sh` com esse modo
  experimental (`GTS_WITH_GAME=1`); ainda não há binário publicado.
- **Retrovisores** e **modo realista** ainda não implementados.
- **Avisos não fatais** no `player.log`: `Unlit/Transparent*` do NGUI,
  fallbacks `Reflective/*`, `AndroidJavaClass`/`Facebook` e Unity Ads. Nenhum
  afeta o jogo.
- Sem suporte a multiplayer (depende dos serviços da Pulsar).

## 🗺️ Roadmap

- [x] Player Windows nativo + texturas + teclado + MSAA
- [x] Correção dos materiais do mundo
- [x] Correção de folhagem (arco) e vidro
- [x] Repoint de shaders para os embutidos do desktop (caminhão/skydome)
- [x] Auditoria de materiais (`14_audit_mats.py`)
- [ ] Resolver o ciclo dia/noite (patch do `SunManager` do menu)
- [ ] Tratar os 5 materiais com alfa em opaco
- [ ] Zerar os artefatos de terreno a distância
- [ ] Reproduzir/corrigir posto e 3ª pessoa
- [ ] Modo gráfico realista opcional (texturas HD, AA, iluminação)
- [ ] Retrovisores funcionais no modo realista
- [ ] Upscale/qualidade das texturas
- [ ] AppImage Linux (via Wine) publicada
- [ ] Releases automatizadas pelo GitHub Actions

---

## ❓ Perguntas frequentes / solução de problemas

**O jogo abre preto ou escuro.**
É o bug de hora do dia (acima). Não é problema de textura nem de GPU.

**Aparece magenta em tudo.**
Algum `sharedassets*.assets` foi truncado (quase sempre por rodar ferramenta com
o jogo aberto). Confira o tamanho (~77 MB o `sharedassets1.assets`) e restaure
do backup `.world`/`.alpha`/`.shref`, depois reaplique com o jogo fechado.

**"Shader Unsupported" no `player.log`.**
Ponteiro de shader inválido ou asset truncado. Rode `15_fix_shader_refs.py` e
confira o tamanho dos assets.

**O caminhão está branco/chapado.**
Rode `15_fix_shader_refs.py --data game\GTS_Data` (com o jogo fechado). É o
problema de `m_Dependencies`.

**Não consigo gravar os assets.**
Feche o `GTS.exe`: `Get-Process GTS | Stop-Process -Force`. Os scripts recusam
gravar com o jogo aberto de propósito.

**Qual é o FPS?**
~120 FPS numa GTX 1060 em 1366×768 com MSAA 4x. O cap original de 25/32 FPS é
removido pelo `06_patch_fps.py`.

---

## ⚖️ Licença e escopo

O **código** deste repositório é MIT (veja [LICENSE](LICENSE)).

Os assets, marcas e a lógica do jogo pertencem à **Pulsar** (Grand Truck
Simulator). Este repositório **não distribui o jogo**: ele contém ferramentas
que manipulam uma cópia local que **você** fornece. Use apenas com uma cópia
legal do APK.

*Projeto de fã, sem vínculo com a Pulsar. Não abra issues pedindo o APK ou os
assets — eles não serão distribuídos.*
