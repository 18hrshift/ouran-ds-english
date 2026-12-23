"""Write ui_labels.json. Row: key | English | Spanish | French | Portuguese (BR) | Italian | German | Hungarian.
AI drafts: no fluent speaker has checked them. '/' inside popups is a line break."""
import json
from pathlib import Path
T = """
qsave|Q.Save|G.Rápida|Sauv. rap.|Salvar R.|Salva R.|S.-Speich.|Gy.mentés
menu|Menu|Menú|Menu|Menu|Menu|Menü|Menü
qload|Q.Load|C.Rápida|Charg. rap.|Carregar R.|Carica R.|S.-Laden|Gy.betölt.
history|History|Historial|Journal|Histórico|Cronologia|Verlauf|Előzmény
auto|Auto|Auto|Auto|Auto|Auto|Auto|Auto
fast|Fast|Rápido|Rapide|Rápido|Veloce|Schnell|Gyors
skip|Skip|Saltar|Passer|Pular|Salta|Skip|Ugrás
next|Next|Seguir|Suite|Seguir|Avanti|Weiter|Tovább
save|Save|Guardar|Sauvegarder|Salvar|Salva|Speichern|Mentés
load|Load|Cargar|Charger|Carregar|Carica|Laden|Betöltés
musicroom|Music Room|Sala de Música|Salle de musique|Sala de Música|Aula di Musica|Musikzimmer|Zeneszoba
options|Options|Opciones|Options|Opções|Opzioni|Optionen|Beállítások
gamesettings|Game Settings|Ajustes de juego|Options de jeu|Opções de jogo|Opzioni gioco|Spieloptionen|Játékbeállítás
soundsettings|Sound Settings|Ajustes de sonido|Options audio|Opções de som|Opzioni audio|Tonoptionen|Hangbeállítás
resetsettings|Reset Settings|Restablecer|Réinitialiser|Redefinir|Ripristina|Zurücksetzen|Alaphelyzet
back|Back|Volver|Retour|Voltar|Indietro|Zurück|Vissza
yes|Yes|Sí|Oui|Sim|Sì|Ja|Igen
no|No|No|Non|Não|No|Nein|Nem
resetask|Reset Settings/to Defaults?|¿Restablecer/los ajustes?|Réinitialiser/les options ?|Redefinir/as opções?|Ripristinare/le opzioni?|Optionen/zurücksetzen?|Alaphelyzetbe/állítod?
qloadask|Quick Load?|¿Carga rápida?|Charg. rapide ?|Carregar rápido?|Caricare rapido?|Schnell laden?|Gyorsbetöltés?
returnask|Return to/Music Room|Volver a la/Sala de Música|Retour à la/salle de musique|Voltar à/Sala de Música|Torna all'Aula/di Musica|Zurück zum/Musikzimmer|Vissza a/Zeneszobába
savedone|Save Complete|Partida guardada|Partie sauvegardée|Jogo salvo|Salvataggio riuscito|Gespeichert|Mentés kész
loaddone|Load Complete|Partida cargada|Partie chargée|Jogo carregado|Caricamento riuscito|Geladen|Betöltés kész
qsaved|Quick Saved|Guardado rápido|Sauvegarde rapide|Salvo rápido|Salvato|Schnell gespeichert|Gyorsmentés kész
normal|Normal|Normal|Normal|Normal|Normale|Normal|Normál
skipset|SKIP|SALTAR|PASSER|PULAR|SALTA|SKIP|UGRÁS
other|Other|Otros|Autres|Outros|Altro|Andere|Egyéb
textspeed|Text Speed|Vel. texto|Vit. texte|Vel. texto|Vel. testo|Texttempo|Szövegseb.
winframe|Win. Frame|Marco|Cadre|Moldura|Cornice|Rahmen|Keret
skipmode|Skip Mode|Modo saltar|Mode passer|Modo pular|Mod. salto|Skip-Modus|Ugrás mód
dischoice|Dis. Choice|Parar opción|Stop choix|Parar escolha|Stop scelte|Wahl: Stopp|Választásnál
skipspeed|Skip Speed|Vel. saltar|Vit. passer|Vel. pular|Vel. salto|Skip-Tempo|Ugrás seb.
manual|Manual|Manual|Manuel|Manual|Manuale|Manuell|Kézi
on|On|Sí|Oui|Sim|Sì|An|Be
off|Off|No|Non|Não|No|Aus|Ki
eyecatch|Eyecatch|Cortinillas|Interludes|Vinhetas|Stacchi|Eyecatch|Átvezető
contactheart|Contact Heart|Contact Heart|Contact Heart|Contact Heart|Contact Heart|Contact Heart|Contact Heart
bback|B:Back|B:Volver|B:Retour|B:Voltar|B:Indietro|B:Zurück|B:Vissza
xplay|X:Play|X:Ver|X:Lire|X:Ver|X:Avvia|X:Start|X:Indít
aok|A:OK|A:OK|A:OK|A:OK|A:OK|A:OK|A:OK
anext|A:Next|A:Seguir|A:Suite|A:Seguir|A:Avanti|A:Weiter|A:Tovább
astart|A:Start|A:Iniciar|A:Début|A:Iniciar|A:Inizia|A:Start|A:Start
othertab|Other|Otros|Autres|Outros|Altro|Andere|Egyéb
movies|Movies|Videos|Vidéos|Vídeos|Video|Videos|Videók
action|Action|Acción|Action|Ação|Azione|Aktion|Akció
topic|Topic|Tema|Sujet|Tema|Tema|Thema|Téma
saveask|Save?|¿Guardar?|Sauvegarder ?|Salvar?|Salvare?|Speichern?|Mentés?
overask|Overwrite?|¿Sobrescribir?|Écraser ?|Sobrescrever?|Sovrascrivere?|Überschreiben?|Felülírod?
touchscreen|Touch the Screen|Toca la pantalla|Touchez l'écran|Toque na tela|Tocca lo schermo|Bildschirm berühren|Érintsd meg a képernyőt
"""
L = ['en', 'es', 'fr', 'pt-BR', 'it', 'de', 'hu']
out = {}
for row in T.strip().splitlines():
    k, *v = row.split('|')
    assert len(v) == len(L), row
    out[k] = dict(zip(L, v))
Path(__file__).with_name('ui_labels.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
print(len(out), 'labels')
