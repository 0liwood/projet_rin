Le service domotique envoie périodiquement au serveur web la température du
CPU, la date et l'heure locales, le mode (`jour` ou `nuit`), l'état de
surchauffe et les nouvelles alertes.

Par défaut, le serveur web est attendu sur
`http://127.0.0.1:5000/temperature`. Depuis la racine du dépôt sur le
Raspberry Pi, lancer ces deux commandes dans des terminaux distincts :

```sh
python3 web/app.py
```

```sh
python3 domotique/domotique.py
```

Pour changer l'URL du serveur web, définir `DOMOTIQUE_URL_SERVEUR` avant de
lancer le service, par exemple avec `export DOMOTIQUE_URL_SERVEUR=...`.

Le seuil de surchauffe est de 49 °C par défaut. La variable
`DOMOTIQUE_SEUIL_C` permet de le modifier; utiliser la même valeur pour le
service web et le service domotique. Le programme nécessite les composants
GPIO et la commande `vcgencmd` disponibles sur le Raspberry Pi.

La LED sur GPIO17 signale les alertes de l'adblocker. Une deuxième LED sur
GPIO27 représente le ventilateur : elle s'allume lorsque la température du CPU
atteint le seuil et s'éteint lorsqu'elle redescend sous le seuil. Brancher
chaque LED avec sa résistance appropriée.