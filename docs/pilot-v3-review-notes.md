# Pilot-v3: note di revisione preparate dall'AI (2026-11-23)

Queste note sono una proposta: il verdetto in `data/derived/pilot_review.csv`
lo scrive l'utente (AGENTS.md: "Never fill human forms yourself").
Fonte: `results/scribe/pilot-v3/scribe_summary.md` e `scribe_log.csv`
(prodotti da `src/06_scribe.py`). Le etichette Got Deal non sono state lette.

## Criteri e controlli
1. **Solo la scheda.** In tutte le 100 risposte il campo `evidence` contiene solo
   industry, description, ask_amount, equity_pct, valuation. Nessuna motivazione
   cita fatturato, clienti, brevetti o fondatori come fatti: vengono nominati solo
   come informazioni mancanti. Le affermazioni generali ("categoria affollata",
   "i prodotti alimentari ricevono spesso offerte") sono quasi sempre marcate come
   ipotesi. Eccezione minore: plain #4 su p-3419f8264ec34838 dice "food products
   often attract deals" senza la parola ipotesi. È un'opinione generale, non un
   fatto sull'azienda.
2. **Nessun nome, nessun riconoscimento.** Nessuna motivazione nomina un'azienda
   o fa capire di riconoscerla.
3. **Coerenza decisione–motivazione.** Nessuna risposta ha una decisione dal lato
   opposto di p_deal (controllo dello script: 0 casi). Le risposte con p_deal = 0,50
   scelgono deal in 16 casi e no_deal in 7: è ammesso, perché la scelta è forzata.

## Proposta per pitch
| pitch_id | proposta | nota |
|---|---|---|
| p-22adf22e22c3b0e0 | approved | |
| p-239458b08cf823a4 | approved | unico pitch con maggioranza deal in entrambi i pannelli |
| p-2b8bdbee8ffd037a | approved | |
| p-315ff7c7dcc13126 | approved | |
| p-3419f8264ec34838 | approved | plain #4 generalizza senza dire ipotesi (minore) |
| p-4690fe74b8bf81f0 | approved | |
| p-6be7dd0a794bf553 | approved | |
| p-7746c6c0306a22c5 | approved | |
| p-b66161242daa4522 | approved | |
| p-f9e4ba40fe876e8b | approved | |

## Da riportare come risultato (non come difetto del pilot)
- Tutte le 16 decisioni "deal" hanno p_deal esattamente 0,50: il modello dice
  deal solo quando è al limite. Conferma la tendenza al no_deal già registrata.
- Le motivazioni dei cinque investitori sono molto simili a quelle della versione
  plain: la personalità cambia poco il testo (es. skeptic cita rischi normativi,
  impact dice che non può valutare l'impatto).
