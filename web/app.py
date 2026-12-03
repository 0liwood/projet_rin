from flask import Flask

app = Flask(__name__)

@app.route('/')
def accueil():
    return "Bienvenue sur le projet RIN !"

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000)