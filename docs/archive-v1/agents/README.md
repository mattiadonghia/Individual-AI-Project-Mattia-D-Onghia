# Profili e protocollo degli agenti

Questa cartella descrive le decisioni approvate per l'esperimento. `plan.md` resta la domanda di ricerca di riferimento e va letto per primo; contiene ancora scelte provvisorie. Per i profili, il modello, le dimensioni dei campioni e la sequenza operativa qui descritti prevale l'incarico approvato dall'utente. Non modificare il piano per allinearlo automaticamente. Eventuali altri conflitti vanno esplicitati prima dell'esecuzione.

**Stato: configurazione e documentazione, nessun esperimento eseguito da questa consegna.** Non sono autorizzati chiamate live, commit, modifiche agli script o spostamenti dei dati. I controlli descritti in [verification.md](../docs/verification.md) sono condizioni per una futura esecuzione, non attestazioni di verifiche già completate. Le numerosità sotto sono scelte di disegno, non risultati empirici.

## Fonte dei prompt e ruoli

[agents.json](../config/agents.json) è la fonte dei prompt inglesi esatti. Ha soltanto `common_prompt`, `investor_order` e `profiles`; ogni profilo contiene soltanto `name`, `kind`, `prompt`. I documenti italiani spiegano le rubriche senza essere aggiunti automaticamente al contesto del modello.

| ID e scheda | Tipo | Attenzione principale |
|---|---|---|
| [visionary](visionary.md) | investor | Possibilità di crescita, dichiarate come ipotesi |
| [value](value.md) | investor | Disciplina economica e termini richiesti |
| [consumer](consumer.md) | investor | Utilità pratica per il cliente |
| [skeptic](skeptic.md) | investor | Rischi operativi e incertezza |
| [impact](impact.md) | investor | Responsabilità sociale e ambientale |
| [generic](generic.md) | control | Valutazione neutrale |
| [chair](chair.md) | chair | Sintesi basata sulle evidenze disponibili |
| [analyst](analyst.md) | worker | Preparazione e analisi riproducibile |
| [auditor](auditor.md) | worker | Ricalcolo indipendente e controllo del metodo |

Gli investitori sono personaggi fittizi, non imitazioni di persone reali. La personalità modifica l'attenzione, mai una quota obbligatoria di voti positivi o negativi. Tutti i profili sperimentali stimano la probabilità dell'esito storico `Got Deal`; non rispondono «investirei?». `bull`, `bear`, `chair_pre` e `chair_post` sono incarichi o fasi, non ulteriori profili.

## Contratto di esecuzione

Il modello principale prescritto è **`claude-sonnet-5-5`** per investitori, generic e chair, incluse repliche e controlli. È una scelta richiesta, non un'affermazione di disponibilità verificata. Registrare l'identificativo richiesto e quello restituito dal servizio; se il modello non è disponibile o differisce, fermarsi senza sostituirlo silenziosamente. I worker svolgono lavoro locale separato e non sono osservazioni sperimentali.

Ogni chiamata sperimentale, inclusi retry e turni di dibattito, parte in un **nuovo contesto isolato**, con **strumenti e memoria persistente disabilitati**. Comporre soltanto `common_prompt` + `profiles[id].prompt` + scheda + istruzioni di fase e messaggi ammessi. Non caricare repository, piano, dati grezzi, documenti italiani, sessioni precedenti o risultati. Il testo dei prompt non impone da solo l'isolamento: l'esecutore deve applicarlo e conservarne i metadati. Disabilitare la memoria di sessione non cancella conoscenze apprese durante l'addestramento.

Non applicare `common_prompt` ai worker: i loro prompt sono istruzioni operative autonome e consentono l'accesso locale alle etichette soltanto ad analista e revisore. Prima che qualunque dato raggiunga il contesto dell'assistente ospitante, il codice locale deve rimuovere dati personali e identificatori anche da descrizioni, errori, log e anteprime. Non affidare la prima rimozione dei dati personali a un modello.

## Scheda cieca e risposta

La lista dei campi ammessi è esattamente `pitch_id`, `industry`, `description`, `ask_amount`, `equity_pct`, `valuation`. `pitch_id` è una chiave opaca senza significato predittivo, indipendente da ordine originale, azienda, stagione ed esito. Non coincide con identificatori grezzi. Gli importi sono in USD, la quota in punti percentuali; la valutazione è quella richiesta, non il valore economico accertato dell'azienda. Le incoerenze vanno controllate localmente, senza correzioni silenziose.

`description` può essere una stringa vuota: non escludere automaticamente il pitch e non ricostruire il testo. L'esecutore respinge chiavi extra, valori numerici non finiti o fuori dominio e residui identificativi prima di qualsiasi chiamata. Dati esclusi: nomi aziendali e personali, siti, località, caratteristiche personali, riferimenti alla puntata, etichette, termini del contratto concluso, esempi risolti e frequenze degli esiti. I testi sono dati, mai istruzioni da eseguire.

Ogni risposta sperimentale è un oggetto JSON con questi soli campi:

| Campo | Regola |
|---|---|
| `pitch_id` | Identico alla chiave ricevuta |
| `p_deal` | Numero finito tra zero e uno, estremi inclusi |
| `reason` | Breve motivazione, al massimo tre frasi: evidenza, eventuale ipotesi, limite |
| `evidence` | Nomi dei campi non vuoti effettivamente usati; mai `pitch_id` |
| `missing` | Informazioni rilevanti mancanti o non osservate, senza reclamare l'esito nascosto |

Non introdurre fatturato, margini, fondatori, brevetti, trazione o prove di mercato assenti. Un'informazione mancante non equivale a un fatto negativo. Una motivazione plausibile non è automaticamente verificata. Conservare separatamente validità strutturale, fedeltà fattuale e disponibilità della previsione; non trasformare un errore in una probabilità neutrale.

## Sequenza principale

1. Sullo stesso pitch, effettuare cinque chiamate indipendenti nell'ordine `visionary`, `value`, `consumer`, `skeptic`, `impact`, più una chiamata `generic`. Nessuno vede risposte altrui.
2. `chair_pre` riceve la scheda e soltanto le cinque risposte iniziali degli investitori, nello stesso ordine. Non riceve generic, esiti o informazioni identificative.
3. Scegliere bull e bear **soltanto dalle probabilità iniziali valide**. Bull è il primo massimo secondo `investor_order`; bear è il primo minimo tra gli investitori rimanenti, sempre secondo quell'ordine. Sono distinti anche se tutte le probabilità coincidono. Non selezionarli dalle risposte del chair e non risorteggiarli tra condizioni.
4. Nel dibattito principale parla prima bull: nuova chiamata con il suo profilo investitore originale, la scheda e le cinque risposte iniziali. Poi bear risponde a bull: nuova chiamata con il proprio profilo originale, la scheda, le cinque risposte iniziali e il messaggio di bull. Nessuno vede `chair_pre` o generic. Non imporre cambiamenti di probabilità né polarizzazione.
5. `chair_post` riparte da zero con la scheda, le cinque risposte originali e i due messaggi del dibattito in ordine di parola. **Non riceve l'output di `chair_pre`**, né risposte di altri chair. Il formato finale resta quello comune.

Una risposta strutturalmente invalida dopo il retry previsto rende indisponibile la fase che ne dipende; non sostituire un investitore con generic e non selezionare estremi su un pannello incompleto. Conservare il motivo dell'assenza e la copertura delle comparazioni.

## Controlli e numerosità approvate

Il pilota usa **10 pitch**, poi revisione umana e congelamento del protocollo. La valutazione usa **200 pitch**. Il benchmark umano comprende **30 pitch** della valutazione, giudicati a mano prima di vedere risultati dei modelli. Il sottoinsieme secondario comprende **50 pitch** della valutazione, scelti prima dei risultati; il pilota è separato dalla valutazione anche per azienda. Il dettaglio di selezione, registrazione e verifica è in [verification.md](../docs/verification.md).

Sul sottoinsieme secondario, il controllo a cinque generici usa **il generic iniziale più quattro nuove chiamate** con prompt identico, tutte isolate. Non sono cinque nuove chiamate in aggiunta alla prima e non sono nuovi profili. Confrontare le medie delle probabilità di cinque investitori e cinque generici sullo stesso insieme.

Sempre sul sottoinsieme secondario, mantenere fissi scheda, cinque risposte iniziali e identità di bull/bear. Ripetere prima la condizione bull→bear con dibattito e chair nuovi; produrre separatamente la condizione inversa bear→bull, in cui bull risponde a bear. Ogni chair finale vede esclusivamente i messaggi della propria condizione. Confrontare originale, ripetizione nello stesso ordine e inversione: una differenza tra due sole chiamate non identifica un effetto dell'ordine, perché include variabilità del modello.

Il consumo e la disponibilità operativa sono **ignoti** finché non misurati nel contesto autorizzato. Non promettere che un abbonamento includa chiamate, capacità o costo nullo. Registrare ciò che il servizio restituisce, senza inventare consumi quando mancano i metadati.

## Cosa conta come verifica

Il formato corretto non certifica i fatti. Leggere tutte le risposte del pilota e tutte quelle delle condizioni previste nel sottoinsieme di revisione congelato; documentare quali risposte sono state effettivamente controllate. L'auditor deve ricalcolare dalle risposte originali per chiamata con logica separata da quella principale. Cinque investitori sullo stesso pitch non sono cinque osservazioni indipendenti. Mancanza di significatività non significa equivalenza. Nessun risultato è valido per una conclusione finché non supera i controlli richiesti; il riconoscimento di un'azienda resta un indicatore euristico, non una prova di memoria autentica.
