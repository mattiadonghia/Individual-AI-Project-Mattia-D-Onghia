# Profili degli agenti (plan v2)

`plan.md` è il riferimento: leggerlo per primo. Questa cartella spiega in italiano i profili; i prompt inglesi esatti sono in [agents.json](../config/agents.json) e sono gli unici che arrivano al modello. La versione v1 (dibattito, chair, benchmark umano) è archiviata in [docs/archive-v1/](../docs/archive-v1/).

**Stato (1 dicembre 2026): esperimento concluso.** Le numerosità sotto erano scelte di disegno; i risultati sono nel [README](../README.md) principale.

## Ruoli

| ID e scheda | Tipo | Chiamate per pitch | Attenzione principale |
|---|---|---:|---|
| [visionary](visionary.md) | investitore | 1 | Possibilità di crescita, dichiarate come ipotesi |
| [value](value.md) | investitore | 1 | Disciplina economica e termini richiesti |
| [consumer](consumer.md) | investitore | 1 | Utilità pratica per il cliente |
| [skeptic](skeptic.md) | investitore | 1 | Rischi operativi e incertezza |
| [impact](impact.md) | investitore | 1 | Responsabilità sociale e ambientale |
| [generic](generic.md) | senza personalità | 5 | Nessuna lente: Claude "normale" con lo stesso prompt comune |
| [analyst](analyst.md) | worker | — | Preparazione e analisi riproducibile |
| [auditor](auditor.md) | worker | — | Ricalcolo indipendente |

Lo **scriba** non è un agente: è lo script [06_scribe.py](../src/06_scribe.py), che copia ogni risposta (probabilità e motivazione dichiarata) in `results/scribe/RUN/` senza alcuna chiamata a un modello e senza leggere le etichette. Così il registro non può inventare o riassumere male.

Gli investitori sono personaggi fittizi, non imitazioni di persone reali. La personalità cambia l'attenzione, non impone voti. Tutti stimano `p_deal`, la probabilità dell'esito storico `Got Deal`, non «investirei?».

## Le due domande

1. **Personalità contro Claude normale:** media dei cinque investitori contro media delle cinque chiamate `generic`. Stesso numero di risposte, stesso prompt comune, stessa scheda: l'unica differenza è il testo della personalità.
2. **Accordo con gli squali reali:** ogni pannello confrontato con `Got Deal`, accanto alla baseline "classe più frequente" e alla regressione logistica, entrambe allenate solo sul train.

## Regole di esecuzione

- Modello `claude-sonnet-5-5`, effort medium, solo abbonamento, nessun fallback.
- Ogni chiamata parte in un **contesto nuovo**, con strumenti, ricerca web, MCP, memoria e hook disabilitati ([transport.py](../src/my_analysis/transport.py)). Nessuna chiamata vede la risposta di un'altra.
- Il modello vede solo la scheda cieca: `pitch_id`, `industry`, `description`, `ask_amount`, `equity_pct`, `valuation`. Mai nomi, etichette, esiti, questo repository o i risultati.
- Disabilitare gli strumenti non cancella ciò che il modello ha imparato in addestramento: per questo esistono le sonde di memoria, eseguite dopo il blocco delle previsioni. La sonda con il nome dell'azienda si fa solo se nel dataset ci sono i nomi dei fondatori e nessuno compare nel nome dell'azienda (controllo fatto dal codice in locale).
- I pitch vengono elaborati in un ordine casuale fissato (per `pitch_id`): se i limiti d'uso fermano la valutazione, i primi N pitch (almeno 150) restano un campione casuale.

## Risposta

Ogni risposta è un oggetto JSON con esattamente `pitch_id`, `p_deal`, `decision`, `reason`, `evidence`, `missing`. `decision` è la scelta secca, `deal` o `no_deal`: la scelta del pannello è la maggioranza dei cinque (almeno 3 su 5). È stata aggiunta dopo il primo pilot, in cui tutte le probabilità stavano tra 0,30 e 0,50. `reason` è la motivazione dichiarata, non il ragionamento interno del modello, che non è osservabile.
