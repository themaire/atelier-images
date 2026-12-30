import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';

/** Mode d'emploi. À tenir à jour avec chaque fonctionnalité (voir CLAUDE.md). */
@Component({
  selector: 'app-aide',
  imports: [RouterLink],
  template: `
    <article class="aide-page">
      <h1>Aide</h1>
      <nav aria-label="Sommaire">
        @for (s of sommaire; track s[0]) { <a routerLink="/aide" [fragment]="s[0]">{{ s[1] }}</a> }
      </nav>

      <h2 id="debut">Ta première image</h2>
      <ol>
        <li>Regarde en bas du menu : la carte où tu es doit être « libre » ou « calcule pour toi ». Si elle est hors ligne, ouvre <a routerLink="/reglages">Réglages</a> et clique sur « Prendre la carte ».</li>
        <li>Dans <a routerLink="/">Créer</a>, écris ce que tu veux voir.</li>
        <li>Clique sur « Créer l’image ». Elle s’accroche au mur dès qu’elle est prête.</li>
      </ol>

      <h2 id="phrase">Écrire une bonne phrase</h2>
      <ul>
        <li><strong>Dis tout ce qui compte</strong> : cadre, sujet, action, décor, lumière, style. La machine invente ce que tu ne dis pas.</li>
        <li><strong>Écris ce que tu veux voir</strong>, pas ce que tu refuses : « an empty street » marche mieux que « no people ».</li>
        <li><strong>Un visage crédible se décrit par ses détails</strong> : âge, rides, fatigue.</li>
        <li><strong>Phrase guidée</strong> : chaque champ est un morceau de ta phrase. Modifie l’un, l’autre suit.</li>
        <li><strong>Ma bibliothèque</strong> : garde un style, une lumière ou une phrase entière, puis clique dessus pour les réutiliser.</li>
      </ul>

      <h2 id="traduire">Traduire</h2>
      <p>Les modèles comprennent mieux l’anglais. Écris en français, puis clique sur « En anglais ». « Revenir à ma phrase » annule la traduction.</p>
      <p>« En français » fait l’inverse : pratique pour comprendre une phrase enrichie ou reprise d’une image, et la retoucher. Repasse ensuite « En anglais » avant de créer.</p>
      <p>Choisis d’abord ton traducteur dans <a routerLink="/reglages" fragment="traduction">Réglages</a> :</p>
      <dl>
        <dt>Claude</dt><dd>Adapté aux modèles d’image. Il demande une clé payante à l’usage.</dd>
        <dt>Ollama</dt><dd>Un modèle installé sur ta propre machine, comme Gemma. Sans clé. Rapide si le modèle est déjà sur la carte graphique, 15 à 30 secondes pendant que la carte fait des images. Donne son adresse, clique sur « Voir les modèles » et choisis-en un.</dd>
        <dt>Google</dt><dd>Mot à mot. Il demande une clé.</dd>
      </dl>
      <p>Seule ta phrase est envoyée, et seulement quand tu cliques. Relis la traduction avant de créer : un petit modèle peut se tromper.</p>

      <h2 id="enrichir">Enrichir une phrase courte</h2>
      <p>« Enrichir » traduit ta phrase et complète ce que tu n’as pas dit : cadre, détails du décor, lumière, ambiance, style. Ce que tu as écrit doit rester. Pour garder la main sur chaque mot, utilise plutôt « En anglais ».</p>
      <p>Les ajouts apparaissent dans la phrase guidée, où tu peux les changer un par un. « Revenir à ma phrase » annule tout. Le bouton marche avec Claude et Ollama, pas avec Google.</p>

      <h2 id="exemples">Guider avec des images d’exemple</h2>
      <p>Dans <a routerLink="/">Créer</a>, ajoute une à trois images sous ta phrase, depuis cet ordinateur ou depuis l’Atelier. La nouvelle image suivra ta phrase et tes exemples. Depuis la page d’une image, « Prendre en exemple » fait la même chose.</p>
      <ul>
        <li><strong>Dis ce que tu prends de chacune</strong>, par son numéro : « The room of image 1, with the light of image 2 ».</li>
        <li><strong>Dis aussi ce qui ne change pas</strong> : « Keep the same furniture and the same window ».</li>
        <li><strong>Une seule idée à la fois.</strong> Repars toujours de l’image d’origine : de retouche en retouche, la qualité baisse.</li>
        <li><strong>Une personne reconnaissable ?</strong> Demande-lui son accord avant d’utiliser sa photo.</li>
      </ul>
      <p>Avec des exemples, d’autres modèles prennent le relais. Ils demandent la carte du serveur. Tes images y sont envoyées sans leurs données cachées, comme le lieu ou l’appareil, et sont effacées de son dossier temporaire au prochain démarrage de ComfyUI.</p>
      <p>Une image envoyée depuis cet ordinateur est rangée dans le projet choisi, sinon dans la galerie.</p>

      <h2 id="decrire">Tirer une phrase d’une image</h2>
      <p>« Décrire » regarde une image et écrit la phrase qui pourrait la recréer : cadre, sujet, décor, lumière, style. Le bouton est sur la page de chaque image et sous tes images d’exemple. La phrase arrive dans <a routerLink="/">Créer</a>, où tu la changes comme tu veux. « Revenir à ma phrase » remet la tienne.</p>
      <p>C’est utile pour garder l’ambiance d’une photo sans la suivre de près. Pour rester fidèle à l’image elle-même, garde-la plutôt en <a routerLink="/aide" fragment="exemples">image d’exemple</a>.</p>
      <p>Seul Ollama s’en charge, avec un modèle qui voit, comme Gemma 4 : tes images ne partent jamais chez Claude ou Google. Donne son adresse dans <a routerLink="/reglages" fragment="traduction">Réglages</a> pour faire apparaître le bouton.</p>

      <h2 id="animer">Animer une image</h2>
      <p>Sur la page d’une image, « Animer » en fait un clip muet de 3 ou 5 secondes. L’image est le point de départ : ta phrase ne dit que <strong>ce qui bouge</strong>.</p>
      <ul>
        <li><strong>Un seul geste</strong>, avec son rythme : « Steam slowly rises from the teapot ». Avec deux actions, le modèle en rate souvent une.</li>
        <li><strong>Dis ce que fait la caméra</strong> : « Static camera », ou « The camera moves forward very slowly ».</li>
        <li><strong>Le plus sûr</strong> : flammes, fumée, eau, pluie, vent, reflets. Les gestes amples, les mains et les gens qui se retournent se déforment.</li>
        <li><strong>Pars d’une image réussie</strong> : un défaut dans l’image reste dans le clip.</li>
        <li><strong>Une personne réelle ?</strong> Demande-lui son accord, et ne lui fais pas faire ce qu’elle n’a pas fait.</li>
      </ul>
      <p>Un clip prend plusieurs minutes et occupe la carte pendant ce temps. « Attendre la nuit » le garde pour plus tard. Il se range ensuite avec tes images, avec sa durée dans le coin, et « Autre prise » refait le même mouvement autrement. Un clip ne peut pas servir d’image d’exemple.</p>

      <h2 id="options">Les options de création</h2>
      <dl>
        <dt>Essai rapide</dt><dd>Une image plus petite, pour chercher. Refais-la en grand quand l’idée te plaît.</dd>
        <dt>Graine</dt><dd>Le numéro du hasard. Même phrase, même modèle, même taille et même graine donnent la même image. Vide, elle est tirée au sort.</dd>
        <dt>Modèle</dt><dd>Z-Image Turbo suit bien les phrases et demande une grosse carte. SDXL convient à une petite carte et préfère des mots-clés. Avec des images d’exemple : Flux 2 Klein est rapide et garde bien les lieux, Qwen Image Edit est plus lent mais garde mieux le détail d’un objet. Qwen-Image 2.1 Turbo marche avec ou sans exemples : il garde bien un lieu et un objet ensemble, mais suit moins bien la lumière d’une autre image. Sa licence interdit l’usage commercial.</dd>
        <dt>Carte</dt><dd>La machine qui calcule. Si elle n’a pas le modèle voulu, l’Atelier en prend un autre et te le dit.</dd>
        <dt>Projet</dt><dd>L’image y sera rangée.</dd>
        <dt>Attendre la nuit</dt><dd>Le calcul attend l’heure choisie dans Réglages.</dd>
      </dl>

      <h2 id="variantes">Explorer à partir d’une image</h2>
      <ul>
        <li><strong>4 cousines</strong> : la même phrase avec d’autres graines, pour voir d’autres versions.</li>
        <li><strong>Repartir de là</strong> : tout est repris, graine comprise. Change un seul mot pour voir son effet.</li>
        <li><strong>Arbre généalogique</strong> : de quelle image vient celle-ci, et lesquelles en sont nées.</li>
      </ul>

      <h2 id="projets">Projets et images d’exemple</h2>
      <p>Un <a routerLink="/projets">projet</a> réunit tes images d’exemple et celles que tu crées. Dépose tes fichiers JPEG, PNG ou WebP dans sa page, 40 Mo au maximum chacun. Elles peuvent t’inspirer, ou <a routerLink="/aide" fragment="exemples">guider une création</a>.</p>
      <p>Dans un projet, « Modifier » propose deux suppressions :</p>
      <ul>
        <li><strong>Supprimer le projet</strong> : les images restent dans la galerie.</li>
        <li><strong>Supprimer le projet et ses images</strong> : tout est effacé du disque pour toujours, images d’exemple, favoris et corbeille du projet compris. Le nombre d’images est annoncé avant. Exporte le projet d’abord si tu veux une copie.</li>
      </ul>

      <h2 id="galerie">Retrouver et garder</h2>
      <ul>
        <li>La <a routerLink="/galerie">galerie</a> se cherche par mot de la phrase, étiquette ou graine. Ta recherche et tes filtres restent en place quand tu ouvres une image et reviens. « Tout revoir » les enlève.</li>
        <li><strong>Passer d’une image à l’autre</strong> : ouvre une image, puis utilise les boutons de chaque côté ou les flèches gauche et droite du clavier. Tu restes dans la liste d’où tu viens : recherche, projet, favoris ou corbeille. Pendant que tu écris dans une case, les flèches y déplacent le curseur.</li>
        <li><strong>Zoomer</strong> : clique sur l’image ouverte. Déplace le curseur, sans cliquer, pour parcourir l’image. Un deuxième clic, ou la touche Échap, la remet à la taille de la vue.</li>
        <li>La corbeille garde les images jusqu’à ce que tu les supprimes définitivement, une par une ou avec leur projet.</li>
        <li>« Exporter » télécharge les images dans un fichier zip, avec leurs recettes.</li>
      </ul>

      <h2 id="file">La file</h2>
      <p>La <a routerLink="/file">file</a> ne montre que tes travaux. Les durées viennent des calculs déjà faits, elles deviennent plus justes avec le temps. Tu peux faire passer un travail devant tes autres travaux en attente, l’annuler, ou relancer un travail raté.</p>
      <p>« Bientôt » et « Prochain » veulent dire que le travail est déjà parti sur la carte et attend son tour.</p>

      <h2 id="cartes">Les cartes</h2>
      <p>Tu es toujours sur une carte. Son nom et son état sont en bas du menu :</p>
      <dl>
        <dt>Libre</dt><dd>Prête, personne ne s’en sert.</dd>
        <dt>Calcule pour toi</dt><dd>Le calcul en cours vient de l’Atelier.</dd>
        <dt>Prise ailleurs</dt><dd>Un autre programme calcule. Tes images passeront après, l’Atelier ne le dérange pas.</dd>
        <dt>Hors ligne</dt><dd>ComfyUI n’est pas lancé, ou la machine n’est pas joignable. Pour le serveur, vérifie le VPN.</dd>
      </dl>
      <p><strong>Prendre la carte</strong> lance ComfyUI. Sur le serveur, Gemma est déchargé pour faire de la place.</p>
      <p><strong>Rendre la carte</strong> arrête ComfyUI et recharge Gemma sur le serveur. Si des calculs sont en cours, les tiens ou ceux d’un autre programme, la carte est rendue une fois qu’ils sont tous finis. « Finalement, la garder » annule.</p>
      <p>Si un autre programme, comme un chatbot, a besoin d’Ollama pendant tes images, il n’attend pas : son modèle va sur le processeur et répond lentement. Une fois la carte rendue, l’Atelier remet dessus les modèles qui y étaient, après la réponse en cours. Il essaie pendant 15 minutes et te le dit s’il n’y arrive pas.</p>
      <p>La carte de ce PC se rallume toute seule dès qu’un travail l’attend : compte un départ un peu plus long. Celle du serveur attend ton clic, car Gemma s’en sert.</p>
      <p>Une carte prise par l’Atelier est rendue toute seule 3 minutes après la fin de la file. Ce réglage se change avec « Modifier ».</p>

      <h2 id="agent">Laisser un agent demander des images</h2>
      <p>Un agent comme Hermes peut demander des images à ta place. Dans <a routerLink="/reglages" fragment="agent">Réglages</a>, crée une clé et donne-la-lui : elle n’est montrée qu’une fois.</p>
      <ul>
        <li>Ses demandes passent dans la même file que les tiennes, et ses images arrivent dans ta galerie. Leurs miniatures portent le badge de Hermes. Elles ont aussi l’étiquette « hermes » : cherche ce mot dans la galerie pour ne voir qu’elles.</li>
        <li>Si la carte est éteinte, sa demande la prend, comme ton clic sur « Prendre la carte ». Gemma est donc déchargé le temps des images.</li>
        <li>Il ne voit que les images qu’il a demandées, jamais tes photos. Il ne peut rien supprimer ni régler, et n’a que 8 images en attente au maximum.</li>
        <li>« Supprimer la clé » lui ferme la porte aussitôt.</li>
      </ul>

      <h2 id="soucis">En cas de souci</h2>
      <dl>
        <dt>Rien ne se passe</dt><dd>Ouvre la file : chaque travail dit ce qu’il attend.</dd>
        <dt>« Ce travail ne partira pas »</dt><dd>La carte choisie n’a pas le bon modèle. Clique sur « Passer en… » dans la file, ou change de carte.</dd>
        <dt>La carte est hors ligne</dt><dd>Dans Réglages, « Tester » refait un essai et affiche la raison.</dd>
        <dt>Une image est ratée</dt><dd>Essaie 4 cousines avant de changer la phrase : c’est souvent le hasard.</dd>
      </dl>
    </article>
  `,
})
export class Aide {
  sommaire = [['debut', 'Ta première image'], ['phrase', 'Écrire une bonne phrase'], ['traduire', 'Traduire'], ['enrichir', 'Enrichir'], ['exemples', 'Images d’exemple'], ['decrire', 'Décrire une image'], ['animer', 'Animer une image'], ['options', 'Options'], ['variantes', 'Explorer'], ['projets', 'Projets'], ['galerie', 'Galerie'], ['file', 'File'], ['cartes', 'Cartes'], ['agent', 'Agent'], ['soucis', 'En cas de souci']];
}
