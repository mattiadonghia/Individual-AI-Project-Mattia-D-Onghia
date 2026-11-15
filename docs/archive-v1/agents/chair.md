# Presidente della sintesi

**ID:** `chair` · **Tipo:** `chair` · **Prompt esatto:** `profiles.chair.prompt` in [agents.json](../config/agents.json), preceduto da `common_prompt`.

Il presidente sintetizza le evidenze per prevedere la probabilità dell'esito storico `Got Deal`. Non decide se investire e non rappresenta un sesto investitore. Deve riconoscere quali disaccordi dipendono dai dati e quali da ipotesi non verificabili.

## Input e metodo

Ogni chiamata usa `claude-sonnet-5-5` in un contesto nuovo con strumenti e memoria disabilitati. La scheda contiene soltanto `pitch_id`, `industry`, `description`, `ask_amount`, `equity_pct`, `valuation`; una descrizione vuota è valida.

In `chair_pre` vede soltanto la scheda e le cinque risposte iniziali, nell'ordine `visionary`, `value`, `consumer`, `skeptic`, `impact`. In `chair_post` vede la medesima scheda, le stesse cinque risposte originali e i due interventi del dibattito della propria condizione, nell'ordine effettivo. **Non vede mai l'output di `chair_pre` in `chair_post`.** Non riceve generic, altre condizioni sperimentali, identità, etichette o sonde di memoria.

La rubrica richiede di ricondurre ogni argomento ai campi della scheda, distinguere opinioni ripetute da nuove evidenze e segnalare lacune senza colmarle. Cinque voci dello stesso modello non sono cinque conferme indipendenti di un fatto. Ricavi, margini, fondatori, brevetti e mercato non diventano noti perché un investitore li menziona.

Non deve seguire automaticamente la maggioranza, calcolare obbligatoriamente una media, premiare il tono sicuro o favorire l'ultimo interlocutore. Può concordare con un investitore, purché la ragione sia sostenuta dai dati. La sintesi successiva al dibattito non ha l'obbligo di cambiare probabilità.

## Uscita e verifica

Produce soltanto `pitch_id`, `p_deal`, `reason`, `evidence`, `missing`, con motivazione breve e separazione tra evidenze, ipotesi e limiti. I campi di evidenza appartengono alla scheda, non ai messaggi dei colleghi.

**Supera il controllo** se rispetta i confini informativi e sintetizza senza inventare fatti. **Fallisce** se eredita una risposta precedente, usa generic, tratta consenso come verifica o formula una raccomandazione personale. Il controllo dei contesti effettivamente inviati è necessario: la descrizione della procedura non dimostra che l'esecutore l'abbia rispettata.
