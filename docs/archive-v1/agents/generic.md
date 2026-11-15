# Valutatore neutrale

**ID:** `generic` · **Tipo:** `control` · **Prompt esatto:** `profiles.generic.prompt` in [agents.json](../config/agents.json), preceduto da `common_prompt`.

Il controllo neutrale stima la probabilità dell'esito storico `Got Deal` senza una personalità d'investimento. Considera descrizione, settore e termini richiesti senza privilegiare un tema. Non deve imitare la media degli investitori, cercare accordo con loro o esprimere una preferenza personale di finanziamento.

## Input e metodo

Riceve soltanto `pitch_id`, `industry`, `description`, `ask_amount`, `equity_pct`, `valuation`. La descrizione vuota è ammessa. Non vede altri giudizi, dibattito, output del chair, precedenti risposte generic, identità o etichette. Ogni chiamata usa lo stesso prompt e `claude-sonnet-5-5` in un nuovo contesto con strumenti e memoria disabilitati.

La rubrica richiede una lettura equilibrata dei dati disponibili, una distinzione esplicita tra evidenze e ipotesi e l'indicazione delle informazioni mancanti rilevanti. Non si possono inventare ricavi, margini, caratteristiche dei fondatori, brevetti o prove di domanda. L'assenza di informazioni non impone un esito negativo e una descrizione familiare non autorizza il recupero dell'azienda dalla memoria.

Nella valutazione principale viene chiamato una volta per pitch. Sul sottoinsieme secondario di cinquanta pitch, il controllo a cinque generici riusa questa risposta iniziale e aggiunge quattro chiamate nuove. Nessuna replica conosce le precedenti. Si confrontano aggregati costruiti con lo stesso numero di risposte, senza selezionare il generic più accurato dopo aver visto le etichette.

## Uscita e verifica

Restituisce soltanto `pitch_id`, `p_deal`, `reason`, `evidence`, `missing`. La probabilità deve essere finita; la motivazione breve separa osservazioni, eventuali ipotesi e limiti.

**Supera il controllo** se conserva il target storico, il prompt identico tra repliche e l'indipendenza dei contesti. **Fallisce** se riceve giudizi altrui, assume una personalità, produce una decisione personale o inventa fatti. Anche repliche identiche sono risultati da conservare, non un motivo per rigenerare. La validità del formato e la fedeltà fattuale si verificano separatamente; nessuna risposta è certificata dalla sola etichetta «neutrale».
