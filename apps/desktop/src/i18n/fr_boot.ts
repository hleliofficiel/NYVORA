import type { TranslationOverrides } from './define-locale'

// The boot screen's copy (including the update-hold screen), composed by fr.ts.
export const frBoot = {
  boot: {
    ready: 'NYVORA Desktop est prêt',
    loadingDesktopHeadline: 'Chargement de l’app de bureau…',
    loadingSubtitle: 'Elle s’ouvre ici dès que votre agent est prêt. Cela peut prendre un moment.',
    desktopBootFailedWithMessage: message => `Échec du démarrage : ${message}`,
    steps: {
      connectingGateway: 'Connexion au gateway desktop',
      loadingSettings: 'Chargement des paramètres NYVORA',
      loadingSessions: 'Chargement des sessions récentes',
      retryingRemoteBackend: 'Reconnexion au backend NYVORA distant…',
      startingDesktopConnection: 'Démarrage de la connexion desktop',
      startingNyvoraDesktop: 'Démarrage de NYVORA Desktop…'
    },
    // Les textes de démarrage de la Webapp : un onglet de navigateur ne nomme pas l’app de bureau (lib/boot-copy).
    webapp: {
      ready: 'NYVORA est prêt',
      loadingHeadline: 'Chargement de l’app web…',
      steps: {
        startingConnection: 'Démarrage de la connexion',
        startingNyvora: 'Démarrage de NYVORA…'
      }
    },
    errors: {
      backgroundExited: "Le processus en arrière-plan de NYVORA s'est arrêté.",
      backgroundExitedDuringStartup: "Le processus en arrière-plan de NYVORA s'est arrêté pendant le démarrage.",
      backendStopped: 'Backend arrêté',
      restartHermes: 'Redémarrer NYVORA',
      openLogs: 'Ouvrir les journaux',
      desktopBootFailed: 'Échec du démarrage',
      gatewayConnectionLost: 'Connexion au gateway perdue',
      gatewayConnectionLostDetail:
        'Nouvelle tentative en arrière-plan. Vous pouvez continuer à lire et rédiger — ouvrez les paramètres du gateway si le problème persiste.',
      reconnectNow: 'Se reconnecter maintenant',
      connectionSettings: 'Paramètres de connexion',
      gatewaySignInRequired: 'Connexion au gateway requise',
      gatewaySignInRequiredDetail:
        'Reconnectez-vous pour rétablir la connexion. Vos conversations et paramètres sont en sécurité.',
      signInAgain: 'Se reconnecter',
      ipcBridgeUnavailable: 'Le pont IPC du desktop est indisponible.'
    },
    causes: {
      exitedEarly: "Le service en arrière-plan de NYVORA s'est arrêté juste après son démarrage.",
      timedOut: "Le service en arrière-plan de NYVORA n'a pas répondu à temps.",
      permission: "NYVORA n'a pas pu écrire dans son dossier de données (problème d'autorisation).",
      diskFull: "Le disque est plein ; NYVORA n'a donc pas pu démarrer.",
      portInUse: 'Un autre programme utilise le port réseau nécessaire à NYVORA.',
      installMissing:
        "Une partie de l'installation de NYVORA est manquante. Choisissez Réparer l'installation pour la restaurer."
    },
    failure: {
      title: "NYVORA n'a pas pu démarrer",
      description:
        "Le gateway en arrière-plan n'a pas pu se lancer. Essayez l'une des étapes de récupération ci-dessous. Rien ici ne supprime vos conversations ou paramètres.",
      details: 'Détails',
      remoteTitle: 'Connexion au gateway distante requise',
      remoteDescription:
        'Votre session de gateway distante a expiré. Connectez-vous à nouveau pour vous reconnecter. Rien ici ne supprime vos conversations ou paramètres.',
      retry: 'Réessayer',
      repairInstall: "Réparer l'installation",
      useLocalGateway: 'Utiliser le gateway local',
      gatewaySettings: 'Paramètres du gateway',
      back: 'Retour',
      openLogs: 'Ouvrir les journaux',
      repairHint: "La réparation relance l'installateur et peut prendre quelques minutes sur une machine neuve.",
      remoteSignInHint: signInLabel =>
        `Déconnecte la session navigateur distante enregistrée, puis ouvre ${signInLabel}. Utilisez le gateway local pour passer au backend intégré.`,
      signOutAndSignIn: 'Se déconnecter et se reconnecter',
      remoteFailureHint:
        "Vérifiez l'URL du gateway et la connexion dans les paramètres du gateway, ou passez au gateway local.",
      cloudDownTitle: "L’agent cloud configuré est indisponible",
      cloudDownDescription: 'L’agent cloud configuré renvoie une erreur serveur. Réessayez plus tard, passez au gateway local ou vérifiez les paramètres du gateway.',
      cloudDownHint: 'Vous pouvez réessayer la connexion ou passer au gateway local. Vérifiez les paramètres du gateway si les informations de connexion doivent être mises à jour.',
      cloudDownCheckPortal: 'Vérifier l’état du service',
      cloudDownDiscord: 'Obtenir de l’aide',
      hideRecentLogs: 'Masquer les journaux récents',
      showRecentLogs: 'Afficher les journaux récents',
      signedInTitle: 'Connecté',
      signedInMessage: 'Reconnexion au gateway distante…',
      signInIncompleteTitle: 'Connexion incomplète',
      signInIncompleteMessage: "La fenêtre de connexion s'est fermée avant la fin de l'authentification.",
      browserSignInIncompleteMessage: "La connexion n'a pas été terminée dans le navigateur.",
      signInFailed: 'Échec de la connexion',
      signInToRemoteGateway: 'Se connecter au gateway distante',
      signInWithProvider: provider => `Se connecter avec ${provider}`,
      identityProvider: "votre fournisseur d'identité"
    },
    updateHold: {
      title: 'Une mise à jour précédente bloque encore NYVORA',
      titleUnverified: 'NYVORA ne peut pas confirmer la fin de la dernière mise à jour',
      description:
        "NYVORA attend avant de démarrer pour ne pas charger des fichiers qu'une mise à jour modifie peut-être encore. Il démarre tout seul dès que le blocage cesse.",
      heldByProcess: pid =>
        `La mise à jour (processus ${pid}) s'est terminée, mais un processus qu'elle a lancé bloque encore l'installation de NYVORA.`,
      heldUnknown:
        "Une mise à jour s'est terminée, mais un processus qu'elle a lancé bloque encore l'installation de NYVORA.",
      unverified:
        "L'assistant de mise à jour n'a pas pu vérifier qui détient l'installation de NYVORA. NYVORA continue de vérifier.",
      since: time => `En attente depuis ${time}`,
      lastChecked: time => `Dernière vérification ${time}`,
      recoveryHint:
        "Cela se règle généralement en quelques minutes. Sinon : quittez NYVORA, arrêtez les processus git ou hermes restants (ou redémarrez l'ordinateur), puis rouvrez NYVORA.",
      checkAgain: 'Vérifier à nouveau',
      quit: 'Quitter NYVORA',
      openLogs: 'Ouvrir les journaux',
      startAnyway: 'Démarrer quand même…',
      confirmTitle: 'Démarrer NYVORA alors que la mise à jour le bloque encore ?',
      confirmBody:
        'Le processus de mise à jour restant modifie peut-être encore les fichiers de NYVORA. Démarrer maintenant peut charger une installation à moitié mise à jour, qui risque de ne pas fonctionner avant une nouvelle mise à jour. NYVORA consigne ce choix dans son journal et laisse le marqueur de mise à jour en place.',
      confirmKeepWaiting: 'Continuer à attendre',
      confirmStart: 'Démarrer quand même',
      startAnywayRefused:
        "Ce qui bloque l'installation a changé avant que NYVORA puisse démarrer. Vérifiez et réessayez."
    }
  }
} satisfies Pick<TranslationOverrides, 'boot'>
