// Page « IA en ligne » de l'extension Polyglot : dialogue avec le moteur local (127.0.0.1).
"use strict";
const ENGINE = "ws://127.0.0.1:47833";
const state = document.getElementById("state");
const pending = new Map();
let socket = null;
let presets = { translation: {}, speech: {} };
let stored = {};

// Affiche l'etat de la connexion au moteur en haut de la page.
function setState(text, kind) {
  state.textContent = text;
  state.className = "state" + (kind ? " " + kind : "");
}

// Ouvre la connexion WebSocket au moteur local ; reconnexion automatique s'il redemarre.
function connect() {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(ENGINE);
    ws.onopen = () => resolve(ws);
    ws.onerror = () => reject(new Error("Moteur Polyglot injoignable. Lancez DEMARRER_POLYGLOT.vbs puis rechargez cette page."));
    ws.onclose = () => { if (socket === ws) { socket = null; setState("Connexion au moteur perdue. Rechargez la page.", "error"); } };
    ws.onmessage = (event) => {
      let data;
      try { data = JSON.parse(event.data); } catch { return; }
      if (data.type === "cloud.result" && pending.has(data.id)) {
        pending.get(data.id)(data);
        pending.delete(data.id);
      }
    };
  });
}

// Envoie un message 'cloud.*' au moteur et attend sa reponse (Promise), reliee par 'id'.
function request(type, extra = {}) {
  return new Promise((resolve, reject) => {
    if (!socket) { reject(new Error("Moteur non connecté.")); return; }
    const id = crypto.randomUUID();
    const timer = setTimeout(() => { pending.delete(id); reject(new Error("Le moteur ne répond pas.")); }, 60000);
    pending.set(id, (data) => {
      clearTimeout(timer);
      if (data.error) reject(new Error(data.error)); else resolve(data);
    });
    socket.send(JSON.stringify({ type, id, ...extra }));
  });
}

// Renvoie la section 'translation' (traduction) ou 'speech' (reconnaissance vocale) de la page.
function section(name) { return document.querySelector(`section[data-section="${name}"]`); }

// Lit les champs d'une section (service, modele, adresse, cle). La cle vide = garder l'ancienne.
function values(name) {
  const box = section(name);
  return {
    enabled: box.querySelector(".enabled").checked,
    provider: box.querySelector(".provider").value,
    url: box.querySelector(".url").value.trim(),
    model: box.querySelector(".model").value.trim(),
    key: box.querySelector(".key").value.trim(),
  };
}

// Affiche un message (vert si ok, rouge sinon) sous une section.
function say(name, text, ok) {
  const result = section(name).querySelector(".result");
  result.textContent = text;
  result.className = "result " + (ok ? "ok" : "error");
}

// Quand on change de service : remplit le modele et l'adresse par defaut du service.
function applyProvider(name, keepModel) {
  const box = section(name);
  const provider = box.querySelector(".provider").value;
  const preset = presets[name][provider] || {};
  const url = box.querySelector(".url");
  url.readOnly = provider !== "custom";
  if (provider !== "custom" || !url.value) url.value = preset.url || "";
  if (!keepModel) box.querySelector(".model").value = preset.model || "";
  const link = box.querySelector(".keys");
  link.style.display = preset.keys ? "" : "none";
  if (preset.keys) link.href = preset.keys;
  const part = stored[name] || {};
  const key = box.querySelector(".key");
  const relay = provider === "guelaglou";
  key.closest(".row").previousElementSibling.textContent = relay ? "Code d'accès (donné par l'administrateur)" : "Clé API";
  box.querySelector(".model").readOnly = relay;
  if (relay) box.querySelector(".model").value = part.provider === "guelaglou" ? part.model : "auto";
  key.placeholder = part.hasKey && part.provider === provider
    ? (relay ? `Code enregistré ${part.keyHint} — laissez vide pour le garder`
             : `Clé enregistrée ${part.keyHint} — laissez vide pour la garder`)
    : (relay ? "Collez ici votre code d'accès GUELAGLOU" : "Collez ici votre clé API (réservé à l'administrateur)");
}

// Remplit la page avec les reglages enregistres (la cle n'est jamais renvoyee, seulement un indice).
function fill(data) {
  presets = { translation: data.providers, speech: data.speechProviders };
  stored = data.config;
  for (const name of ["translation", "speech"]) {
    const box = section(name);
    const select = box.querySelector(".provider");
    select.innerHTML = "";
    for (const [key, preset] of Object.entries(presets[name])) {
      const option = document.createElement("option");
      option.value = key;
      option.textContent = preset.label;
      select.appendChild(option);
    }
    const part = stored[name];
    select.value = part.provider;
    box.querySelector(".enabled").checked = part.enabled;
    box.querySelector(".url").value = part.url;
    box.querySelector(".model").value = part.model;
    box.querySelector(".key").value = "";
    applyProvider(name, true);
  }
  setState(data.active ? "Connecté au moteur. IA en ligne active : " + data.active
                       : "Connecté au moteur. Mode 100 % local (aucune IA en ligne active).", "ok");
}

// Desactive un bouton pendant une operation (enregistrer, tester) et le reactive apres.
async function busy(button, work) {
  const label = button.textContent;
  button.disabled = true;
  button.textContent = "…";
  try { await work(); } finally { button.disabled = false; button.textContent = label; }
}

for (const name of ["translation", "speech"]) {
  const box = section(name);
  box.querySelector(".provider").addEventListener("change", () => {
    applyProvider(name, false);
    say(name, "Collez la clé de ce service, puis cliquez « Lister les modèles » ou « Tester ».", true);
  });
  box.querySelector(".reveal").addEventListener("click", (event) => {
    const key = box.querySelector(".key");
    key.type = key.type === "password" ? "text" : "password";
    event.target.textContent = key.type === "password" ? "Afficher" : "Masquer";
  });
  box.querySelector(".list").addEventListener("click", (event) => busy(event.target, async () => {
    say(name, "Recherche des modèles disponibles…", true);
    try {
      const data = await request("cloud.models", { section: name, part: values(name) });
      const list = document.getElementById("models-" + name);
      list.innerHTML = "";
      for (const model of data.models) {
        const option = document.createElement("option");
        option.value = model;
        list.appendChild(option);
      }
      const field = box.querySelector(".model");
      if (data.pick && !data.models.includes(field.value)) field.value = data.pick;
      say(name, `${data.models.length} modèles trouvés. Choisi : ${field.value || "—"} (cliquez dans le champ pour en choisir un autre).`, true);
    } catch (error) { say(name, error.message, false); }
  }));
  box.querySelector(".test").addEventListener("click", (event) => busy(event.target, async () => {
    say(name, "Test en cours…", true);
    try {
      const data = await request("cloud.test", { section: name, part: values(name) });
      say(name, data.message, true);
    } catch (error) { say(name, "Échec : " + error.message, false); }
  }));
}

document.getElementById("save").addEventListener("click", (event) => busy(event.target, async () => {
  try {
    const data = await request("cloud.save", { config: { translation: values("translation"), speech: values("speech") },
                                               adminPassword: document.getElementById("adminPassword").value });
    document.getElementById("adminPassword").value = "";
    fill(data);
    setState(data.message + (data.active ? " Actif : " + data.active : " Mode 100 % local."), "ok");
  } catch (error) { setState(error.message, "error"); }
}));

(async () => {
  try {
    socket = await connect();
    fill(await request("cloud.get"));
  } catch (error) {
    setState(error.message, "error");
  }
})();
