// Ce script crée automatiquement un widget flottant greffable sur n'importe quelle page.

// Cette fonction crée un élément HTML avec une classe optionnelle.
function creerElement(tag, className) {
    const element = document.createElement(tag); // Cette ligne crée l'élément demandé.
    if (className) { // Cette ligne vérifie si une classe CSS a été fournie.
        element.className = className; // Cette ligne affecte la classe CSS.
    }
    return element; // Cette ligne renvoie l'élément créé.
}

// Cette fonction déduit l'origine du backend à partir du script courant.
function obtenirOrigineBackend() {
    const script = document.currentScript || Array.from(document.scripts).find((item) => item.src && item.src.includes('/static/widget.js')); // Cette ligne retrouve le script du widget.
    if (!script || !script.src) { // Cette ligne gère le cas où le script n'est pas trouvé.
        return window.location.origin; // Cette ligne retombe sur l'origine actuelle de la page.
    }
    return new URL(script.src).origin; // Cette ligne extrait l'origine du backend depuis l'URL du script.
}

// Cette fonction injecte la feuille de style du widget si elle n'est pas déjà présente.
function injecterFeuilleDeStyle(backendOrigin) {
    const dejaCharge = document.querySelector('link[data-uac-widget="true"]'); // Cette ligne vérifie si la CSS a déjà été injectée.
    if (dejaCharge) { // Cette ligne évite les doublons d'injection.
        return; // Cette ligne quitte immédiatement si la feuille est déjà présente.
    }
    const link = document.createElement('link'); // Cette ligne crée une balise link.
    link.rel = 'stylesheet'; // Cette ligne indique qu'il s'agit d'une feuille de style.
    link.href = `${backendOrigin}/static/styles.css`; // Cette ligne pointe vers la CSS du backend.
    link.setAttribute('data-uac-widget', 'true'); // Cette ligne marque la feuille comme injectée par le widget.
    document.head.appendChild(link); // Cette ligne ajoute la feuille au document.
}

// Cette fonction ajoute une bulle de message dans la conversation.
function ajouterMessage(container, role, text) {
    const bubble = creerElement('div', `uac-message ${role}`); // Cette ligne crée la bulle.
    bubble.textContent = text; // Cette ligne écrit le texte dans la bulle.
    container.appendChild(bubble); // Cette ligne ajoute la bulle au conteneur.
    container.scrollTop = container.scrollHeight; // Cette ligne force le scroll vers le bas.
    return bubble; // Cette ligne renvoie la bulle créée.
}

// Cette fonction construit toute l'interface du widget.
function initialiserWidgetUAC() {
    if (document.getElementById('uac-chat-launcher')) { // Cette ligne évite de créer deux widgets si le script est chargé plusieurs fois.
        return; // Cette ligne arrête l'initialisation.
    }

    const backendOrigin = obtenirOrigineBackend(); // Cette ligne calcule l'origine du backend.
    injecterFeuilleDeStyle(backendOrigin); // Cette ligne injecte la feuille de style du widget.

    const launcher = creerElement('button', 'uac-chat-launcher'); // Cette ligne crée le bouton flottant.
    launcher.id = 'uac-chat-launcher'; // Cette ligne attribue un identifiant unique au bouton.
    launcher.innerHTML = '💬'; // Cette ligne définit l'icône du bouton.
    launcher.setAttribute('aria-label', 'Ouvrir le chat UAC'); // Cette ligne ajoute un libellé accessible.

    const panel = creerElement('section', 'uac-chat-panel'); // Cette ligne crée le panneau de chat.
    panel.id = 'uac-chat-panel'; // Cette ligne attribue un identifiant unique au panneau.

    const header = creerElement('div', 'uac-chat-header'); // Cette ligne crée l'en-tête du panneau.
    const headerLeft = creerElement('div'); // Cette ligne crée le conteneur gauche de l'en-tête.
    const title = creerElement('div'); // Cette ligne crée le titre principal.
    title.textContent = 'Assistant étudiant UAC'; // Cette ligne écrit le titre du widget.
    const subtitle = creerElement('div', 'uac-chat-subtitle'); // Cette ligne crée le sous-titre.
    subtitle.textContent = 'Horaires, calendrier, annonces et examens'; // Cette ligne écrit le sous-titre.
    headerLeft.appendChild(title); // Cette ligne ajoute le titre à l'en-tête gauche.
    headerLeft.appendChild(subtitle); // Cette ligne ajoute le sous-titre à l'en-tête gauche.

    const closeButton = creerElement('button', 'uac-chat-close'); // Cette ligne crée le bouton de fermeture.
    closeButton.innerHTML = '&times;'; // Cette ligne définit l'icône de fermeture.
    closeButton.setAttribute('aria-label', 'Fermer le chat'); // Cette ligne ajoute un libellé accessible.

    header.appendChild(headerLeft); // Cette ligne assemble la partie gauche de l'en-tête.
    header.appendChild(closeButton); // Cette ligne assemble le bouton de fermeture.

    const messages = creerElement('div', 'uac-chat-messages'); // Cette ligne crée la zone des messages.
    ajouterMessage(messages, 'bot', 'Bonjour 👋\nJe peux vous aider pour les horaires, le calendrier académique, les annonces UAC et les examens.'); // Cette ligne affiche le message d'accueil.

    const footerNote = creerElement('div', 'uac-chat-footer-note'); // Cette ligne crée la note informative sous les messages.
    footerNote.textContent = 'Exemple : Je suis en L1GAP, quel est mon horaire cette semaine ?'; // Cette ligne écrit l'exemple par défaut.

    const form = creerElement('form', 'uac-chat-form'); // Cette ligne crée le formulaire de saisie.
    const input = creerElement('input', 'uac-chat-input'); // Cette ligne crée le champ texte.
    input.type = 'text'; // Cette ligne définit le type du champ.
    input.placeholder = 'Écrivez votre question...'; // Cette ligne définit le texte d'aide.
    const submit = creerElement('button', 'uac-chat-send'); // Cette ligne crée le bouton d'envoi.
    submit.type = 'submit'; // Cette ligne définit le type du bouton.
    submit.textContent = 'Envoyer'; // Cette ligne définit le libellé du bouton.
    form.appendChild(input); // Cette ligne ajoute le champ au formulaire.
    form.appendChild(submit); // Cette ligne ajoute le bouton au formulaire.

    panel.appendChild(header); // Cette ligne ajoute l'en-tête au panneau.
    panel.appendChild(messages); // Cette ligne ajoute la zone de messages au panneau.
    panel.appendChild(footerNote); // Cette ligne ajoute la note informative au panneau.
    panel.appendChild(form); // Cette ligne ajoute le formulaire au panneau.

    document.body.appendChild(launcher); // Cette ligne injecte le bouton flottant dans la page.
    document.body.appendChild(panel); // Cette ligne injecte le panneau dans la page.

    launcher.addEventListener('click', () => { // Cette ligne ouvre ou ferme le panneau quand on clique sur le bouton flottant.
        panel.classList.toggle('open'); // Cette ligne bascule l'état ouvert/fermé.
        if (panel.classList.contains('open')) { // Cette ligne vérifie si le panneau vient de s'ouvrir.
            input.focus(); // Cette ligne place le curseur dans le champ texte.
        }
    });

    closeButton.addEventListener('click', () => { // Cette ligne ferme le panneau quand on clique sur la croix.
        panel.classList.remove('open'); // Cette ligne retire la classe open.
    });

    form.addEventListener('submit', async (event) => { // Cette ligne gère l'envoi du message utilisateur.
        event.preventDefault(); // Cette ligne empêche le rechargement de la page.
        const userMessage = input.value.trim(); // Cette ligne lit le texte saisi.
        if (!userMessage) { // Cette ligne ignore les envois vides.
            return; // Cette ligne quitte la fonction si le message est vide.
        }

        ajouterMessage(messages, 'user', userMessage); // Cette ligne affiche immédiatement le message utilisateur.
        input.value = ''; // Cette ligne vide le champ après envoi.
        const loadingBubble = ajouterMessage(messages, 'bot', 'Analyse de votre demande et appel de l’outil en cours...'); // Cette ligne affiche un message temporaire.

        try { // Cette ligne ouvre le bloc protégé d'appel réseau.
            const response = await fetch(`${backendOrigin}/api/chat`, { // Cette ligne appelle l'API du backend.
                method: 'POST', // Cette ligne utilise la méthode POST.
                headers: { 'Content-Type': 'application/json' }, // Cette ligne indique l'envoi de JSON.
                body: JSON.stringify({ message: userMessage, session_id: 'widget-session' }), // Cette ligne sérialise la requête.
            });
            const data = await response.json(); // Cette ligne parse la réponse JSON.
            loadingBubble.remove(); // Cette ligne retire le message temporaire.
            ajouterMessage(messages, 'bot', data.answer || 'Aucune réponse reçue.'); // Cette ligne affiche la réponse de l'assistant.
        } catch (error) { // Cette ligne capture les erreurs réseau ou JavaScript.
            loadingBubble.remove(); // Cette ligne retire le message temporaire en cas d'erreur.
            ajouterMessage(messages, 'bot', 'Erreur réseau ou configuration côté serveur.'); // Cette ligne affiche une erreur conviviale.
            console.error('Erreur widget UAC :', error); // Cette ligne trace l'erreur dans la console navigateur.
        }
    });
}

// Cette ligne démarre le widget quand le DOM est prêt.
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initialiserWidgetUAC);
} else {
    initialiserWidgetUAC();
}
