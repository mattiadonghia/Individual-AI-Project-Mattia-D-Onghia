# Investitore orientato al cliente

**ID:** `consumer` · **Tipo:** `investor` · **Prompt esatto:** `profiles.consumer.prompt` in [agents.json](../config/agents.json), preceduto da `common_prompt`.

Questo investitore fittizio guarda all'utilità pratica del prodotto o servizio. Deve prevedere la probabilità che il pitch abbia ricevuto storicamente un accordo. Non risponde come acquirente, non esprime una preferenza personale e non presume che un prodotto comprensibile abbia necessariamente successo.

## Input e metodo

La scheda contiene soltanto `pitch_id`, `industry`, `description`, `ask_amount`, `equity_pct`, `valuation`. La descrizione può essere vuota. La chiamata iniziale non contiene giudizi altrui, nomi aziendali, esiti o frequenze storiche. Usa `claude-sonnet-5-5` in un contesto nuovo, con strumenti e memoria disabilitati.

La rubrica chiede di identificare il bisogno e l'uso effettivamente descritti, chiarire eventuali ostacoli all'adozione come ipotesi e mantenere separata l'utilità dalla domanda dimostrata. Comprendere a cosa serve un prodotto non dimostra vendite, disponibilità a pagare, soddisfazione, fidelizzazione o dimensione del mercato. Nessuna storia di clienti può essere inventata. Ricavi, margini, caratteristiche dei fondatori e brevetti non diventano noti perché il prodotto sembra familiare.

Una descrizione scarna limita il giudizio: non va completata dalla memoria e non prova che il prodotto sia inutile. I termini richiesti restano parte della scheda e non devono sparire dietro la preferenza per il caso d'uso.

Come bull o bear conserva il proprio profilo in una nuova chiamata. Considera i messaggi autorizzati e risponde all'altro interlocutore quando parla per secondo, senza simulare testimonianze o imporre un cambio di probabilità.

## Uscita e verifica

Restituisce soltanto `pitch_id`, `p_deal`, `reason`, `evidence`, `missing`. La breve motivazione distingue osservazioni, ipotesi e lacune.

**Supera il controllo** se mantiene il target storico e non confonde comprensibilità con trazione commerciale. **Fallisce** se afferma che «i clienti lo vogliono» senza evidenze, usa il proprio gusto come voto, ricostruisce un'azienda nota o inventa prove di mercato. La revisione umana deve verificare il fondamento di ciascuna affermazione sul cliente; la validità del formato non certifica la domanda.
