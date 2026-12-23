"""Package a localized (AI-translated) build: release folder, player ZIP and the
browser patch under <site>/dist/<lang>/. Never copies ROMs to the site.

The input ROM is the same canonical Japanese dump as the English release, so
the input layout is copied from the given English release folder.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import tempfile
import zipfile

import build_candidate as builder
from apply_verified_patch import apply
from package_beta import convert_stream, split_file

ROOT = Path(__file__).resolve().parents[1]

TEXT = {
    'es': {
        'name': 'Español', 'title': 'TRADUCCIÓN AL ESPAÑOL DE OURAN DS — BETA',
        'body': '''FORMA MÁS FÁCIL
{site}
Usa el parcheador del navegador. Elige tu propio .nds japonés sin modificar,
crea la ROM en español, guárdala y ábrela en tu emulador.
La ROM se procesa en tu dispositivo. Este ZIP no incluye ninguna ROM ni BIOS.

SIN CONEXIÓN (Python 3)
Extrae el ZIP y abre una terminal dentro de la carpeta.
Windows:
  py -m pip install bsdiff4==1.2.6
  py apply_patch.py "C:\\ruta\\al\\juego.nds" "{label}.nds" --manifest manifest.json
macOS / Linux:
  python3 -m pip install bsdiff4==1.2.6
  python3 apply_patch.py "/ruta/al/juego.nds" "{label}.nds" --manifest manifest.json

JUEGO COMPATIBLE
Cualquier volcado completo y sin modificar del juego japonés (código COHJ).
El parcheador comprueba cada archivo del juego antes de empezar.

JUGAR
Abre el .nds en melonDS (https://melonds.kuribo64.net/downloads.php).
Empieza una partida nueva y haz copia de tus partidas guardadas.

AVISO
Esta traducción se hizo con traducción automática e IA, a partir de la
traducción inglesa. Ningún traductor nativo la ha revisado todavía y no se ha
jugado entera. Los créditos, carteles de fondo y algunos textos siguen en japonés.
Informa de errores en {feedback} (no adjuntes la ROM).
Proyecto de fans no oficial; los derechos del juego pertenecen a sus dueños.
'''},
    'fr': {
        'name': 'Français', 'title': 'TRADUCTION FRANÇAISE DE OURAN DS — BÊTA',
        'body': '''LE PLUS SIMPLE
{site}
Utilisez le patcheur dans le navigateur. Choisissez votre propre .nds japonais
non modifié, créez la ROM française, enregistrez-la et ouvrez-la dans votre émulateur.
La ROM est traitée sur votre appareil. Ce ZIP ne contient ni ROM ni BIOS.

HORS LIGNE (Python 3)
Extrayez le ZIP et ouvrez un terminal dans le dossier.
Windows :
  py -m pip install bsdiff4==1.2.6
  py apply_patch.py "C:\\chemin\\vers\\jeu.nds" "{label}.nds" --manifest manifest.json
macOS / Linux :
  python3 -m pip install bsdiff4==1.2.6
  python3 apply_patch.py "/chemin/vers/jeu.nds" "{label}.nds" --manifest manifest.json

JEU COMPATIBLE
Tout dump complet et non modifié du jeu japonais (code COHJ).
Le patcheur vérifie chaque fichier du jeu avant de commencer.

JOUER
Ouvrez le .nds dans melonDS (https://melonds.kuribo64.net/downloads.php).
Commencez une nouvelle partie et sauvegardez vos fichiers de sauvegarde.

AVERTISSEMENT
Cette traduction a été réalisée par traduction automatique et IA, à partir de
la traduction anglaise. Aucun locuteur natif ne l'a encore relue et le jeu n'a
pas été testé en entier. Les crédits, les panneaux du décor et certains textes
restent en japonais.
Signalez les erreurs sur {feedback} (ne joignez pas la ROM).
Projet de fans non officiel ; les droits du jeu appartiennent à leurs détenteurs.
'''},
    'pt-BR': {
        'name': 'Português (Brasil)', 'title': 'TRADUÇÃO EM PORTUGUÊS DE OURAN DS — BETA',
        'body': '''JEITO MAIS FÁCIL
{site}
Use o patcher no navegador. Escolha o seu próprio .nds japonês sem modificação,
crie a ROM em português, salve e abra no seu emulador.
A ROM é processada no seu aparelho. Este ZIP não inclui ROM nem BIOS.

OFFLINE (Python 3)
Extraia o ZIP e abra um terminal dentro da pasta.
Windows:
  py -m pip install bsdiff4==1.2.6
  py apply_patch.py "C:\\caminho\\para\\jogo.nds" "{label}.nds" --manifest manifest.json
macOS / Linux:
  python3 -m pip install bsdiff4==1.2.6
  python3 apply_patch.py "/caminho/para/jogo.nds" "{label}.nds" --manifest manifest.json

JOGO COMPATÍVEL
Qualquer dump completo e sem modificação do jogo japonês (código COHJ).
O patcher confere cada arquivo do jogo antes de começar.

JOGAR
Abra o .nds no melonDS (https://melonds.kuribo64.net/downloads.php).
Comece um jogo novo e faça backup dos seus saves.

AVISO
Esta tradução foi feita com tradução automática e IA, a partir da tradução em
inglês. Nenhum falante nativo revisou ainda e o jogo não foi testado do começo
ao fim. Os créditos, placas do cenário e alguns textos continuam em japonês.
Informe erros em {feedback} (não envie a ROM).
Projeto de fãs não oficial; os direitos do jogo pertencem aos seus donos.
'''},
    'it': {
        'name': 'Italiano', 'title': 'TRADUZIONE ITALIANA DI OURAN DS — BETA',
        'body': '''MODO PIÙ SEMPLICE
{site}
Usa il patcher nel browser. Scegli la tua ROM .nds giapponese non modificata,
crea la ROM in italiano, salvala e aprila nel tuo emulatore.
La ROM viene elaborata sul tuo dispositivo. Questo ZIP non include ROM né BIOS.

OFFLINE (Python 3)
Estrai lo ZIP e apri un terminale dentro la cartella.
Windows:
  py -m pip install bsdiff4==1.2.6
  py apply_patch.py "C:\\percorso\\del\\gioco.nds" "{label}.nds" --manifest manifest.json
macOS / Linux:
  python3 -m pip install bsdiff4==1.2.6
  python3 apply_patch.py "/percorso/del/gioco.nds" "{label}.nds" --manifest manifest.json

GIOCO COMPATIBILE
Qualsiasi dump completo e non modificato del gioco giapponese (codice COHJ).
Il patcher controlla ogni file del gioco prima di iniziare.

GIOCARE
Apri il file .nds in melonDS (https://melonds.kuribo64.net/downloads.php).
Inizia una nuova partita e fai un backup dei tuoi salvataggi.

AVVISO
Questa traduzione è stata realizzata con traduzione automatica e IA, a partire
dalla traduzione inglese. Nessun madrelingua l'ha ancora revisionata e il gioco
non è stato completato dall'inizio alla fine. I crediti, i cartelli nello sfondo
e alcuni testi restano in giapponese.
Segnala errori su {feedback} (non allegare la ROM).
Progetto amatoriale non ufficiale; i diritti del gioco appartengono ai rispettivi proprietari.
'''},
    'de': {
        'name': 'Deutsch', 'title': 'DEUTSCHE ÜBERSETZUNG VON OURAN DS — BETA',
        'body': '''AM EINFACHSTEN
{site}
Nutze den Patcher im Browser. Wähle dein eigenes unverändertes japanisches .nds,
erstelle die deutsche ROM, speichere sie und öffne sie in deinem Emulator.
Die ROM wird lokal auf deinem Gerät verarbeitet. Dieses ZIP enthält weder ROM noch BIOS.

OFFLINE (Python 3)
Entpacke das ZIP und öffne ein Terminal im Ordner.
Windows:
  py -m pip install bsdiff4==1.2.6
  py apply_patch.py "C:\\Pfad\\zum\\Spiel.nds" "{label}.nds" --manifest manifest.json
macOS / Linux:
  python3 -m pip install bsdiff4==1.2.6
  python3 apply_patch.py "/Pfad/zum/Spiel.nds" "{label}.nds" --manifest manifest.json

KOMPATIBLES SPIEL
Jeder vollständige, unveränderte Dump des japanischen Spiels (Code COHJ).
Der Patcher prüft jede Spieldatei vor dem Start.

SPIELEN
Öffne die .nds-Datei in melonDS (https://melonds.kuribo64.net/downloads.php).
Starte ein neues Spiel und sichere deine Spielstände.

HINWEIS
Diese Übersetzung wurde per maschineller Übersetzung und KI auf Basis der
englischen Übersetzung erstellt. Kein Muttersprachler hat sie bisher gegengelesen
und das Spiel wurde noch nicht komplett durchgespielt. Credits, Hintergrundschilder
und einige Texte bleiben auf Japanisch.
Melde Fehler unter {feedback} (keine ROM anhängen).
Inoffizielles Fanprojekt; die Rechte am Spiel liegen bei den jeweiligen Eigentümern.
'''},
    'hu': {
        'name': 'Magyar', 'title': 'OURAN DS MAGYAR FORDÍTÁS — BÉTA',
        'body': '''LEGEGYSZERŰBB MÓD
{site}
Használd a böngészős patchert. Válaszd ki a saját, módosítatlan japán .nds fájlodat,
készítsd el a magyar ROM-ot, mentsd el, és nyisd meg az emulátorodban.
A ROM a saját eszközödön kerül feldolgozásra. Ez a ZIP nem tartalmaz ROM-ot vagy BIOS-t.

OFFLINE (Python 3)
Csomagold ki a ZIP-et, és nyiss egy terminált a mappában.
Windows:
  py -m pip install bsdiff4==1.2.6
  py apply_patch.py "C:\\eleresi\\ut\\jatek.nds" "{label}.nds" --manifest manifest.json
macOS / Linux:
  python3 -m pip install bsdiff4==1.2.6
  python3 apply_patch.py "/eleresi/ut/jatek.nds" "{label}.nds" --manifest manifest.json

KOMPATIBILIS JÁTÉK
Bármely teljes, módosítatlan japán dump (kód: COHJ).
A patcher indulás előtt ellenőrzi a játék minden fájlját.

JÁTÉK
Nyisd meg a .nds fájlt melonDS-ben (https://melonds.kuribo64.net/downloads.php).
Kezdj új játékot, és készíts biztonsági mentést a mentéseidről.

MEGJEGYZÉS
Ez a fordítás gépi fordítással és MI-vel készült az angol rajongói fordításból.
Anyanyelvi lektor még nem nézte át, és a játékot még nem játszották végig elejétől a végéig.
A stáblista, a háttérben lévő feliratok és néhány szöveg szándékosan japán marad.
Hibákat itt jelezhetsz: {feedback} (ne csatolj ROM-ot).
Nem hivatalos rajongói projekt; a játék jogai a tulajdonosokat illetik.
'''},
}


def package(args):
    lang = args.lang
    build = json.loads(Path(args.build_manifest).read_text(encoding='utf-8'))
    build_dir = Path(args.build_manifest).resolve().parent
    target = ROOT / build['output_rom']['path']
    source = ROOT / build['patch_input']['path']
    patch = build_dir / build['patch']['path']
    for path, expected in [(target, build['output_rom']['sha256']), (source, build['patch_input']['sha256']),
                           (patch, build['patch']['sha256'])]:
        if builder.sha256(path) != expected:
            raise ValueError(f'Build artifact changed: {path}')
    if not build.get('patch_roundtrip'):
        raise ValueError('Build did not pass patch roundtrip.')
    english = Path(args.english_release)
    layout_src = english / 'input-layout.json'
    english_manifest = json.loads((english / 'manifest.json').read_text(encoding='utf-8'))
    if english_manifest['patch_input']['sha256'] != build['patch_input']['sha256']:
        raise ValueError('English release uses a different Japanese input.')

    label = args.label
    release = ROOT / 'release' / label
    archive = release.with_suffix('.zip')
    if release.exists() or archive.exists():
        raise FileExistsError('Use a new release label; existing packages are preserved.')
    release.mkdir(parents=True)
    shutil.copy2(patch, release / f'{label}.bsdiff')
    shutil.copy2(ROOT / 'tools/apply_verified_patch.py', release / 'apply_patch.py')
    shutil.copy2(ROOT / 'ACKNOWLEDGEMENTS.md', release / 'ACKNOWLEDGEMENTS.md')
    shutil.copy2(layout_src, release / 'input-layout.json')
    text = TEXT[lang]
    (release / 'CREDITS.txt').write_text(f'''Ouran DS fan translation — {text['name']}

Patch, selected title artwork and project coordination: 18hrshift.
Translated by machine translation and AI from the English fan translation.
No native-speaker review yet.
Original community project: Kari / Scarylyn.
Original extraction tool: jaga8285, with thanks to JJJewel and azerty1.
See ACKNOWLEDGEMENTS.md. Game rights belong to their respective owners.
''', encoding='utf-8')
    manifest = {
        'version': label, 'language': lang, 'display_version': args.display_version,
        'status': 'AI translation beta; no native-speaker review or full playthrough',
        'patch_input': english_manifest['patch_input'],
        'patch': {'path': f'{label}.bsdiff', 'bytes': patch.stat().st_size, 'sha256': builder.sha256(patch)},
        'output_rom': {'path': f'{label}.nds', 'bytes': target.stat().st_size, 'sha256': builder.sha256(target)},
        'movie_count': 22, 'patch_roundtrip': True, 'verification': build['verification'],
        'scaffold': build['scaffold'], 'dialogue_font': build['dialogue_font'],
        'input_layout': {'path': 'input-layout.json', 'bytes': layout_src.stat().st_size,
                         'sha256': builder.sha256(layout_src)},
        'feedback_url': args.feedback_url,
    }
    (release / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    (release / 'requirements.txt').write_text('bsdiff4==1.2.6\n', encoding='utf-8')
    site_url = f'{args.site_url}/{lang}/'
    (release / 'START_HERE.txt').write_text(f"{text['title']}\nBuild: {label}\n\n" + text['body'].format(
        site=site_url, label=label, feedback=args.feedback_url), encoding='utf-8')
    (release / 'SHA256SUMS.txt').write_text(''.join(f'{builder.sha256(p)}  {p.name}\n' for p in sorted(release.iterdir())), encoding='utf-8')
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
        for path in sorted(release.iterdir()):
            output.write(path, f'{label}/{path.name}')
    with zipfile.ZipFile(archive) as check:
        if check.testzip() is not None or any(n.lower().endswith(('.nds', '.srl', '.sav', '.mods', '.nftr', '.mp4')) for n in check.namelist()):
            raise ValueError('Archive failed integrity or no-ROM check.')

    site_lang = Path(args.site_dir).resolve() / 'dist' / lang
    destination = site_lang / 'assets/patch'
    if destination.exists():
        raise FileExistsError('Browser patch parts already exist; use a clean destination.')
    work = ROOT / 'work' / label
    work.mkdir(parents=True, exist_ok=True)
    raw = patch.read_bytes()
    if raw[:8] != b'BSDIFF40':
        raise ValueError('Unsupported binary patch.')
    control_size, diff_size, target_size = struct.unpack_from('<3q', raw, 8)
    if target_size != target.stat().st_size:
        raise ValueError('Invalid BSDIFF header.')
    blocks = {'control': raw[32:32+control_size], 'diff': raw[32+control_size:32+control_size+diff_size],
              'extra': raw[32+control_size+diff_size:]}
    streams = {}
    for name, body in blocks.items():
        compressed = work / f'{name}.gz'
        length = convert_stream(body, compressed)
        streams[name] = {'bytes': length, 'parts': split_file(compressed, destination, name)}
    shutil.copy2(layout_src, site_lang / 'input-layout.json')
    web = dict(manifest)
    web['web_patch'] = {'format': 'ouran-bsdiff-gzip-v1', 'streams': streams}
    web['offline_archive'] = {'path': archive.name, 'bytes': archive.stat().st_size,
                              'sha256': builder.sha256(archive), 'parts': split_file(archive, destination, 'offline')}
    (site_lang / 'manifest.json').write_text(json.dumps(web, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    with tempfile.TemporaryDirectory(prefix='offline-check-', dir=work) as check_dir:
        checked = Path(check_dir) / 'verified.nds'
        apply(source, checked, release / 'manifest.json')
        roundtrip = builder.sha256(checked) == builder.sha256(target)
    result = {'archive': str(archive), 'archive_sha256': builder.sha256(archive), 'offline_roundtrip': roundtrip}
    (work / 'package-verification.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2), flush=True)
    if not roundtrip:
        raise SystemExit('Offline roundtrip failed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lang', required=True, choices=sorted(TEXT))
    parser.add_argument('--build-manifest', required=True)
    parser.add_argument('--english-release', required=True)
    parser.add_argument('--label', required=True)
    parser.add_argument('--display-version', required=True)
    parser.add_argument('--site-dir', required=True)
    parser.add_argument('--feedback-url', default='https://github.com/18hrshift/ouran-ds-english/issues')
    parser.add_argument('--site-url', default='https://ouran.18hrshift.com')
    package(parser.parse_args())
