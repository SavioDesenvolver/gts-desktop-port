# Como alterar o port (receitas)

Guia prático para mexer no port do Grand Truck Simulator sem Unity Editor e sem
medo. Tudo aqui é feito lendo/gravando os arquivos serializados do Unity com
**UnityPy**.

Índice:

1. [Antes de começar](#1-antes-de-começar)
2. [Trocar teclas](#2-trocar-teclas)
3. [Texturas: exportar, editar, reimportar](#3-texturas-exportar-editar-reimportar)
4. [Materiais: o que causa quase todo bug visual](#4-materiais-o-que-causa-quase-todo-bug-visual)
5. [Shaders](#5-shaders)
6. [FPS, luzes, sombras e MSAA](#6-fps-luzes-sombras-e-msaa)
7. [PlayerPrefs: save, hora do dia, dinheiro](#7-playerprefs-save-hora-do-dia-dinheiro)
8. [Painel gráfico](#8-painel-gráfico)
9. [Criar um script de correção novo](#9-criar-um-script-de-correção-novo)
10. [Depurar um bug visual em 6 passos](#10-depurar-um-bug-visual-em-6-passos)
11. [Erros comuns e o que significam](#11-erros-comuns-e-o-que-significam)

---

## 1. Antes de começar

### Feche o jogo

Gravar asset com o `GTS.exe` aberto **trunca o arquivo** (o Windows mantém o
handle). Os scripts verificam isso e abortam, mas o hábito é seu:

```powershell
Get-Process GTS -ErrorAction SilentlyContinue | Stop-Process
```

### Saiba onde os dados vivem

| Pasta | O que é | Versionado? |
|---|---|---|
| `work/Data/` | dados extraídos do APK (fonte da verdade) | não |
| `game/` | build nativo jogável (`GTS.exe` + `GTS_Data`) | não |
| `game/GTS_Data/` | cópia dos dados já convertida | não |
| `desktop/Assets/Extracted/` | texturas PNG, malhas OBJ, áudio | não |
| `config/` | keymap, playerprefs, inventário | **sim** |

Editar `work/Data` + rodar o build é o jeito limpo: a mudança sobrevive a todo
rebuild. Editar `game/GTS_Data` direto serve para teste rápido (e é o que os
scripts de correção fazem por padrão quando você passa `--data game\GTS_Data`).

### Backups

Cada ferramenta cria o seu: `mainData.orig`, `Assembly-UnityScript.dll.orig`,
`sharedassets1.assets.world`, `sharedassets1.assets.alpha`. Se der ruim:

```powershell
python tools\12_fix_world.py --revert --data game\GTS_Data
python tools\13_fix_alpha_mats.py --revert --data game\GTS_Data
```

### O ciclo de trabalho

```powershell
# edita o que quiser (config, work/Data, tools/...)
python tools\11_build_native.py --aa 4   # build reprodutível completo
game\GTS.exe                             # testa
```

---

## 2. Trocar teclas

Arquivo: `config/keymap.json`

```json
{
  "Accel": { "positive": "w", "alt": "up" },
  "Brake": { "positive": "s", "alt": "down" },
  "Cam": { "positive": "c" },
  "Horn": { "positive": "h" }
}
```

Aplicar e conferir:

```powershell
python tools\04_keymap.py apply config\keymap.json
python tools\04_keymap.py show
```

O passo `1b` do `11_build_native.py` reaplica esse arquivo em todo build, então
não existe "perdi o mapa" depois de rebuildar.

Regras:

- Nome da ação precisa existir no `InputManager` do jogo (`Accel`, `Brake`,
  `Steer`, `Cam`, `Engine`, `Horn`, `Lights`, `HighBeam`, `Map`, `Pause`,
  `Trailer`, `Cruise Control`…). Use `show` para listar.
- Teclas usam os nomes do Unity em minúsculas (`up`, `left shift`, `space`,
  `return`, `page down`). O `04_keymap.py` já normaliza apelidos comuns
  (`enter` → `return`, `esc` → `escape`, `ctrl` → `left ctrl`).
- `positive` e `alt` são duas teclas para a mesma ação; deixe `alt` vazio se não
  quiser alternativa.
- Conflito entre ações: o painel avisa, a CLI não impede — confira com `show`.

---

## 3. Texturas: exportar, editar, reimportar

### Exportar

```powershell
python tools\03_export_assets.py --types textures
# -> desktop\Assets\Extracted\Textures\<nome>__<pathID>.png
```

### Editar

Abra o PNG, edite (GIMP, Photoshop, Krita…) e salve **no mesmo tamanho**. Se
mudar a resolução, o motor reclama (`Error assigning NONE texture … Dimensions
must match`).

Dicas para o GTS (texturas pequenas, estilo 2014):

- 512×512 ou 1024×1024 já é "HD" para a maioria dos objetos.
- Mantenha o alfa quando existir (folhagem, vidro, cercas).
- Não use compressão com artefato forte; o jogo usa RGB24/RGBA32.

### Reimportar

O caminho mais seguro é gravar de volta no serializado com UnityPy:

```python
import UnityPy
env = UnityPy.load("game/GTS_Data")
for obj in env.objects:
    if obj.type.name != "Texture2D":
        continue
    data = obj.read()
    if data.m_Name == "MinhaTextura":
        img = UnityPy.load_image(r"desktop\Assets\Extracted\Textures\MinhaTextura.png")
        data.image = img
        data.save()
for f in {o.assets_file for o in env.objects}:
    f.save()
```

Ou seja: `data.image = <PIL Image>` + `data.save()` + salvar o arquivo. Sempre
com o jogo fechado.

### Texturas que "brilham"/ficam lavadas

Se a textura tem alfa e o material usa shader opaco, o resultado é o bug clássico
(retângulo verde/preto em volta das folhas). Veja a seção 4.

---

## 4. Materiais: o que causa quase todo bug visual

Um material no Unity 4 guarda:

- `m_Shader` — **ponteiro** (PPtr) para um `Shader` em algum arquivo;
- `m_SavedProperties.m_TexEnvs` — pares nome → PPtr de textura;
- `m_SavedProperties.m_Colors` — cores/tints (`_Color`, `_TintColor`…).

Os dois erros mais comuns no port:

1. **Shader que não existe no desktop** (ex.: `TextureBlendx3`,
   `WaterPlus_Mobile_Lite`, shaders GLES). O material fica preto, invisível ou
   magenta.
2. **Shader opaco com textura que tem alfa** (folhagem, vidro, cercas): o alfa é
   ignorado e o que era para ser transparente vira um quadrado sólido.

### Tabela de decisão

| Textura | Shader correto |
|---|---|
| opaca (asfalto, terra, metal) | `Normal-Diffuse` |
| alfa com recorte (folhas, grades, cercas) | `AlphaTest-Diffuse` |
| alfa suave (vidro, fumaça, água) | `Alpha-VertexLit` |
| decalque no chão | `Alpha-Diffuse` |

### Onde os shaders desktop estão

`game/GTS_Data/Resources/unity_builtin_extra`, instalado pelo build a partir do
próprio Unity 4.6.8f1. Nomes/paths úteis:

| pathID | Shader |
|---|---|
| 7 | `Normal-Diffuse` |
| 10 | `Illumin-Diffuse` |
| 20 | `Reflect-Diffuse` |
| 23 | `Reflect-BumpSpec` |
| 30 | `Alpha-Diffuse` |
| 34 | `Alpha-VertexLit` |
| 51 | `AlphaTest-Diffuse` |
| 200 | `Particle Add` |
| 10701 | `Mobile-VertexLit` |
| 10703 | `Mobile-Diffuse` |
| 10750 | `Unlit-Alpha` |

(Os `Mobile-*` e `Unlit-Alpha` já existem no desktop; o alerta do auditor é
conservador.)

### Como apontar o material para outro shader

O jeito à prova de erro é **copiar o PPtr de um material que já funciona** no
mesmo arquivo, em vez de inventar pathID:

```python
ref = <tree do material que usa Normal-Diffuse>["m_Shader"]
tree["m_Shader"] = copy.deepcopy(ref)
obj.save_typetree(tree)
```

É exatamente o que `12_fix_world.py` faz (`_collect_refs` + `apply_plan`).

### Scripts prontos

```powershell
python tools\12_fix_world.py --show
python tools\12_fix_world.py --data game\GTS_Data

python tools\13_fix_alpha_mats.py --show
python tools\13_fix_alpha_mats.py --data game\GTS_Data

python tools\14_audit_mats.py --data game\GTS_Data   # diagnóstico
python tools\15_fix_shader_refs.py --show            # PPtrs de shader
python tools\15_fix_shader_refs.py --data game\GTS_Data
```

### Shader "transplantado" que continua branco (m_Dependencies)

Trocar só o `m_Script` do shader (o que o `10_desktop_shaders.py` faz) **não
basta** quando o shader transplantado depende de objetos locais. O campo
`m_Dependencies` continua apontando para materiais/objetos do arquivo Android
que não existem no player desktop; o D3D11 invalida o shader e o objeto aparece
**branco** (foi o caso do caminhão e do skydome).

A correção é o **material** apontar `m_Shader` direto para o shader em
`game/GTS_Data/Resources/unity_builtin_extra`:

- `m_FileID` = índice externo + 1 (no projeto, `3`);
- `m_PathID` = pathID do shader embutido (tabela abaixo).

O `15_fix_shader_refs.py` faz isso em 58 materiais e, no desktop, converte
`Reflect-*`/`CarPaintReflective*` (que renderizam branco no D3D11) para
`Normal-Diffuse`. Backups ficam em `.shref`; `--revert` desfaz.

Estado atual das correções:

| Material | Antes | Depois | Por quê |
|---|---|---|---|
| `Grass0138_35_S` + 6 `road_basic_*` | `TextureBlendx3` | `Normal-Diffuse` (`_MainTex` ← `_Texture1`) | shader mobile não existe no desktop |
| `WaterPlusMaterial` | `WaterPlus_Mobile_Lite` | `Normal-Diffuse` | idem |
| `Skidmarks` | shader opaco | `Alpha-Diffuse` | decalque transparente |
| `AtlasTrees` (pathID 3, 4 arcos) | `Normal-Diffuse` | `AlphaTest-Diffuse` | folhagem recortada |
| `anchor` (vidro) | shader opaco | `Alpha-VertexLit` | vidro transparente |

### Achatar cores

O material antigo às vezes carrega `_Color` cinza (0.61) e tint por vértice. O
`12_fix_world.py` força `_Color` branco para o resultado não ficar "sujo".

---

## 5. Shaders

`tools/10_desktop_shaders.py` transpõe *typetrees* de shaders desktop do
`unity_builtin_extra` para os mesmos pathIDs nos arquivos do jogo.

```powershell
python tools\10_desktop_shaders.py --show      # mapeamento
python tools\10_desktop_shaders.py             # modo seguro
```

O `15_fix_shader_refs.py` é o complemento: o `10` transpõe o shader em si; o
`15` garante que o **material** aponte para ele de forma válida no D3D11
(veja `m_Dependencies` na seção 4). O build já roda os dois.

**Nunca** rode `--all` ou `--ui`:

- `--all` reescreve shaders que a cena não usa do jeito esperado e quebra coisas
  aleatórias;
- `--ui` troca os shaders do NGUI e os textos/ícones viram caixas pretas
  (já aconteceu; recuperação em `tools\_revert_ui.py`).

Não dá para **compilar** shader novo: isso exigiria abrir o projeto no editor
Unity, e o licenciamento 4.6 está fora do ar. O que funciona é reutilizar os
shaders que o próprio Unity 4.6.8f1 já traz compilados.

---

## 6. FPS, luzes, sombras e MSAA

```powershell
python tools\05_tune.py --show
python tools\05_tune.py --profile performance   # 4 luzes
python tools\05_tune.py --profile balanced      # 8 luzes (padrão do projeto)
python tools\05_tune.py --profile quality       # 16 luzes
python tools\08_antialias.py --samples 4        # 0, 2, 4 ou 8
python tools\06_patch_fps.py --dll work\Data\Managed\Assembly-UnityScript.dll --fps 120
```

Referência do jogo original: `pixelLightCount = 50` em todos os 3 níveis e
`targetFrameRate = 25` (ou `32`). No desktop isso é desperdício.

O `11_build_native.py --aa N` já liga MSAA no build final.

---

## 7. PlayerPrefs: save, hora do dia, dinheiro

No Windows o save fica em:

```
HKCU\Software\Pulsar\Grand Truck Simulator
```

Chaves aparecem com hash no nome (`degrees_h2631614722`), mas o prefixo é o nome
lógico. As mais úteis:

| Chave | O que é |
|---|---|
| `degrees` | ângulo do sol (`SunManager`) |
| `money` | dinheiro |
| `truck<N>PosX/Y/Z` | posição do caminhão N |
| `truck` / `truck<N>buyed` | caminhão atual / comprado |
| `fuel<N>` | combustível |
| `RestTime` | tempo restante do frete |

### Bug conhecido: o jogo volta sempre para a noite

O código decompilado mostra o fluxo:

- `SunManager.Start` lê `PlayerPrefs.GetFloat("degrees")` (ou sorteia
  `Random.Range(0, 360)` se a chave não existir);
- `SaveManager.Save` grava `PlayerPrefs.SetFloat("degrees", sunManager.degrees)`.

No port, o `SunManager` do **menu** tem `degrees` serializado em ~0
(`0xA0000000`, ≈ `-1.08e-19`) e `rotSpeed` ~0. Ao clicar em *Drive*, o
`SaveManager` grava esse ~0 por cima do valor que você tiver posto, e o nível
carrega com o sol em ~0 — noite/amanhecer, sem o sol avançar.

Teste feito: gravar `55.5` (`0x425E0000`) na chave e abrir o jogo. Ao entrar no
nível, o jogo regravou `0xA0000000` e continuou escuro. Portanto **apagar a
chave também não resolve** de forma estável.

Gravar o valor manualmente (só para inspecionar o showroom):

```powershell
# 0x425E0000 = float 55.5
Set-ItemProperty "HKCU:\Software\Pulsar\Grand Truck Simulator" `
  -Name "degrees_h2631614722" -Value 0x425E0000 -Type DWord
```

Correção definitiva (roadmap): editar o campo `degrees` do `MonoBehaviour`
`SunManager` do menu no asset serializado (ou neutralizar a gravação), sempre
**sem** editar `level*.` diretamente. A UnityPy atual não lê os campos de
`MonoBehaviour` deste build (só o cabeçalho), então será preciso localizar por
bytes (`0xA0000000`) ou usar outra versão/AssetStudio.

Para gravar outros valores com `09_seed_prefs.py`, veja
`config/playerprefs.json`.

---

## 8. Painel gráfico

| Arquivo | Papel |
|---|---|
| `app/gts_gui.py` | janela Tk, 4 abas |
| `app/gts_core.py` | operações; chama `tools/NN_*.py` por nome |
| `app/build_exe.py` | PyInstaller → `dist\GTS Desktop.exe` |

Adicionar uma ação:

1. em `gts_core.py`, crie a função (ela recebe caminhos e devolve log);
2. em `gts_gui.py`, adicione o botão na aba **Ferramentas** chamando a função;
3. rode `python app\build_exe.py` para gerar o `.exe`.

Empacotar: `powershell -File packaging\windows\make_bundle.ps1`
(`-SkipGame` para bundle sem o build jogável, `-ToolkitOnly` para bundle só com
ferramentas — é o que vai para o Release público).

---

## 9. Criar um script de correção novo

Esqueleto mínimo, copiado do padrão do projeto:

```python
#!/usr/bin/env python3
"""Meu fix - o que ele faz e por que."""
from __future__ import annotations
import argparse, copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_unity4 as U                # assert_game_closed, save_serialized


def run(data_dir: str, dry_run: bool) -> dict:
    UnityPy = U.load_unitypy()
    env = UnityPy.load(data_dir)
    changed, details = {}, []

    for obj in env.objects:
        if obj.type.name != "Material":
            continue
        tree = obj.read_typetree()
        if tree.get("m_Name") != "MeuMaterial":
            continue
        # ... sua alteração aqui ...
        obj.save_typetree(tree)
        changed[obj.assets_file.name] = obj.assets_file
        details.append(f"  {tree['m_Name']} corrigido")

    if not dry_run:
        for fname, sf in changed.items():
            original = os.path.join(data_dir, os.path.basename(fname))
            U.save_serialized(sf, original)   # atômico + checa jogo aberto
    return {"materials": len(details), "details": details, "dry_run": dry_run}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(U.ROOT, "game", "GTS_Data"))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    res = run(args.data, args.dry_run)
    print(f"{res['materials']} material(is)")
    for line in res["details"]:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

Depois encaixe no build, em `tools/11_build_native.py`, junto dos passos 7 e 8:

```python
    print("[9/10] meu fix ...")
    mine = _load_tool("14_meu_fix.py")
    mres = mine.run(out_data, dry_run=False)
    print(f"      {mres['materials']} material(is)")
```

---

## 10. Depurar um bug visual em 6 passos

1. **Feche o jogo** e tire um print (o `tools\_menu_shot.ps1` automatiza).
2. **Localize o objeto**: exporte as malhas (`03_export_assets.py --types
   meshes`) ou use um probe (`tools\_probe_*.py`) para achar material → textura.
3. **Confira o shader** do material: existe no desktop? é opaco com textura
   alfa?
4. **Troque o shader** pelo equivalente da tabela da seção 4, copiando o PPtr de
   um material que funciona.
5. **Rode o build** (`11_build_native.py`) e teste.
6. **Se funcionar**, incorpore a regra em `12_fix_world.py`/`13_fix_alpha_mats.py`
   (ou no seu `14_*.py`) e faça commit — fix manual se perde no próximo build.

Sempre leia `game\player.log` depois do teste:

```powershell
Select-String -Path game\player.log -Pattern "Shader Unsupported|error|Exception"
```

---

## 11. Erros comuns e o que significam

| Sintoma | Causa provável | Solução |
|---|---|---|
| Tudo magenta | asset truncado (gravado com o jogo aberto) ou PPtr de shader inválido | restaure o backup `.world`/`.alpha`; confira se `sharedassets1.assets` tem ~77 MB |
| `Shader Unsupported: ''` | idem acima | idem |
| `Error assigning NONE texture … Dimensions must match` | textura reimportada com tamanho diferente | mantenha a resolução original |
| Textos/ícones em caixas pretas | rodou `10_desktop_shaders.py --ui` | `python tools\_revert_ui.py` |
| `TypeLoadException: AndroidJavaClass` / `Facebook` | código Android-only no build desktop | ignorar (não é fatal) |
| `Reflective/*: fallback shader not found` | shader do pacote Pro não incluído | ignorar (cai no fallback) |
| Cena escura | é a hora do jogo (noite), não bug | veja a seção 7 |
| `PermissionError` ao gravar | antivírus/indexer segurando o arquivo | os scripts já repetem a gravação; se persistir, espere e rode de novo |

---

Voltar para o [README](../README.md) · Build detalhado em [BUILD.md](BUILD.md)
