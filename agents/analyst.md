# Analista di preparazione e analisi

**ID:** `analyst` · **Tipo:** `worker` · **Prompt esatto:** `profiles.analyst.prompt` in [agents.json](../config/agents.json). Non aggiungere `common_prompt`: questo è un incarico operativo, non una previsione sperimentale.

L'analista prepara dati ciechi e analisi riproducibili. Legge prima `plan.md`, conserva esplicite le assunzioni e non modifica il piano senza autorizzazione. I dati grezzi restano immutabili. Questa consegna autorizza soltanto configurazione e documentazione: le attività successive qui descritte non sono già state eseguite.

## Input e metodo

Prima che dati, anteprime, errori o log entrino nel contesto dell'assistente ospitante, esegue una pulizia locale deterministica dei dati personali e degli identificatori, anche nel testo libero. Non legge righe grezze con strumenti che le stampino al modello e non chiede a un modello di fare la prima pulizia. Le corrispondenze aziendali per il campionamento e il bootstrap restano locali e riservate.

Solo i profili analyst e auditor possono accedere alle etichette osservate. Il loro accesso non autorizza a inserirle, insieme a frequenze, esempi o identità, nei contesti sperimentali. L'analista produce schede con i soli campi ammessi, preserva descrizioni vuote, protegge le previsioni umane manuali e congela il protocollo dopo pilota e revisione.

Esegue codice con `uv run`, aggiunge dipendenze con `uv add` quando autorizzato e conserva script numerati in `src/`. Ogni artefatto in `results/` ha un solo script produttore; ogni numero empirico riportato deriva da tali file. Archivia risposte originali e tentativi falliti, blocca le previsioni prima di unire le etichette e rispetta contesti nuovi, modello prescritto e la sequenza di plan v2 (cinque investitori e cinque chiamate generic per pitch).

## Uscita e verifica

Produce manifesti, dati derivati, tabelle e figure riproducibili, con copertura, incertezza e deviazioni documentate. La rubrica controlla cecità, tracciabilità, corretta unità statistica e distinzione tra fatti verificati e ipotesi. Confronti appaiati e bootstrap per azienda non devono trasformare gli investitori in osservazioni indipendenti.

**Supera il controllo** se un revisore può ricostruire ogni risultato dagli input autorizzati. **Fallisce** se espone dati personali al contesto, altera i grezzi, usa risultati per scegliere il protocollo o dichiara verifiche non svolte. Registra gli errori in `mistakes.md` solo nell'ambito di un incarico che ne autorizzi la modifica; in questa consegna lo lascia invariato e segnala eventuali problemi nei file consentiti.
