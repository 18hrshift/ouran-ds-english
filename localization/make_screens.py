"""Write screen_labels.json: text on full screens. Row: key | en | es | fr | pt-BR | it | de | hu ('/' = line break)."""
import json
from pathlib import Path
T = """
ev8001|Ep. 1:/Operation Love Production|Ep. 1:/Operación Producción del Amor|Ép. 1 :/Opération Coup de foudre|Ep. 1:/Operação Produção do Amor|Ep. 1:/Operazione Produzione d'Amore|Ep. 1:/Operation Liebesproduktion|1. rész:/Szerelemgyártó akció
ev8002|Ep. 2:/Kidnapping & Hot Springs|Ep. 2:/Secuestro y aguas termales|Ép. 2 :/Enlèvement et sources chaudes|Ep. 2:/Sequestro e águas termais|Ep. 2:/Rapimento e terme|Ep. 2:/Entführung & heiße Quellen|2. rész:/Emberrablás és termálfürdő
ev8003|Ep. 3:/Enter the Blue-Eyed Guest|Ep. 3:/El invitado de ojos azules|Ép. 3 :/L'invité aux yeux bleus|Ep. 3:/O convidado de olhos azuis|Ep. 3:/L'ospite dagli occhi azzurri|Ep. 3:/Der Gast mit den blauen Augen|3. rész:/A kék szemű vendég
ev8004|Ep. 4:/Shut Down the Host Club|Ep. 4:/Cierren el Host Club|Ép. 4 :/Fermez le Host Club|Ep. 4:/Fechem o Host Club|Ep. 4:/Chiudete l'Host Club|Ep. 4:/Schließt den Host Club|4. rész:/A Host Club felfüggesztése
ev8005|Ep. 5:/Bonds Stronger Than All|Ep. 5:/Lazos más fuertes que nada|Ép. 5 :/Des liens plus forts que tout|Ep. 5:/Laços mais fortes que tudo|Ep. 5:/Legami più forti di tutto|Ep. 5:/Stärker als alles: unser Band|5. rész:/Mindennél erősebb kötelék
ev8006|Epilogue:/Always the Two of Us|Epílogo:/Siempre los dos juntos|Épilogue :/Toujours tous les deux|Epílogo:/Sempre nós dois|Epilogo:/Sempre noi due|Epilog:/Immer wir zwei|Epilógus:/Örökké kettesben
ev8007|Epilogue:/An Ideal Relationship?|Epílogo:/¿La relación ideal?|Épilogue :/Une relation idéale ?|Epílogo:/A relação ideal?|Epilogo:/Il rapporto ideale?|Epilog:/Die ideale Beziehung?|Epilógus:/Ideális kapcsolat?
ev8008|Epilogue:/Inside the Line|Epílogo:/Dentro de la línea|Épilogue :/De ce côté de la ligne|Epílogo:/Dentro da linha|Epilogo:/Dentro la linea|Epilog:/Innerhalb der Linie|Epilógus:/A vonalon belül
ev8009|Epilogue:/Our Sanctuary|Epílogo:/Nuestro santuario|Épilogue :/Notre sanctuaire|Epílogo:/Nosso santuário|Epilogo:/Il nostro santuario|Epilog:/Unser Heiligtum|Epilógus:/A mi menedékünk
ev8010|Epilogue:/A Sweeeet Life|Epílogo:/Una dulce vida|Épilogue :/La vie en douceur|Epílogo:/Uma doce vida|Epilogo:/Una vita dolceee|Epilog:/Ein süßes Leben|Epilógus:/Édeees élet
ev8011|Epilogue:/Someone on My Mind|Epílogo:/Alguien especial|Épilogue :/Quelqu'un de spécial|Epílogo:/Alguém especial|Epilogo:/Qualcuno di speciale|Epilog:/Jemand Besonderes|Epilógus:/Valaki a szívemben
ev8012|Ep. 2:/Studying Commoner Culture|Ep. 2:/Cultura plebeya|Ép. 2 :/La culture roturière|Ep. 2:/Cultura plebeia|Ep. 2:/La cultura dei plebei|Ep. 2:/Bürgerliche Kultur|2. rész:/Közrendű kultúra
disclaimer|This story is a work of fiction and has/no connection to real people or groups.|Esta historia es una obra de ficción sin/relación con personas o grupos reales.|Cette histoire est une œuvre de fiction, sans/lien avec des personnes ou groupes réels.|Esta história é uma obra de ficção, sem/relação com pessoas ou grupos reais.|Questa storia è un'opera di fantasia, senza/legami con persone o gruppi reali.|Diese Geschichte ist frei erfunden, ohne Bezug/zu echten Personen oder Gruppen.|Ez a történet a képzelet szüleménye,/nincs köze valós személyekhez vagy csoportokhoz.
commentator|Commentator|Comentarista|Commentatrice|Comentarista|Commentatrice|Kommentatorin|Kommentátor
touchexit|Touch to Exit|Toca para salir|Touchez pour quitter|Toque para sair|Tocca per uscire|Zum Beenden tippen|Érintsd a kilépéshez
touchhim|Touch him on the lower screen.|Tócalo en la pantalla inferior.|Touchez-le sur l'écran du bas.|Toque nele na tela de baixo.|Toccalo sullo schermo in basso.|Berühre ihn auf dem unteren Bild.|Érintsd meg az alsó képernyőn.
endcontact|Press A to end Contact Heart.|Pulsa A para terminar.|Appuyez sur A pour terminer.|Aperte A para terminar.|Premi A per terminare.|Mit A beenden.|A gomb: befejezés.
kuji|GREAT/MID/SMALL/LATE/BAD|GRAN/MEDIA/POCA/FUTURA/MALA|GRANDE/BONNE/PETITE/FUTURE/MAL|GRANDE/BOA/POUCA/FUTURA/AZAR|GRANDE/BUONA/PICCOLA/FUTURA/MALE|GROSS/GUT/KLEIN/SPÄT/PECH|NAGY/JÓ/KIS/KÉSŐI/ROSSZ
kujitab|Fortune Image Gallery|Galería de la suerte|Galerie des oracles|Galeria da sorte|Galleria della sorte|Orakel-Galerie|Jóskép-galéria
gallery|GALLERY|GALERÍA|GALERIE|GALERIA|GALLERIA|GALERIE|GALÉRIA
found|Found|Vistas|Vues|Vistas|Viste|Fund|Megvan
rates|Host Club Request Rates|Índice de solicitudes|Taux de demandes|Índice de pedidos|Indice delle richieste|Anfragequote|Kérésarány
debtleft|Debt left:|Deuda:|Dette :|Dívida:|Debito:|Schulden:|Tartozás:
yen|yen|yen|yen|ienes|yen|Yen|jen
debtpaid|Debt Paid Off! Congratulations!!|¡Deuda pagada! ¡Felicidades!|Dette payée ! Félicitations !|Dívida paga! Parabéns!!|Debito saldato! Congratulazioni!|Schulden bezahlt! Glückwunsch!|Tartozás törlesztve! Gratulálunk!
affection|Affection Check|Nivel de afecto|Affection|Nível de afeto|Affetto|Zuneigung|Vonzalom
may|MAY|MAYO|MAI|MAIO|MAGGIO|MAI|MÁJUS
june|JUNE|JUNIO|JUIN|JUNHO|GIUGNO|JUNI|JÚNIUS
sign|Music Room#3|Sala de Música 3|Salle de musique 3|Sala de Música 3|Aula di Musica 3|Musikzimmer 3|3-as Zeneszoba
newgame|New Game|Nueva partida|Nouvelle partie|Novo jogo|Nuova partita|Neues Spiel|Új játék
continue|Continue|Continuar|Continuer|Continuar|Continua|Fortsetzen|Folytatás
menuoptions|Options|Opciones|Options|Opções|Opzioni|Optionen|Beállítások
album|Album|Álbum|Album|Álbum|Album|Album|Album
special|Special|Especial|Bonus|Especial|Speciale|Extras|Extrák
fasticon|FAST|RÁPIDO|RAPIDE|RÁPIDO|VELOCE|SCHNELL|GYORS
patchby|English Patch by:|Parche español por:|Patch français par :|Patch em português por:|Patch italiana di:|Deutscher Patch von:|Magyar fordítás:
m01|Opening|Opening|Opening|Abertura|Opening|Opening|Nyitány
m02|The Beginning of Everything|El comienzo de todo|Le début de tout|O começo de tudo|L'inizio di tutto|Der Anfang von allem|Mindennek a kezdete
m03|Starting Today You're a Host|Desde hoy eres un host|Dès aujourd'hui, tu es hôte|Hoje você vira um host|Da oggi sei un host|Ab heute bist du ein Host|Mától te is host vagy
m04|Shocking Truth?|¿La impactante verdad?|La choquante vérité ?|A verdade chocante?|La verità sconvolgente?|Die schockierende Wahrheit?|Megdöbbentő igazság?
m05|Tamaki the Lonely Prince|Tamaki, el príncipe solitario|Tamaki, le prince solitaire|Tamaki, o príncipe solitário|Tamaki, il principe solitario|Tamaki, der einsame Prinz|Tamaki, a magányos herceg
m06|Black Honey Appears|Aparece Honey el Oscuro|Black Honey apparaît|Surge o Honey Sombrio|Appare Black Honey|Black Honey erscheint|Megjelenik Sötét Honey
m07|...Forbidden Brotherly Love|...Amor fraternal prohibido|...L'amour fraternel interdit|...Amor fraterno proibido|...Amore fraterno proibito|...Verbotene Bruderliebe|...Tiltott testvéri szerelem
m08|Which One Is Hikaru?|¿Cuál es Hikaru?|Lequel est Hikaru ?|Qual deles é o Hikaru?|Chi è Hikaru?|Wer ist Hikaru?|Melyikük Hikaru?
m09|Solve It with Cake?|¿Se resuelve con pastel?|Un gâteau et c'est réglé ?|Resolver com bolo?|Si risolve con una torta?|Mit Kuchen lösen?|Megoldás egy tortával?
m10|Bored Twins Are Devils...|Gemelos aburridos, diablos...|Jumeaux ennuyés, diables...|Gêmeos entediados, diabos...|Gemelli annoiati, diavoli...|Gelangweilte Teufelszwillinge|Az unatkozó ikrek ördögök...
m11|The First Intruder|El primer intruso|Le premier intrus|O primeiro intruso|Il primo intruso|Der erste Eindringling|Az első betolakodó
m12|The Usa-chan Incident|El incidente Usa-chan|L'incident Usa-chan|O incidente Usa-chan|L'incidente Usa-chan|Der Usa-chan-Vorfall|Az Usa-chan-eset
m13|No-Snacks Declaration|Declaración: ¡sin dulces!|Interdit de goûter !|Declaração: sem doces!|Dichiarazione: niente dolci!|Süßigkeitenverbot|Édességtilalom!
m14|If You Get a Cavity...|Si te sale una caries...|Si tu as une carie...|Se você tiver cárie...|Se ti viene una carie...|Wenn du Karies kriegst...|Ha kilyukad a fogad...
m15|Clumsy and Negative|Torpe y negativo|Maladroit et négatif|Desajeitado e negativo|Goffo e negativo|Ungeschickt und negativ|Ügyetlen és pesszimista
m16|A Surprising Story from the Past|Una sorpresa del pasado|Une surprise du passé|Uma surpresa do passado|Una sorpresa dal passato|Überraschung von früher|Meglepő történet a múltból
m17|What Is True Strength?|¿Qué es la verdadera fuerza?|La vraie force ?|O que é a verdadeira força?|Cos'è la vera forza?|Was ist wahre Stärke?|Mi az igazi erő?
m18|Even So Tamaki Moves Forward|Aun así, Tamaki avanza|Malgré tout, Tamaki avance|Mesmo assim, Tamaki avança|Eppure Tamaki va avanti|Und doch geht Tamaki weiter|Tamaki mégis előre néz
m19|Our World Is Just the Two of Us|Nuestro mundo de dos|Notre monde à deux|Nosso mundo de dois|Il nostro mondo a due|Unsere Welt zu zweit|A világunk csak kettőnké
m20|Lovely Item: Honey|Artículo adorable: Honey|Objet adorable : Honey|Item adorável: Honey|Articolo adorabile: Honey|Süßes Ding: Honey|Cuki tárgy: Honey
m21|Haruhi's Simple Question|La simple duda de Haruhi|La simple question de Haruhi|A simples dúvida de Haruhi|La semplice domanda di Haruhi|Haruhis einfache Frage|Haruhi egyszerű kérdése
m22|How the Host Club Was Born|Cómo nació el Host Club|La naissance du Host Club|Como nasceu o Host Club|Com'è nato l'Host Club|Wie der Host Club entstand|Így született a Host Club
med1|Tamaki Ending|Final de Tamaki|Fin de Tamaki|Final de Tamaki|Finale di Tamaki|Tamaki-Ende|Tamaki-befejezés
med2|Kyoya Ending|Final de Kyoya|Fin de Kyoya|Final de Kyoya|Finale di Kyoya|Kyoya-Ende|Kyoya-befejezés
med3|Hikaru Ending|Final de Hikaru|Fin de Hikaru|Final de Hikaru|Finale di Hikaru|Hikaru-Ende|Hikaru-befejezés
med4|Kaoru Ending|Final de Kaoru|Fin de Kaoru|Final de Kaoru|Finale di Kaoru|Kaoru-Ende|Kaoru-befejezés
med5|Honey Ending|Final de Honey|Fin de Honey|Final de Honey|Finale di Honey|Honey-Ende|Honey-befejezés
med6|Mori Ending|Final de Mori|Fin de Mori|Final de Mori|Finale di Mori|Mori-Ende|Mori-befejezés
med7|Normal Ending|Final normal|Fin normale|Final normal|Finale normale|Normales Ende|Normál befejezés
t1a|These are action icons./Choose one to decide what to do.|Estos son los iconos de acción./Elige uno para decidir qué hacer.|Voici les icônes d'action./Choisissez quoi faire.|Estes são os ícones de ação./Escolha um para decidir o que fazer.|Queste sono le icone d'azione./Scegline una per decidere cosa fare.|Das sind die Aktionssymbole./Wähle aus, was du tun willst.|Ezek az akcióikonok./Válassz egyet, mit szeretnél tenni.
t1b|Shows details about/the selected action|Aquí se explica/la acción elegida|Détails de l'action/sélectionnée|Detalhes da ação/selecionada|Dettagli dell'azione/selezionata|Details zur/gewählten Aktion|A kiválasztott/akció részletei
t2a|This graph shows host request rates./Each point represents one month./The point on the right is most recent|Este gráfico muestra las solicitudes./Cada punto es un día de club./El punto de la derecha es el último.|Ce graphique montre les demandes./Chaque point est un jour de club./Le point de droite est le dernier.|Este gráfico mostra os pedidos./Cada ponto é um dia de clube./O ponto da direita é o último.|Il grafico mostra le richieste./Ogni punto è un giorno del club./Il punto a destra è l'ultimo.|Die Grafik zeigt die Anfragen./Jeder Punkt ist ein Clubtag./Der rechte Punkt ist der neueste.|Ez a grafikon a kéréseket mutatja./Minden pont egy klubnap./A jobb oldali a legfrissebb.
t2b|Highest rates/are listed first|Ordenados de/mayor a menor|Du plus au moins/demandé|Do maior para/o menor|Dal più al meno/richiesto|Höchste Werte/stehen oben|A legmagasabbak/állnak felül
t2c|Request/Rate|Índice de/solicitudes|Taux de/demandes|Índice de/pedidos|Indice/richieste|Anfrage-/quote|Kérés-/arány
t2d|Press L/R to show/changes in past/charts|Pulsa L o R para/ver los gráficos/anteriores|L ou R : voir les/graphiques/précédents|Aperte L ou R/para ver gráficos/anteriores|Premi L o R per/vedere i grafici/precedenti|Mit L und R/ältere Grafiken/ansehen|L és R gombbal/láthatod a régi/grafikonokat
t2e|Debt remaining|Deuda restante|Dette restante|Dívida restante|Debito restante|Restschulden|Hátralévő tartozás
t3a|Expression and Background/will change with affection.|La expresión y el fondo/cambian según el afecto.|L'expression et le fond/changent selon l'affection.|A expressão e o fundo/mudam com o afeto.|Espressione e sfondo/cambiano con l'affetto.|Gesicht und Hintergrund/ändern sich mit Zuneigung.|Az arc és a háttér/a vonzalommal változik.
t3b|Current affection meters|Medidores de afecto actual|Jauges d'affection actuelles|Medidores de afeto atual|Indicatori di affetto attuale|Aktuelle Zuneigung|Jelenlegi vonzalom
t4a|These are topic icons/Choose one to pick what to talk/about.|Estos son los iconos de tema./Elige uno para decidir/de qué hablar.|Voici les icônes de sujet./Choisissez de quoi/parler.|Estes são os ícones de tema./Escolha um para decidir/sobre o que falar.|Queste sono le icone dei temi./Scegline una per decidere/di cosa parlare.|Das sind die Themensymbole./Wähle aus, worüber/du reden willst.|Ezek a témaikonok./Válassz egyet, miről/szeretnél beszélgetni.
t4b|Shows selected icons/details|Aquí se explica/el tema elegido|Détails du sujet/sélectionné|Detalhes do tema/selecionado|Dettagli del tema/selezionato|Details zum/gewählten Thema|A kiválasztott téma/részletei
"""
L = ['en', 'es', 'fr', 'pt-BR', 'it', 'de', 'hu']
out = {}
for row in T.strip().splitlines():
    k, *v = row.split('|')
    assert len(v) == 7, row
    out[k] = dict(zip(L, v))
Path(__file__).with_name('screen_labels.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
print(len(out), 'screen texts')
