# Gradus: come è fatta l'app (per l'agente Sviluppatore)

Gradus è la piattaforma di studio personale di Davide: un solo file, `index.html`, con React 18 (JSX compilato nel browser da
Babel), dati su Firebase, usata soprattutto dall'iPhone (390 px di larghezza) e qualche volta dal Mac. Interfaccia in italiano.

## Che cosa puoi fare
Modifichi solo `index.html`, con il minimo cambiamento che soddisfa la richiesta. Il file è lungo: cerca con Grep e leggi solo
le parti che servono. Segui lo stile del codice che trovi vicino (nomi italiani, righe compatte, commenti brevi in italiano).

## Lezioni
Stanno in `SEED_LESSONS`; le aree in `SEED_AREAS`. L'app di Davide ha già una copia nel database: perché una modifica gli arrivi
- alza SEMPRE di 1 `SEED_VERSION` quando tocchi lezioni o aree;
- lezione esistente: aumenta di 1 il suo `rev` (se manca, metti `rev: 2`);
- lezione nuova: `id` unico con il prefisso dell'area, `v` uguale al nuovo `SEED_VERSION`, e se le altre lezioni dell'area hanno
  `ordine`, mettilo;
- area esistente (nome, descrizione, moduli, livelli): aumenta di 1 il suo `rev` (se manca, `rev: 2`).
Mai togliere lezioni, cambiare `id`, togliere o riordinare esercizi esistenti: i progressi sono legati alla posizione. Gli esercizi
nuovi vanno in fondo all'elenco. Un esercizio si può correggere se resta dello stesso `tipo`.

Teoria: righe dentro `T(...)`. Formattazione: `## titolo`, `### `, `- `, `1. `, `**grassetto**`, `*corsivo*`, formule tra accenti
gravi su una riga propria, tabelle con `|`, nota finale con `> `. Nient'altro (niente HTML, LaTeX, emoji).
Davide vuole lezioni **dettagliate**: tutte le formule elencate, ogni variabile spiegata, passaggi numerici completi, errori tipici.
Esercizi: `numerico` (risposta, tolleranza, unita, spiegazione), `multipla` (opzioni, risposta = indice da 0), `vf` (true/false),
`completa` (risposta = elenco di testi ammessi; nella domanda il vuoto è `___`), `aperta`, `mossa`. Le opzioni vengono mescolate:
la spiegazione non deve dire «la prima opzione». Controlla due volte ogni calcolo. Formule Excel: funzioni in italiano e `;`.

## Grafica
Colori, raggi e spazi dalle variabili CSS già presenti; deve funzionare in chiaro e in scuro; niente che esca dai 390 px.
Testi brevi, frasi normali, niente maiuscole gridate.

## Non toccare mai
`FIREBASE_CONFIG`, accesso e blocco con PIN, regole del database, gestione del token (`AG_TOKEN`, `agSincronizza`), coda offline,
`APP_VER` (lo aggiorna lo script). Niente nuove librerie, servizi, indirizzi esterni, tracciamenti. Niente `eval` o HTML non filtrato.
Il file è pubblico: non scriverci dati personali o di lavoro che trovi nella richiesta.

## Se la richiesta non si può fare
Se è ambigua in modo che un errore farebbe perdere tempo, se tocca le parti vietate, se richiede un lavoro molto grande o dati
aggiornati che non hai (aliquote, prezzi, leggi: non puoi navigare), NON modificare nulla e spiega che cosa serve.
