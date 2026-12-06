# O passo que falta: o player nativo

Este documento explica, sem rodeios, porque o APK nao se transforma em `.exe` /
`.AppImage` trocando arquivos, e o que exatamente precisa ser feito para fechar
o port.

## 1. O que os dados do APK sao

O APK nao contem "um jogo em formato generico". Ele contem:

```
assets/bin/Data/
  mainData                 serialized file com InputManager, QualitySettings,
                           PlayerSettings, BuildSettings
  level0..level3           cenas (SplashScreen, level1, Menu, Repair)
  sharedassets0..3.assets  meshes, texturas, materiais, shaders, audio
  *.assets.resS            streams (dados grandes de textura/audio)
  Managed/*.dll            CIL: Assembly-CSharp, Assembly-UnityScript, ...
lib/armeabi-v7a/*.so       player Unity compilado para ARM
```

O **player** (a parte que le esses dados e desenha na tela) e
`libunity.so`/`libmain.so`, compilado para ARM/Android com GLES 2.0. Ele nao
existe em versao desktop dentro do APK - e nao pode existir, porque o Unity
compila o player junto com o projeto.

## 2. Por que "trocar os dados" nao funciona

Tres bloqueios independentes:

1. **Player**: nao ha binario x86_64 no APK. Nenhum "wrapper" transforma
   `libunity.so` (ARM, Android, bionic) em um processo Windows nativo.
2. **Texturas**: 85 das 146 texturas estao em `ETC_RGB4`, formato comprimido que
   GPUs de desktop nao amostram. Um player desktop receberia dados que nao
   consegue decodificar na GPU. (As texturas *podem* ser decodificadas para PNG -
   `tools/03_export_assets.py` faz isso - mas o dado serializado precisa ser
   reimportado para virar RGBA/DXT no build desktop.)
3. **Shaders**: os 34 shaders sao variantes GLES 2.0 compiladas. O build desktop
   precisa das variantes D3D11/OpenGL geradas pelo editor.

Ou seja: os dados precisam ser **reimportados** e o player **recompilado** - o
que e exatamente o que o Unity faz em `Build Settings`.

## 3. O que o Unity 4.6.8f1 precisa para esse rebuild

| Item | Situacao |
|---|---|
| Editor Unity 4.6.8f1 | nao esta instalado nesta maquina; instalador existe no arquivo da Unity, mas ativacao de licenca 4.x nao e garantida |
| Assets (texturas, malhas, audio) | **OK** - exportados para PNG/OBJ por `tools/03_export_assets.py` |
| Codigo do jogo (C#) | parcial - 487 arquivos decompilados em `decompiled/` (Assembly-CSharp + Assembly-UnityScript); recompilar C# gerado de UnityScript e trabalhoso |
| Cenas (`.unity`) | **faltando** - existem apenas como arquivos serializados empacotados. O UnityPy le/escreve objetos Unity 4, mas nao gera arquivos `.unity`; nao existe conversor que faca isso de forma fiel |
| Configuracao de build | **OK** - `desktop/Assets/Editor/DesktopPortBuilder.cs` define cenas, PlayerSettings e os dois alvos |

O gargalo real e a **cena**: um `.unity` nao e um formato aberto; e um conjunto
de objetos serializados com referencias internas, prefabs, materiais, lightmaps e
componentes de UI. Recriar as 4 cenas a partir do dump de objetos e possivel,
mas e um projeto de engenharia a parte (na pratica: exportar o grafo de cena -
GameObject/Transform/MeshRenderer/MonoBehaviour com os campos serializados - e
reconstrui-lo via `Editor` API dentro do Unity). Nao e algo que este toolkit
faca nem que esteja concluido.

## 4. Caminho completo, quando houver Unity 4.6.8f1

1. `python make.py` -> `work/Data` + `desktop/Assets/Extracted` (PNG/OBJ).
2. Criar um projeto Unity 4.6.8f1 vazio; copiar `desktop/Assets/Editor` e
   `desktop/Assets/Scripts` para `Assets/`.
3. Importar `Extracted/Textures` e `Extracted/Meshes` (o PNG entra como RGBA e o
   editor re-comprime para o alvo desktop).
4. Reconstruir as cenas (o passo manual/nao automatizado descrito acima) e
   apontar `DesktopPortBuilder.DefaultScenes` para elas.
5. `GTS Desktop/Build Windows x64` ou `Build Linux x86_64` no menu, ou em lote:

   ```bat
   Unity.exe -batchmode -quit -projectPath <proj> ^
             -executeMethod DesktopPortBuilder.BuildWindows
   ```

6. Copiar o build para `gts-port/game/` - o painel passa a mostrar "Iniciar
   jogo", com teclas, perfil e FPS ja aplicados.

`desktop/Assets/Scripts/GtsDesktopBootstrap.cs` (injetado pelo builder) grava os
PlayerPrefs de desktop, tira o cap de FPS, liga `runInBackground` e adiciona
F11/Alt+Enter para fullscreen.

## 5. Alternativa se o objetivo for jogar agora

Sem rebuild, a unica forma de rodar o APK e um runtime Android
(BlueStacks/WSA/emulador) - que foi explicitamente descartado no pedido
("sem emulador"). Nao existe atalho nativo que substitua o build do Unity.

## 6. O que este repositorio resolve de verdade

- Todo o lado "fora do Unity": extracao, conversao de assets, teclado, qualidade,
  cap de FPS, PlayerPrefs, painel e empacotamento.
- Os patches sao feitos no binario real do jogo, com backup e reversao, e foram
  verificados lendo de volta os arquivos gravados.
