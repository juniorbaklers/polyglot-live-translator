/** Sonde sans capture : ne prend pas la session exclusive du moteur. */
export function diagnoseEngine(): Promise<{ok: boolean; message: string; version?: string; busy?: boolean}> {
  return new Promise(resolve => {
    const ws = new WebSocket("ws://127.0.0.1:47833");
    let finished = false;
    const finish = (result: {ok: boolean; message: string; version?: string; busy?: boolean}) => {
      if (finished) return;
      finished = true; clearTimeout(timeout); ws.close(); resolve(result);
    };
    const timeout = setTimeout(() => finish({ok: false, message: "Le moteur ne répond pas. Ouvrez DIAGNOSTIC_POLYGLOT.vbs dans votre dossier installé."}), 5000);
    ws.addEventListener("open", () => ws.send(JSON.stringify({type: "health.request"})), {once: true});
    ws.addEventListener("error", () => finish({ok: false, message: "Moteur arrêté ou démarrage échoué. Ouvrez DEMARRER_POLYGLOT.vbs, puis cliquez sur Vérifier la connexion."}), {once: true});
    ws.addEventListener("close", () => finish({ok: false, message: "Connexion fermée. Utilisez DIAGNOSTIC_POLYGLOT.vbs pour vérifier votre installation."}), {once: true});
    ws.addEventListener("message", event => {
      try {
        const value = JSON.parse(String(event.data));
        if (value.type !== "health.result" || value.engine !== "polyglot-local-free-v12") {
          finish({ok: false, message: "Moteur ancien ou incompatible. Mettez à jour le moteur et l’extension ensemble, puis utilisez REDEMARRER_POLYGLOT.vbs."});
          return;
        }
        finish({ok: true, version: value.version, busy: value.busy === true,
          message: `Moteur connecté${value.version ? ` · ${value.version}` : ""}${value.busy ? " · traduction en cours" : " · prêt"}.`});
      } catch { finish({ok: false, message: "Réponse locale invalide. Ouvrez DIAGNOSTIC_POLYGLOT.vbs."}); }
    });
  });
}
