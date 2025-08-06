# MyHints.py
from flask import jsonify, request, url_for, render_template, Flask
import sqlite3
import os
import uuid

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 167 * 1024 * 1024
DATABASE = os.path.join(app.root_path, 'myhints.db')
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


def init_db():
    """Cria a base de dados e a tabela 'topics' se não existirem."""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            description TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            descricao TEXT NOT NULL UNIQUE,
            base64 TEXT
        );
    """)
    conn.commit()
    conn.close()


def get_db_connection():
    """Cria e retorna uma conexão com o banco de dados SQLite."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


@app.route('/')
def index():
    """Renderiza a landing page principal."""
    return render_template('index.html')


@app.route('/delete_image', methods=['POST'])
def delete_image():
    """
    Apaga uma imagem da base de dados e o ficheiro da pasta de uploads.
    """
    image_id = request.form.get('id', '')

    if not image_id:
        return jsonify({'status': 'error', 'description': 'ID da imagem não fornecido.'})

    conn = get_db_connection()
    try:
        # Obter o nome do ficheiro antes de apagar o registo da BD
        cursor = conn.execute("SELECT base64 FROM Images WHERE id = ?", (image_id,))
        image_data = cursor.fetchone()

        if image_data:
            image_filename = image_data['base64']

            # Apagar o registo da base de dados
            conn.execute("DELETE FROM Images WHERE id = ?", (image_id,))
            conn.commit()

            # Apagar o ficheiro do disco
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], image_filename)
            if os.path.exists(file_path):
                os.remove(file_path)

        conn.close()
        return jsonify({'status': 'ok'})
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'status': 'error', 'description': str(e)})


@app.route('/add_image')
def add_image():
    """
    Exibe uma lista de imagens para serem adicionadas a um tópico.
    """
    conn = get_db_connection()
    cursor = conn.execute("SELECT id, descricao, base64 FROM Images ORDER BY descricao")
    images = cursor.fetchall()
    conn.close()

    return render_template('addImage.html', images=images)


@app.route('/get_image_url', methods=['POST'])
def get_image_url():
    image_id = request.form.get('id')
    conn = get_db_connection()
    cursor = conn.execute("SELECT base64 FROM Images WHERE id = ?", (image_id,))
    image_data = cursor.fetchone()
    conn.close()

    if image_data and image_data['base64']:
        image_url = url_for('static', filename=f"uploads/{image_data['base64']}")
        return jsonify({'status': 'ok', 'url': image_url})

    return jsonify({'status': 'error', 'description': 'Imagem não encontrada.'})


@app.route('/delete_topic', methods=['POST'])
def delete_topic():
    """
    Apaga um registo da tabela 'topics' com base no seu ID.
    """
    id_hint = request.form.get('id', '')

    if not id_hint:
        return jsonify({'status': 'error', 'description': 'ID do tópico não fornecido.'})

    conn = get_db_connection()
    try:
        conn.execute("DELETE FROM topics WHERE id = ?", (id_hint,))
        conn.commit()
        conn.close()
        return jsonify({'status': 'ok'})
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'status': 'error', 'description': str(e)})


@app.route('/search_hint', methods=['POST'])
def search_hint():
    """
    Simula a funcionalidade de "SearchHint.php".
    Recebe um filtro e retorna os tópicos correspondentes.
    """
    filtro = request.form.get('filtro', '')
    conn = get_db_connection()

    if filtro:
        cursor = conn.execute(
            "SELECT id, topic FROM topics WHERE topic LIKE ? ORDER BY created_at DESC",
            (f'%{filtro}%',)
        )
    else:
        cursor = conn.execute("SELECT id, topic FROM topics ORDER BY created_at DESC")

    topics = cursor.fetchall()
    conn.close()

    html_content = ""
    for topic in topics:
        html_content += f"<div class='hint' onclick='getSolution({topic['id']});'>{topic['topic']}</div>"

    return jsonify({'description': html_content})


@app.route('/save_record', methods=['POST'])
def save_record():
    """
    Salva ou atualiza um tópico e sua descrição.
    """
    id_hint = request.form.get('id', '')
    topic = request.form.get('topic', '')
    desc = request.form.get('desc', '')

    conn = get_db_connection()

    try:
        if id_hint:
            # Se o ID existir, atualiza o registo
            conn.execute(
                "UPDATE topics SET topic = ?, description = ? WHERE id = ?",
                (topic, desc, id_hint)
            )
        else:
            # Se o ID for novo, insere um novo registo
            conn.execute(
                "INSERT INTO topics (topic, description) VALUES (?, ?)",
                (topic, desc)
            )

        conn.commit()
        conn.close()

        return jsonify({'status': 'ok'})

    except sqlite3.Error as e:
        conn.close()
        return jsonify({'status': 'error', 'description': str(e)})


@app.route('/show_solution', methods=['POST'])
def show_solution():
    """
    Recebe o ID de um tópico e retorna a sua solução.
    """
    id_hint = request.form.get('id', '')
    conn = get_db_connection()

    try:
        cursor = conn.execute("SELECT description, topic FROM topics WHERE id = ?", (id_hint,))
        solution = cursor.fetchone()
        conn.close()

        if solution:
            return jsonify({
                'status': 'ok',
                'description': solution['description'],
                'topic': solution['topic'],
                'editMode': solution['description']
            })
        else:
            return jsonify({'status': 'error', 'description': 'Tópico não encontrado.'})

    except sqlite3.Error as e:
        conn.close()
        return jsonify({'status': 'error', 'description': str(e)})


@app.route('/rename_image_tag', methods=['POST'])
def rename_image_tag():
    """Renomeia a tag de uma imagem."""
    image_id = request.form.get('id')
    tag = request.form.get('tag')
    conn = get_db_connection()
    try:
        conn.execute("UPDATE Images SET descricao = ? WHERE id = ?", (tag, image_id))
        conn.commit()
        conn.close()
        return jsonify({'status': 'ok'})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'status': 'error', 'description': 'Tag já existe. Escolha uma única.'})


@app.route('/delete_image_row', methods=['POST'])
def delete_image_row():
    """Apaga um registo de imagem."""
    image_id = request.form.get('id')
    conn = get_db_connection()
    conn.execute("DELETE FROM Images WHERE id = ?", (image_id,))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})


@app.route('/save_image', methods=['POST'])
def save_image():
    """
    Rota unificada para receber o ficheiro, guardar no sistema de ficheiros
    e criar o registo na base de dados.
    """
    tag = request.form.get('tag')
    image_file = request.files.get('image_file')

    if not tag or not image_file:
        return jsonify({'status': 'error', 'description': 'Dados incompletos para guardar a imagem.'})

    try:
        # Garante um nome de ficheiro seguro e único
        file_extension = image_file.filename.split('.')[-1]
        unique_filename = f"{uuid.uuid4()}.{file_extension}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)

        # Salva o ficheiro na pasta de uploads
        if not os.path.exists(app.config['UPLOAD_FOLDER']):
            os.makedirs(app.config['UPLOAD_FOLDER'])

        image_file.save(filepath)

        # Cria o registo na base de dados com a tag e o nome do ficheiro
        conn = get_db_connection()
        conn.execute("INSERT INTO Images (descricao, base64) VALUES (?, ?)", (tag, unique_filename))
        conn.commit()
        conn.close()

        return jsonify({'status': 'ok'})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'status': 'error', 'description': 'Tag já existe. Escolha uma única.'})
    except Exception as e:
        return jsonify({'status': 'error', 'description': f'Erro ao processar imagem: {str(e)}'})


@app.route('/img_editor')
def img_editor():
    """Renderiza a página para o editor de imagens e carrega as tags."""
    conn = get_db_connection()
    cursor = conn.execute("SELECT id, descricao FROM Images ORDER BY descricao")
    images = cursor.fetchall()
    conn.close()
    return render_template('imgEditor.html', images=images)


@app.route('/get_preview', methods=['POST'])
def get_preview():
    """Retorna o URL da imagem para exibição."""
    image_id = request.form.get('id')
    conn = get_db_connection()
    cursor = conn.execute("SELECT base64 FROM Images WHERE id = ?", (image_id,))
    image_data = cursor.fetchone()
    conn.close()

    if image_data and image_data['base64']:
        # Corrigido para gerar o URL com base no nome do ficheiro guardado
        image_url = url_for('static', filename=f"uploads/{image_data['base64']}")
        return jsonify({'status': 'ok', 'base64': image_url})

    return jsonify({'status': 'error', 'description': 'Imagem não encontrada ou sem dados.'})

# --- Omitidas as outras rotas, mas pode mantê-las se necessário. ---
# ... (restante código da sua aplicação) ...


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
