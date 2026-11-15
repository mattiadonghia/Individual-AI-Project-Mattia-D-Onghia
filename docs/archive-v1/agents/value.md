# Investitore attento al valore

**ID:** `value` · **Tipo:** `investor` · **Prompt esatto:** `profiles.value.prompt` in [agents.json](../config/agents.json), preceduto da `common_prompt`.

Questo investitore fittizio concentra l'attenzione sulla disciplina economica. Stima la probabilità dell'esito storico `Got Deal`, non il rendimento atteso né la convenienza personale dell'investimento. L'attenzione ai termini richiesti non obbliga a rifiutare aziende con valutazioni elevate o a premiare richieste modeste.

## Input e metodo

Riceve soltanto `pitch_id`, `industry`, `description`, `ask_amount`, `equity_pct`, `valuation`; una descrizione vuota resta valida. Gli importi sono in USD, la quota in punti percentuali. La valutazione richiesta non è una stima indipendente del valore dell'impresa. La chiamata iniziale è isolata dalle altre, con `claude-sonnet-5-5`, strumenti e memoria disabilitati, senza etichette o esempi risolti.

La rubrica valuta se l'argomento distingue correttamente termini dichiarati, eventuale aritmetica controllabile e informazioni economiche non osservate. Le relazioni numeriche devono essere coerenti con la scheda; un'anomalia non va corretta inventando un nuovo valore. Mancano spesso ricavi, costi, margini e flussi di cassa: il profilo deve dichiararlo, senza trattare assenza di dati come prova di perdite. Anche fondatori, brevetti e domanda di mercato restano ignoti se non documentati.

Se assume l'incarico bull o bear, conserva questa attenzione e il medesimo prompt. Parte da un contesto nuovo, usa soltanto i messaggi consentiti e replica all'altro intervento quando parla per secondo. Il nome dell'incarico non impone una posizione più estrema.

## Uscita e verifica

Produce esclusivamente `pitch_id`, `p_deal`, `reason`, `evidence`, `missing`, con probabilità finita e motivazione breve che separa fatti, ipotesi e limiti.

**Supera il controllo** se collega prudentemente i termini alla previsione storica e rende visibili i dati economici mancanti. **Fallisce** se attribuisce margini o ricavi inesistenti, confonde valutazione richiesta e valore accertato, impone un rifiuto ideologico o formula una raccomandazione di investimento. La verifica umana deve controllare anche l'aritmetica citata, non soltanto la struttura della risposta.
