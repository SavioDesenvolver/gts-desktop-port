# Grand Truck Simulator - toolkit de port para desktop

Ferramentas para levar o APK `grand-truck-simulator-1-13.apk` (Unity 4.6.8f1,
Mono, Android/GLES 2.0) para Windows e Linux: remapeamento de teclado, perfis de
desempenho, remocao do limite de FPS, extracao/conversao de assets, anti-serrilhado
e um painel grafico em `.exe` - mais o player nativo que roda o jogo no Windows.

> **Leia isto primeiro.** O *jogo* em si nao vira `.exe`/`.AppImage` apenas
> trocando arquivos: o player e compilado por plataforma pelo Unity. Este
> repositorio monta um **player Windows nativo real** usando o modelo
> `PlaybackEngines/windowsstandalonesupport` do proprio Unity 4.6.8f1
> (sem precisar de licenca do editor) e converte os dados Android:
> texturas ETC_RGB4 -> RGB24 e shaders GLES -> shaders desktop embutidos.
> Detalhes: [docs/BUILD.md](docs/BUILD.md).

![Jogo rodando nativo](docs/nativo.png)

*O jogo rodando em `game/GTS.exe` (player Unity 4.6.8f1 x64, D3D11, 1366x768).
O overlay do canto e do MSI Afterburner; o texto e o caminhao sao renderizados
pelo player nativo, com as texturas convertidas do APK.*

![Painel de controle](docs/screenshot.png)

O painel roda como `dist/GTS Desktop.exe` (66 MB, nao precisa de Python no PC)
e o bundle portatil `release/GTS-Port-Windows/` inclui o painel, os dados do APK,
os assets exportados e - quando o build nativo existe - o proprio jogo
(`game/GTS.exe` + `GTS_Data`).

---

## O que funciona hoje (testado neste APK)

| Recurso | Estado | Evidencia |
|---|---|---|
| Extrair o APK e remontar os `.splitN` | OK | 4 arquivos remontados, `fileSize` do header confere byte a byte |
| Inventario de assets | OK | 275 arquivos serializados, 0 erros de leitura |
| Exportar texturas (inclui ETC1) | OK | 146 `Texture2D` -> 143 PNG (85 eram ETC_RGB4) |
| Exportar malhas | OK | 376 meshes -> OBJ |
| Remapear teclado | OK | 31 eixos editados dentro do `mainData` (escrita + releitura) |
| Perfis de qualidade | OK | `pixelLightCount` 50 -> 4/8/16 conforme perfil |
| Remover limite de FPS | OK | IL `25/32` -> alvo escolhido no `Assembly-UnityScript.dll` |
| PlayerPrefs de desktop | OK | modo teclado, sem cap, resolucao |
| Painel grafico `.exe` | OK | `dist/GTS Desktop.exe` (PyInstaller, sem Python no PC) |
| **Player nativo Windows** | **OK** | `game/GTS.exe` (player 4.6.8f1 x64) roda o jogo com texturas |
| Texturas Android no D3D | OK | 85 texturas ETC_RGB4 -> RGB24 com mipmaps |
| Shaders GLES no D3D | OK (3D) | shaders desktop do `unity_builtin_extra` para Mobile/Alpha/particulas |
| Anti-serrilhado | OK | MSAA 2x/4x/8x nas `QualitySettings` (aba Desempenho) |
| Linux AppImage | PENDENTE | precisa compilar os shaders no Unity/GL do Linux |

O painel e reversivel: todo patch e gravado em `mainData`/DLL com backup
`.orig`, e "Restaurar padrao" devolve o estado do APK.

---

## Como o player nativo e montado

O Unity separa dados (`GTS_Data/`) de player (`GTS.exe`). O APK traz os dados e
as DLLs CIL (independentes de plataforma), mas o player dele e ARM/Android. A
instalacao do Unity 4.6.8f1 inclui o **mesmo** player x64 que qualquer build
Windows usaria, em `Data/PlaybackEngines/windowsstandalonesupport/` - e esse
binario nao precisa de licenca do editor.

`tools/11_build_native.py` junta as duas metades:

1. copia `work/Data` para `game/GTS_Data`;
2. troca `Managed/UnityEngine.dll` e `Mono/` pelos do template desktop;
3. troca `unity default resources` e `unity_builtin_extra`;
4. reescreve o build target de Android (13) para StandaloneWindows64 (19);
5. converte as 85 texturas `ETC_RGB4` para `RGB24` com mipmaps;
6. transplanta shaders GLES por equivalentes desktop ja compilados;
7. liga MSAA 4x nas QualitySettings.

O passo a passo, os detalhes de header e as limitacoes estao em
[docs/BUILD.md](docs/BUILD.md).

---

## Uso rapido

```powershell
# 1. pipeline completo (extrai, inventaria, aplica perfil, exporta assets)
python make.py

# 2. monta o player nativo em game\ (exige Unity 4.6.8f1 instalado)
python tools\11_build_native.py --aa 4

# 3. painel grafico
python app\gts_gui.py

# 4. gerar o executavel do painel
python app\build_exe.py        # -> dist\GTS Desktop.exe
```

O painel abre em 4 abas:

- **Controles** - clique numa caixa e pressione a tecla; conflito entre acoes e
  avisado antes de gravar; salva/carrega layout em `.json`.
- **Desempenho** - Qualidade / Equilibrado / Desempenho / Maximo FPS, alvo de
  FPS, **MSAA (desligado/2x/4x/8x)** e gravacao dos PlayerPrefs.
- **Ferramentas** - extrair APK, inventario, exportar texturas/malhas/tudo,
  restaurar original, iniciar o jogo (se houver build em `game/`).
- **Registro** - saida de cada ferramenta.

### Linha de comando

```powershell
python tools\01_extract.py                       # APK -> work\Data
python tools\02_inventory.py                     # -> config\asset_inventory.json
python tools\03_export_assets.py --types textures,meshes
python tools\04_keymap.py show                   # teclas atuais
python tools\04_keymap.py set "Horn=space" "Cam=v"
python tools\04_keymap.py apply config\keymap.json
python tools\05_tune.py --profile performance
python tools\05_tune.py --show
python tools\06_patch_fps.py --dll work\Data\Managed\Assembly-UnityScript.dll --fps 120
python tools\07_desktopize.py --data game\GTS_Data        # texturas ETC -> RGB
python tools\08_antialias.py --samples 8                  # MSAA
python tools\10_desktop_shaders.py --show                 # mapeamento de shaders
python tools\11_build_native.py --aa 4                    # monta game\GTS.exe
python tools\09_seed_prefs.py                    # grava HKCU\Software\Pulsar\...
python tools\04_keymap.py reset                  # desfaz tudo no mainData
```

### Estado atual de `work/Data`

O pipeline ja foi executado: perfil **Equilibrado** (luzes 50 -> 8, sombras
120 m) e cap de FPS **25/32 -> 120** aplicados aos dados. Os arquivos originais
estao em `mainData.orig` e `Assembly-UnityScript.dll.orig`; "Restaurar padrao"
no painel volta ao estado do APK.

### Empacotar

```powershell
powershell -ExecutionPolicy Bypass -File packaging\windows\make_bundle.ps1
# release\GTS-Port-Windows\            pasta portatil
# release\GTS-Port-Windows-1.0.zip    pronto para copiar
```

No Linux (mesmo codigo, build feito la): `./packaging/linux/build_appimage.sh`.

---

## O que o jogo e (medido, nao suposto)

- Unity **4.6.8f1**, backend Mono, alvo Android, `gles_mode=0` (GLES 2.0).
- 275 arquivos serializados; cenas na ordem: `SplashScreen` -> `level1` ->
  `Menu` -> `Repair`.
- 12.306 `GameObject`, 5.195 `MeshRenderer`, 376 malhas, 146 texturas, 100
  `AudioClip`, 34 shaders, 691 `MonoScript`.
- Texturas: **85 em ETC_RGB4** (formato so de GPU movel), 45 RGBA4444, 9 ARGB32,
  5 RGBA32, 1 RGB565, 1 Alpha8.
- `QualitySettings`: 3 niveis (`VToLow`, `VToMed`, `VToHi`), todos com
  **`pixelLightCount = 50`** - caro em qualquer GPU de desktop.
- `MenuManager` forca `Application.targetFrameRate = 25` (com `limitedFPS=1`) ou
  `32`; o modo multiplayer usa 60.
- O jogo **ja tem** um esquema de teclado completo no `InputManager`
  (`Accel`=up/w, `Brake`=down/s, setas/A-D, `Engine`=e, `Horn`=h, `Cam`=c,
  `Lights`=l, `HighBeam`=k, `Map`=m, `Pause`=p, `Trailer`=t, `Cruise Control`=x)
  e um flag `pcVersion` que desliga os controles de toque.

## Estrutura

```
gts-port/
  make.py                  pipeline completo
  app/
    gts_core.py            operacoes (carrega os tools por nome)
    gts_gui.py             painel Tk
    build_exe.py           PyInstaller -> dist/GTS Desktop.exe
    gts.ico                icone gerado
  tools/
    01_extract.py          APK -> work/Data (remonta .splitN + checa header)
    02_inventory.py        inventario JSON de assets
    03_export_assets.py    texturas->PNG, malhas->OBJ, audio, texto
    04_keymap.py           ler/gravar os 31 eixos do InputManager
    05_tune.py             QualitySettings + PlayerSettings + PlayerPrefs
    06_patch_fps.py        patch de IL no cap de FPS
    07_desktopize.py       ETC_RGB4 -> RGB24 (texturas) com backup
    08_antialias.py        MSAA 0/2/4/8 nas QualitySettings
    09_seed_prefs.py       PlayerPrefs (registro no Windows, ~/.config no Linux)
    10_desktop_shaders.py  shaders GLES -> shaders desktop do Unity
    11_build_native.py     monta game/ (player x64 + dados convertidos)
    lib_unity4.py          helpers UnityPy compartilhados
  config/                  keymap.json, playerprefs.json, asset_inventory.json
  work/Data/               dados do jogo (gerado)
  desktop/Assets/          Extracted (assets convertidos) + scripts do build
  packaging/windows/       bundle portatil + zip
  packaging/linux/         AppImage
  docs/BUILD.md            o passo que exige Unity 4.6.8f1
```

## Requisitos

- Python 3.10+ com `UnityPy`, `Pillow`, `dnfile` (e `pyinstaller` para o exe).
- O APK original (nao esta versionado).
- Para gerar o player: Unity **4.6.8f1** (ver docs/BUILD.md).

## Licenca / escopo

Codigo de ferramenta apenas. Os assets e a logica do jogo pertencem aos seus
donos (Pulsar); este repositorio nao distribui o jogo, so manipula uma copia
local que voce fornece.
