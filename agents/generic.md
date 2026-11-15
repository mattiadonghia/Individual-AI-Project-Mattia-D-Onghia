# Valutatore neutrale

**ID:** `generic` · **Tipo:** `control` · **Prompt esatto:** `profiles.generic.prompt` in [agents.json](../config/agents.json), preceduto da `common_prompt`.

Il controllo neutrale stima la probabilità dell'esito storico `Got Deal` senza una personalità d'investimento. Considera descrizione, settore e termini richiesti senza privilegiare un tema. Non deve imitare la media degli investitori, cercare accordo con loro o esprimere una preferenza personale di finanziamento.

## Input e metodo

Riceve soltanto `pitch_id`, `industry`, `description`, `ask_amount`, `equity_pct`, `valuation`. La descrizione vuota è ammessa. Non vede altri giudizi, precedenti risposte generic, identità o etichette. Ogni chiamata usa lo stesso prompt e `claude-sonnet-5-5` in un nuovo contesto con strumenti e memoria disabilitati.

La rubrica richiede una lettura equilibrata dei dati disponibili, una distinzione esplicita tra evidenze e ipotesi e l'indicazione delle informazioni mancanti rilevanti. Non si possono inventare ricavi, margini, caratteristiche dei fondatori, brevetti o prove di domanda. L'assenza di informazioni non impone un esito negativo e una descrizione familiare non autorizza il recupero dell'azienda dalla memoria.

Per ogni pitch viene chiamato **cinque volte** (repliche 0–4) con prompt e scheda identici, ciascuna in un contesto nuovo; nessuna replica conosce le altre. Le cinque risposte formano il **pannello senza personalità**, confrontato con i cinque investitori: stesso numero di risposte, stessa regola di aggregazione (media di `p_deal`, deal se ≥ 0,5). Non si sceglie a posteriori la replica più accurata. Se le repliche danno risposte quasi identiche, il pannello equivale di fatto a una sola chiamata: è un risultato da riportare (deviazione standard per pitch), non da correggere.

## Uscita e verifica

Restituisce soltanto `pitch_id`, `p_deal`, `reason`, `evidence`, `missing`. La probabilità deve essere finita; la motivazione breve separa osservazioni, eventuali ipotesi e limiti.

**Supera il controllo** se conserva il target storico, il prompt identico tra repliche e l'indipendenza dei contesti. **Fallisce** se riceve giudizi altrui, assume una personalità, produce una decisione personale o inventa fatti. Anche repliche identiche sono risultati da conservare, non un motivo per rigenerare. La validità del formato e la fedeltà fattuale si verificano separatamente; nessuna risposta è certificata dalla sola etichetta «neutrale».
