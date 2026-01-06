# app.py

from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename
from chatbot_core import ask_chatbot
import os
import pandas as pd

app = Flask(__name__)

UPLOAD_FOLDER = os.path.join("data", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"csv"}
MAX_ROWS_CONTEXT = 300  # (tounsi fr) : limite باش ما يثقلش على الموديل

def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def read_csv_safely(path: str) -> pd.DataFrame:
    """
    (tounsi fr) : قراءة CSV بطريقة robust حتى لو delimiter موش comma.
    """
    # sep=None + engine="python" يخلي pandas يكتشف delimiter وحدو
    return pd.read_csv(path, encoding="utf-8-sig", sep=None, engine="python")

def build_csv_context(filename: str) -> str:
    """
    (tounsi fr) : هنا نبني contexte واضح:
    - أسماء الأعمدة
    - عدد الأسطر
    - ونسرد الأسطر (ligne par ligne) باش الموديل ما يختلقش
    """
    path = os.path.join(UPLOAD_FOLDER, filename)
    if not os.path.exists(path):
        return "Aucun CSV trouvé."

    df = read_csv_safely(path)
    df.columns = [str(c).strip() for c in df.columns]

    total_rows = len(df)
    shown_df = df.head(MAX_ROWS_CONTEXT)

    # نحول rows لنص واضح: key=value
    lines = []
    for _, row in shown_df.iterrows():
        parts = []
        for col in df.columns:
            parts.append(f"{col}={row[col]}")
        lines.append("- " + " | ".join(parts))

    cols = ", ".join(df.columns)

    return (
        "=== CSV FOURNI (SOURCE UNIQUE) ===\n"
        "RÈGLE: Tu analyses UNIQUEMENT ces lignes. Interdiction d’inventer.\n"
        f"Fichier: {filename}\n"
        f"Colonnes: {cols}\n"
        f"Nombre total de lignes: {total_rows}\n"
        f"Lignes fournies (jusqu’à {MAX_ROWS_CONTEXT}):\n"
        + "\n".join(lines) +
        "\n=== FIN CSV ==="
    )

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "Aucun fichier reçu."})

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"ok": False, "error": "Nom de fichier vide."})

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        file.save(os.path.join(UPLOAD_FOLDER, filename))
        return jsonify({"ok": True, "filename": filename})

    return jsonify({"ok": False, "error": "Format non autorisé (CSV seulement)."})

@app.route("/files", methods=["GET"])
def list_files():
    files = [f for f in os.listdir(UPLOAD_FOLDER) if f.lower().endswith(".csv")]
    return jsonify({"files": files})

@app.route("/chat", methods=["POST"])
def chat():
    payload = request.get_json(force=True)

    user_message = (payload.get("message") or "").strip()
    use_csv = bool(payload.get("use_csv", False))
    file_name = (payload.get("file_name") or "").strip()

    if not user_message:
        return jsonify({"response": "Veuillez saisir une question sur Power BI."})

    context = None
    if use_csv:
        if not file_name:
            return jsonify({"response": "Veuillez sélectionner un fichier CSV dans la liste."})
        context = build_csv_context(file_name)

    bot_response = ask_chatbot(user_message, context=context)
    return jsonify({"response": bot_response})

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(debug=True)
