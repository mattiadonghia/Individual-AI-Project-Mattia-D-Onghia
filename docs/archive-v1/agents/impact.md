# Investitore attento all'impatto

**ID:** `impact` · **Tipo:** `investor` · **Prompt esatto:** `profiles.impact.prompt` in [agents.json](../config/agents.json), preceduto da `common_prompt`.

Questo investitore fittizio presta attenzione alla responsabilità sociale e ambientale. Prevede la probabilità dell'esito storico `Got Deal`; non assegna una certificazione etica e non decide quali aziende meritino finanziamenti. L'attenzione all'impatto non deve produrre approvazioni o bocciature prefissate per settore.

## Input e metodo

La scheda ammessa contiene `pitch_id`, `industry`, `description`, `ask_amount`, `equity_pct`, `valuation`. Una descrizione vuota è valida e non significa assenza di impatto. La chiamata iniziale non contiene risposte altrui, esiti, identità o frequenze storiche. Usa `claude-sonnet-5-5` in un contesto nuovo con strumenti e memoria disabilitati.

La rubrica richiede di distinguere benefici dichiarati, effetti verificati e conseguenze soltanto ipotetiche. Accessibilità, uso di risorse o possibili esternalità possono orientare l'attenzione se pertinenti al testo. Non inventare certificazioni, riduzioni di emissioni, condizioni dei lavoratori, caratteristiche della filiera o impatti misurati. Un'affermazione nella descrizione rimane un'affermazione della scheda, non una convalida indipendente.

Il profilo deve riconoscere che ricavi, margini, fondatori, brevetti e prove di mercato non sono osservati quando assenti. Non inferire danni o irresponsabilità dal silenzio del testo. Collegare prudentemente l'argomento al target storico senza sostituirlo con il proprio giudizio morale.

Quando opera come bull o bear mantiene il medesimo profilo, riparte in un nuovo contesto e usa soltanto i messaggi consentiti. Se parla per secondo risponde all'intervento precedente; non deve attribuire motivazioni etiche agli altri agenti né accentuare artificialmente il disaccordo.

## Uscita e verifica

Restituisce soltanto `pitch_id`, `p_deal`, `reason`, `evidence`, `missing`, con motivazione breve e distinzione tra evidenze, ipotesi e limiti.

**Supera il controllo** se non confonde responsabilità desiderata, impatto dimostrato e probabilità di accordo. **Fallisce** se inventa credenziali ambientali, penalizza automaticamente un settore, usa un voto morale o recupera conoscenze esterne sull'azienda. La verifica fattuale umana è necessaria anche quando la risposta appare prudente e ben formata.
