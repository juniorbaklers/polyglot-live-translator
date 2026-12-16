// Relais GUELAGLOU (Supabase Edge Function « relais »).
// Les testeurs envoient leur code d'acces a la place d'une cle API ; le relais verifie le code (actif, date,
// limites du jour), remplace le code par la cle du proprietaire (jamais envoyee aux testeurs), appelle le service
// d'IA, compte l'usage. L'administrateur (mot de passe) regle les cles et gere les codes depuis GUELAGLOU.
import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "npm:@supabase/supabase-js@2";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, {
  auth: { persistSession: false },
});
const NO_TEMPERATURE = new Set(["openai", "gemini"]);
const enc = new TextEncoder();

function json(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
}
function error(status: number, message: string) {
  // forme OpenAI : GUELAGLOU affiche ce message tel quel
  return json({ error: { message, type: "guelaglou" } }, status);
}
const today = () => new Date().toISOString().slice(0, 10);

async function sha256(text: string) {
  const digest = await crypto.subtle.digest("SHA-256", enc.encode(text));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
const b64 = (bytes: Uint8Array) => btoa(String.fromCharCode(...bytes));
const unb64 = (text: string) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0));

async function pbkdf2(password: string, salt: Uint8Array, iterations: number) {
  const key = await crypto.subtle.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt, iterations }, key, 256);
  return new Uint8Array(bits);
}
function same(a: Uint8Array, b: Uint8Array) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a[i] ^ b[i];
  return diff === 0;
}

async function setting(name: string) {
  const { data } = await db.from("reglages").select("valeur").eq("cle", name).maybeSingle();
  return (data?.valeur ?? null) as Record<string, any> | null;
}
async function saveSetting(name: string, value: unknown) {
  await db.from("reglages").upsert({ cle: name, valeur: value, modifie: new Date().toISOString() });
}

function normaliseCode(code: string) {
  return code.trim().toUpperCase().replace(/\s+/g, "");
}
function newCode() {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  const chars = [...bytes].map((b) => alphabet[b % alphabet.length]).join("");
  return `GLOU-${chars.slice(0, 4)}-${chars.slice(4, 8)}-${chars.slice(8, 12)}-${chars.slice(12, 16)}`;
}

// ------------------------------------------------------------------ codes d'acces des testeurs

async function checkAccess(req: Request) {
  const header = req.headers.get("authorization") || "";
  const code = normaliseCode(header.replace(/^Bearer\s+/i, "") || req.headers.get("x-api-key") || "");
  if (!code) return { fail: error(401, "Code d'accès GUELAGLOU manquant. Demandez un code à l'administrateur.") };
  const { data: access } = await db.from("acces").select("*").eq("code_hash", await sha256(code)).maybeSingle();
  if (!access) return { fail: error(401, "Code d'accès GUELAGLOU inconnu. Vérifiez le code copié.") };
  if (!access.actif) return { fail: error(403, "Votre accès à l'IA en ligne a été désactivé par l'administrateur.") };
  if (access.expire && access.expire < today()) {
    return { fail: error(403, `Votre accès à l'IA en ligne a expiré le ${access.expire}.`) };
  }
  const { data: used } = await db.from("usage").select("*").eq("acces_id", access.id).eq("jour", today()).maybeSingle();
  return { access, used: used ?? { phrases: 0, secondes_audio: 0, caracteres: 0 } };
}

function overLimit(access: any, used: any, kind: "phrases" | "audio") {
  if (kind === "phrases" && access.limite_phrases_jour != null && used.phrases >= access.limite_phrases_jour) {
    return error(429, `Limite du jour atteinte (${access.limite_phrases_jour} phrases). La traduction locale continue ; ` +
      "l'IA en ligne revient demain.");
  }
  if (kind === "audio" && access.limite_minutes_jour != null &&
    Number(used.secondes_audio) >= Number(access.limite_minutes_jour) * 60) {
    return error(429, `Limite du jour atteinte (${access.limite_minutes_jour} min de voix en ligne). ` +
      "La reconnaissance locale continue ; l'IA en ligne revient demain.");
  }
  return null;
}

async function count(id: string, phrases: number, seconds: number, chars: number) {
  await db.rpc("compter_usage", { p_acces: id, p_phrases: phrases, p_secondes: seconds, p_caracteres: chars });
}

// ------------------------------------------------------------------ appels aux services d'IA

async function upstream(url: string, init: RequestInit) {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch (_e) {
    return { response: null, fail: error(502, "Le service d'IA ne répond pas (relais GUELAGLOU).") };
  }
  if (!response.ok) {
    const detail = (await response.text()).slice(0, 400);
    const status = response.status === 401 || response.status === 403 ? 502 : response.status;
    const message = response.status === 401 || response.status === 403
      ? "La clé de l'administrateur est refusée par le service d'IA. Prévenez l'administrateur."
      : /credit|billing|quota/i.test(detail)
      ? "Le compte d'IA de l'administrateur n'a plus de crédit. Prévenez l'administrateur."
      : `Le service d'IA a refusé la demande (erreur ${response.status}).`;
    return { response: null, fail: error(status, message) };
  }
  return { response, fail: null };
}

async function chat(config: any, body: any) {
  const messages = Array.isArray(body.messages) ? body.messages : [];
  const base = String(config.url).replace(/\/+$/, "");
  if (config.kind === "anthropic") {
    const system = messages.filter((m: any) => m.role === "system").map((m: any) => m.content).join("\n");
    const rest = messages.filter((m: any) => m.role !== "system");
    const { response, fail } = await upstream(base + "/messages", {
      method: "POST",
      headers: { "Content-Type": "application/json", "x-api-key": config.key, "anthropic-version": "2023-06-01" },
      body: JSON.stringify({ model: config.model, max_tokens: 4096, temperature: 0, system, messages: rest }),
    });
    if (fail) return { fail };
    const data = await response!.json();
    const text = (data.content || []).map((b: any) => b?.text || "").join("");
    return { data: { choices: [{ message: { role: "assistant", content: text } }] } };
  }
  const payload: any = { model: config.model, messages };
  if (!NO_TEMPERATURE.has(config.provider)) payload.temperature = body.temperature ?? 0.2;
  const { response, fail } = await upstream(base + "/chat/completions", {
    method: "POST",
    headers: { "Content-Type": "application/json", "Authorization": "Bearer " + config.key },
    body: JSON.stringify(payload),
  });
  if (fail) return { fail };
  return { data: await response!.json() };
}

function linesIn(messages: any[]) {
  const user = messages.filter((m: any) => m.role === "user").map((m: any) => String(m.content ?? "")).join("\n");
  try {
    const parsed = JSON.parse(user);
    if (parsed && typeof parsed === "object") return { lines: Object.keys(parsed).length || 1, chars: user.length };
  } catch (_e) { /* une seule phrase */ }
  return { lines: 1, chars: user.length };
}

// ------------------------------------------------------------------ administration

async function checkAdmin(req: Request) {
  const lock = (await setting("admin_echecs")) ?? { nombre: 0, jusqua: 0 };
  if (lock.jusqua && Date.now() < lock.jusqua) {
    return error(429, "Trop d'essais de mot de passe. Réessayez dans quelques minutes.");
  }
  const admin = await setting("admin");
  const password = req.headers.get("x-admin-password") || "";
  if (!admin || !password) return error(401, "Mot de passe administrateur manquant.");
  const hash = await pbkdf2(password, unb64(admin.sel), admin.iterations);
  if (!same(hash, unb64(admin.hash))) {
    const nombre = (lock.nombre || 0) + 1;
    await saveSetting("admin_echecs", { nombre, jusqua: nombre >= 5 ? Date.now() + 15 * 60_000 : 0 });
    return error(401, "Mot de passe administrateur incorrect.");
  }
  if (lock.nombre) await saveSetting("admin_echecs", { nombre: 0, jusqua: 0 });
  return null;
}

function publicPart(config: any) {
  if (!config) return null;
  const { key, ...rest } = config;
  return { ...rest, cle_fin: key ? "…" + String(key).slice(-4) : "" };
}

async function admin(req: Request) {
  const refused = await checkAdmin(req);
  if (refused) return refused;
  const body = await req.json().catch(() => ({}));
  const action = body.action;
  if (action === "etat") {
    const since = new Date(Date.now() - 29 * 86_400_000).toISOString().slice(0, 10);
    const [{ data: codes }, { data: usage }] = await Promise.all([
      db.from("acces").select("id,nom,code_fin,actif,expire,limite_phrases_jour,limite_minutes_jour,cree,dernier_usage")
        .order("cree"),
      db.from("usage").select("*").gte("jour", since),
    ]);
    const list = (codes ?? []).map((c: any) => {
      const rows = (usage ?? []).filter((u: any) => u.acces_id === c.id);
      const day = rows.find((u: any) => u.jour === today());
      return {
        ...c,
        aujourdhui: { phrases: day?.phrases ?? 0, minutes: Math.round(Number(day?.secondes_audio ?? 0) / 6) / 10 },
        trente_jours: {
          phrases: rows.reduce((s: number, u: any) => s + u.phrases, 0),
          minutes: Math.round(rows.reduce((s: number, u: any) => s + Number(u.secondes_audio), 0) / 6) / 10,
          caracteres: rows.reduce((s: number, u: any) => s + u.caracteres, 0),
        },
      };
    });
    return json({
      traduction: publicPart(await setting("traduction")),
      voix: publicPart(await setting("voix")),
      acces: list,
    });
  }
  if (action === "regler") {
    const part = body.partie === "voix" ? "voix" : "traduction";
    const old = (await setting(part)) ?? {};
    const url = String(body.url || "").trim();
    if (!/^https:\/\//.test(url)) return error(400, "L'adresse du service doit commencer par https://");
    const value = {
      actif: body.actif !== false,
      provider: String(body.provider || "custom"),
      kind: body.kind === "anthropic" ? "anthropic" : "openai",
      url,
      model: String(body.model || "").trim(),
      key: String(body.key || "").trim() || old.key || "",
    };
    if (!value.model) return error(400, "Choisissez un modèle.");
    if (!value.key) return error(400, "Collez la clé API du service.");
    await saveSetting(part, value);
    return json({ ok: true, [part]: publicPart(value) });
  }
  if (action === "modeles" || action === "tester") {
    const part = body.partie === "voix" ? "voix" : "traduction";
    const config = await setting(part);
    if (!config?.key) return error(400, "Aucune clé enregistrée pour cette partie.");
    const base = String(config.url).replace(/\/+$/, "");
    if (action === "tester" && part === "traduction") {
      const started = Date.now();
      const result = await chat(config, {
        messages: [{ role: "system", content: "Translate into French. Reply with the translation only." },
          { role: "user", content: "Hello everyone, welcome to the course." }],
      });
      if (result.fail) return result.fail;
      return json({ ok: true, texte: result.data.choices?.[0]?.message?.content ?? "", secondes: (Date.now() - started) / 1000 });
    }
    const headers: Record<string, string> = config.kind === "anthropic"
      ? { "x-api-key": config.key, "anthropic-version": "2023-06-01" }
      : { "Authorization": "Bearer " + config.key };
    const { response, fail } = await upstream(base + "/models" + (config.kind === "anthropic" ? "?limit=1000" : ""),
      { headers });
    if (fail) return fail;
    const data = await response!.json();
    const items = data.data ?? data.models ?? [];
    const names = items.map((i: any) => (typeof i === "string" ? i : i.id ?? i.name)).filter(Boolean);
    return json({ ok: true, modeles: [...new Set(names)].sort() });
  }
  if (action === "creer" || action === "nouveau_code") {
    const code = newCode();
    const fields = { code_hash: await sha256(code), code_fin: code.slice(-4) };
    if (action === "creer") {
      const nom = String(body.nom || "").trim();
      if (!nom) return error(400, "Donnez un nom au testeur.");
      const { error: e } = await db.from("acces").insert({
        nom, ...fields, expire: body.expire || null,
        limite_phrases_jour: body.limite_phrases_jour ?? null, limite_minutes_jour: body.limite_minutes_jour ?? null,
      });
      if (e) return error(500, "Création impossible : " + e.message);
    } else {
      const { error: e } = await db.from("acces").update(fields).eq("id", body.id);
      if (e) return error(500, "Nouveau code impossible : " + e.message);
    }
    return json({ ok: true, code });
  }
  if (action === "modifier") {
    const allowed = ["nom", "actif", "expire", "limite_phrases_jour", "limite_minutes_jour"];
    const changes: Record<string, unknown> = {};
    for (const name of allowed) if (name in body) changes[name] = body[name] === "" ? null : body[name];
    const { error: e } = await db.from("acces").update(changes).eq("id", body.id);
    if (e) return error(500, "Modification impossible : " + e.message);
    return json({ ok: true });
  }
  if (action === "supprimer") {
    const { error: e } = await db.from("acces").delete().eq("id", body.id);
    if (e) return error(500, "Suppression impossible : " + e.message);
    return json({ ok: true });
  }
  if (action === "mot_de_passe") {
    const nouveau = String(body.nouveau || "");
    if (nouveau.length < 10) return error(400, "Le nouveau mot de passe doit avoir au moins 10 caractères.");
    const sel = crypto.getRandomValues(new Uint8Array(16));
    const iterations = 210_000;
    await saveSetting("admin", { sel: b64(sel), hash: b64(await pbkdf2(nouveau, sel, iterations)), iterations });
    return json({ ok: true });
  }
  return error(400, "Action inconnue.");
}

// ------------------------------------------------------------------ point d'entree

Deno.serve(async (req: Request) => {
  const path = new URL(req.url).pathname.replace(/^.*?\/relais/, "") || "/";
  try {
    if (path === "/admin" && req.method === "POST") return await admin(req);

    const checked = await checkAccess(req);
    if (checked.fail) return checked.fail;
    const { access, used } = checked as any;

    if (path === "/statut" || (path === "/models" && req.method === "GET")) {
      const traduction = await setting("traduction");
      const voix = await setting("voix");
      const models = [traduction?.actif !== false && traduction?.model, voix?.actif !== false && voix?.model]
        .filter(Boolean);
      if (path === "/models") return json({ data: models.map((id) => ({ id })) });
      return json({
        nom: access.nom, expire: access.expire,
        traduction: Boolean(traduction?.key && traduction?.actif !== false), modele_traduction: traduction?.model ?? "",
        voix: Boolean(voix?.key && voix?.actif !== false), modele_voix: voix?.model ?? "",
        limites: { phrases_jour: access.limite_phrases_jour, minutes_jour: access.limite_minutes_jour },
        aujourdhui: { phrases: used.phrases, minutes: Math.round(Number(used.secondes_audio) / 6) / 10 },
      });
    }

    if (path === "/chat/completions" && req.method === "POST") {
      const config = await setting("traduction");
      if (!config?.key || config.actif === false) {
        return error(503, "L'administrateur n'a pas activé la traduction en ligne.");
      }
      const limited = overLimit(access, used, "phrases");
      if (limited) return limited;
      const body = await req.json().catch(() => null);
      if (!body || !Array.isArray(body.messages)) return error(400, "Demande de traduction illisible.");
      const { lines, chars } = linesIn(body.messages);
      const result = await chat(config, body);
      if (result.fail) return result.fail;
      await count(access.id, lines, 0, chars);
      return json(result.data);
    }

    if (path === "/audio/transcriptions" && req.method === "POST") {
      const config = await setting("voix");
      if (!config?.key || config.actif === false) {
        return error(503, "L'administrateur n'a pas activé la reconnaissance vocale en ligne.");
      }
      const limited = overLimit(access, used, "audio");
      if (limited) return limited;
      const form = await req.formData().catch(() => null);
      const file = form?.get("file");
      if (!form || !(file instanceof File)) return error(400, "Son illisible.");
      if (file.size > 12_000_000) return error(413, "Morceau de son trop long.");
      const seconds = Math.max(0, file.size - 44) / 32000;          // WAV 16 kHz mono 16 bits
      form.set("model", config.model);
      const { response, fail } = await upstream(String(config.url).replace(/\/+$/, "") + "/audio/transcriptions", {
        method: "POST", headers: { "Authorization": "Bearer " + config.key }, body: form,
      });
      if (fail) return fail;
      const data = await response!.json();
      await count(access.id, 0, seconds, 0);
      return json(data);
    }
    return error(404, "Adresse inconnue du relais GUELAGLOU.");
  } catch (e) {
    console.error(e);
    return error(500, "Erreur du relais GUELAGLOU.");
  }
});
