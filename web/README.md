## Tableau de bord et API domotique

Depuis la racine du dépôt sur le Raspberry Pi, lancer le serveur web avec
`python3 web/app.py`. Il écoute par défaut sur `127.0.0.1:5000`; le service
domotique doit donc tourner sur le même appareil.

Le service domotique publie ses mesures avec `POST /temperature` en JSON :

- `temperature_c` : température du CPU en °C;
- `date` et `heure` : date et heure locales au format `AAAA-MM-JJ` et
  `HH:MM:SS`;
- `mode` : `jour` ou `nuit`;
- `alerte_surchauffe` : état de surchauffe;
- `alertes` : nouvelles alertes avec un identifiant, un message, une date et
  une heure.

La domotique mesure et transmet la température toutes les trois secondes. Le
navigateur interroge `GET /api/etat` toutes les secondes. L'heure est affichée
à la minute dans le tableau de bord; les heures du journal d'alertes gardent les
secondes. Le thème du site suit le mode jour/nuit reçu de la domotique. L'état
domotique est signalé comme déconnecté après 15 secondes sans mesure. Le seuil
de température est de 49 °C par défaut et peut être réglé avec
`DOMOTIQUE_SEUIL_C`.