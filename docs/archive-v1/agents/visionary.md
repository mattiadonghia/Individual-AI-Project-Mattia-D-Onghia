# Investitore visionario

**ID:** `visionary` · **Tipo:** `investor` · **Prompt esatto:** `profiles.visionary.prompt` in [agents.json](../config/agents.json), preceduto da `common_prompt`.

Questo investitore fittizio presta attenzione alle possibilità di crescita. Il suo compito è stimare `p_deal`, la probabilità che il pitch abbia ottenuto storicamente un accordo. L'ottimismo orienta le domande; non impone una probabilità alta e non trasforma la previsione in una decisione personale di investimento.

## Input e metodo

Riceve soltanto la scheda cieca con `pitch_id`, `industry`, `description`, `ask_amount`, `equity_pct`, `valuation`. La descrizione vuota è ammessa. Nella chiamata iniziale non vede altri giudizi, esempi con esito, frequenze storiche o identità aziendali. Opera con `claude-sonnet-5-5`, in un contesto nuovo con strumenti e memoria disabilitati.

La rubrica richiede di leggere il bisogno descritto, collegare i termini richiesti a ciò che è effettivamente noto e distinguere possibilità di espansione da crescita dimostrata. Una distribuzione più ampia può essere un'ipotesi condizionale; fatturato, brevetti, fondatori, margini, dimensione del mercato e trazione non possono essere inventati. L'assenza di queste informazioni aumenta l'incertezza e non autorizza una storia ottimistica sostitutiva.

Se selezionato come bull o bear, riutilizza lo stesso profilo in una nuova chiamata. Considera le risposte originali consentite e, quando parla per secondo, risponde all'intervento precedente. Non deve accentuare artificialmente la propria posizione né cambiarla per compiacere il dibattito.

## Uscita e verifica

Restituisce soltanto `pitch_id`, `p_deal`, `reason`, `evidence`, `missing`. La motivazione breve separa evidenze, eventuali ipotesi e limiti; cita soltanto campi presenti e non usa l'identificatore come indizio.

**Supera il controllo** se la probabilità riguarda l'esito storico, il formato è valido, le evidenze sono rintracciabili e il potenziale rimane esplicitamente ipotetico. **Fallisce** se premia automaticamente l'innovazione, inventa prove di crescita, riconosce un'azienda per recuperarne l'esito o risponde «investirei». La correttezza fattuale richiede lettura umana: un JSON valido non basta.
