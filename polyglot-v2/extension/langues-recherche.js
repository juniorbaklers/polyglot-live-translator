// GUIDE -- GUELAGLOU (extension) : recherche par nom dans les listes de langues du panneau (18/12/2026).
//  Le panneau propose maintenant les 203 langues de NLLB-200. Ce petit script, NON minifie, ajoute un champ
//  « Rechercher une langue » au-dessus des listes #source et #target de popup.html :
//   - taper « fra », « swa », « arabe »... cache les langues qui ne correspondent pas (accents ignores) ;
//   - Entree choisit la premiere langue trouvee et previent popup.js (evenement « change ») ;
//   - la langue deja choisie reste toujours visible.
//  Il ne touche pas aux fichiers minifies (popup.js, background.js...) : il change seulement l'affichage
//  des listes et la valeur choisie, comme si l'utilisateur avait clique dans la liste.
//  Le signe 🎤 apres un nom = la voix de cette langue peut etre reconnue par le moteur local (Whisper).
(function () {
  "use strict";

  // Minuscules sans accents : « Éwé » -> « ewe ».
  function plain(text) {
    return text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }

  function addSearch(select) {
    if (!select || select.dataset.glouSearch) return;
    select.dataset.glouSearch = "1";
    const box = document.createElement("input");
    box.type = "search";
    box.placeholder = "🔍 Rechercher une langue…";
    box.setAttribute("aria-label", "Rechercher une langue");
    box.style.margin = "4px 0";
    box.style.padding = "7px 9px";
    select.parentNode.insertBefore(box, select);

    const filter = () => {
      const words = plain(box.value).split(/\s+/).filter(Boolean);
      let first = null;
      for (const option of select.options) {
        const visible = option.selected || words.every((w) => plain(option.textContent).includes(w));
        option.hidden = !visible;
        if (visible && !first && !option.selected && words.length) first = option;
      }
      // groupes vides caches eux aussi
      for (const group of select.querySelectorAll("optgroup")) {
        group.hidden = ![...group.children].some((option) => !option.hidden);
      }
      return first;
    };

    box.addEventListener("input", filter);
    box.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        const words = plain(box.value).split(/\s+/).filter(Boolean);
        // premiere langue trouvee : celles dont le nom COMMENCE par le texte tape d'abord
        const found = [...select.options].filter((o) => words.every((w) => plain(o.textContent).includes(w)));
        found.sort((a, b) => Number(!plain(a.textContent).startsWith(words[0] || "")) -
                             Number(!plain(b.textContent).startsWith(words[0] || "")));
        if (found.length) {
          select.value = found[0].value;
          select.dispatchEvent(new Event("change", { bubbles: true }));   // popup.js enregistre le choix
        }
        box.value = "";
        filter();
        select.focus();
      } else if (event.key === "Escape") {
        box.value = "";
        filter();
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    addSearch(document.querySelector("#source"));
    addSearch(document.querySelector("#target"));
  });
})();
