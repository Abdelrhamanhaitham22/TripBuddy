from flask import Flask, render_template

from config import Development, Production


def create_app(config=Production):
    app = Flask(__name__)
    app.config.from_object(config)

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()

if __name__ == "__main__":
    create_app(Development).run(host="127.0.0.1", port=5000, use_reloader=True)
