/* Fenêtre de chat de l'UAC. Une seule ligne à ajouter avant </body> :
   <script src="https://assistant.uaconline.edu.cd/widget.js" defer></script> */
(() => {
  const serveur = new URL(document.currentScript.src).origin;
  const jeton = document.currentScript.dataset.jeton;      // posé par le portail étudiant seulement
  const demarrer = () => {
  if (document.getElementById("assistant-uac")) return;
  document.querySelectorAll("#uac-chat-launcher, #uac-chat-panel").forEach((e) => e.remove());   // ancien chat
  const hote = document.createElement("div");
  hote.id = "assistant-uac";
  document.body.append(hote);
  const racine = hote.attachShadow({ mode: "open" });     // le style du site et du chat ne se mélangent pas
  racine.innerHTML = `<style>
    :host{all:initial}*{box-sizing:border-box;font:15px/1.45 system-ui,sans-serif}
    #ouvrir{position:fixed;right:20px;bottom:20px;z-index:99999;border:0;border-radius:28px;padding:14px 20px;background:#12507b;color:#fff;font-weight:600;cursor:pointer}
    section{position:fixed;right:20px;bottom:84px;z-index:99999;width:min(370px,calc(100vw - 40px));height:min(520px,calc(100vh - 110px));display:flex;flex-direction:column;background:#fff;color:#1b2430;border:1px solid #c9d2da;border-radius:12px;overflow:hidden}
    section[hidden]{display:none}h2{margin:0;padding:14px 16px;background:#12507b;color:#fff;font-size:16px;font-weight:600}
    #fil{flex:1;overflow:auto;padding:14px}#fil p{margin:0 0 10px;padding:9px 12px;border-radius:10px;background:#eef3f7;white-space:pre-line;overflow-wrap:anywhere}
    #fil .moi{background:#12507b;color:#fff;margin-left:36px}#fil a{display:block;color:#12507b;font-size:13px;margin:-4px 0 12px;overflow-wrap:anywhere}
    form{display:flex;gap:8px;padding:12px;border-top:1px solid #dde4ea}input{flex:1;min-width:0;padding:10px;border:1px solid #8d9ba8;border-radius:8px}
    form button{border:0;border-radius:8px;padding:0 14px;background:#12507b;color:#fff;cursor:pointer}form button:disabled{opacity:.5}
    #idees{display:flex;flex-wrap:wrap;gap:6px;padding:0 14px 10px}#idees button{border:1px solid #12507b;border-radius:16px;background:#fff;color:#12507b;padding:5px 11px;font-size:13px;cursor:pointer}
    small{padding:0 14px 10px;color:#55606c;font-size:12px}:focus-visible{outline:3px solid #f0a92b;outline-offset:2px}
    </style><button id="ouvrir" aria-expanded="false">Une question ?</button>
    <section hidden aria-label="Assistant de l'UAC"><h2>Assistant de l'UAC</h2><div id="fil" aria-live="polite"></div><div id="idees"></div>
    <form><input maxlength="500" required aria-label="Votre question" placeholder="Votre question"><button>Envoyer</button></form>
    <small>Réponses produites par une IA : vérifiez la source. N'écrivez ni mot de passe ni donnée personnelle.</small></section>`;
  const $ = (s) => racine.querySelector(s);
  const [bouton, cadre, fil, champ, envoyer] = ["#ouvrir", "section", "#fil", "input", "form button"].map($);
  const dire = (texte, classe = "") => {
    const p = document.createElement("p");
    p.className = classe;
    p.textContent = texte;                                // jamais innerHTML : la réponse reste du texte
    fil.append(p);
    fil.scrollTop = fil.scrollHeight;
    return p;
  };
  dire("Bonjour. Je réponds d'après les pages publiques de l'UAC : horaires, frais, inscription, calendrier, diplômes.");
  if (jeton) dire("Vous êtes connecté : vous pouvez aussi demander « Combien ai-je payé ? »");
  for (const idee of ["Horaire L1IAGE", "Frais de la L1", "Réinscription"]) {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = idee;
    b.onclick = () => { champ.value = idee; $("form").requestSubmit(); };
    $("#idees").append(b);
  }
  bouton.onclick = () => {
    cadre.hidden = !cadre.hidden;
    bouton.textContent = cadre.hidden ? "Une question ?" : "Fermer";
    bouton.setAttribute("aria-expanded", String(!cadre.hidden));
    if (!cadre.hidden) champ.focus();
  };
  $("form").onsubmit = async (e) => {
    e.preventDefault();
    const question = champ.value.trim();
    if (!question) return;
    dire(question, "moi");
    champ.value = "";
    envoyer.disabled = true;
    const attente = dire("Je cherche…");
    try {
      const r = await fetch(serveur + "/question", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, jeton }) });
      const d = await r.json();
      attente.textContent = d.reponse || d.erreur;
      for (const lien of d.sources || []) {
        if (!lien.startsWith("https://")) continue;
        const a = document.createElement("a");
        a.href = lien; a.target = "_blank"; a.rel = "noopener"; a.textContent = "Source : " + lien.replace("https://", "");
        fil.append(a);
      }
    } catch {
      attente.textContent = "L'assistant ne répond pas. Écrivez à contact@uaconline.edu.cd.";
    }
    envoyer.disabled = false;
    fil.scrollTop = fil.scrollHeight;
  };
  };
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", demarrer) : demarrer();
})();
