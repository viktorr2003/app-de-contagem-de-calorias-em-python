# coding=utf-8
# -*- coding: utf-8 -*-
"""
Este é o código da sua aplicação Flask, ajustado para ser executado
como uma função serverless no Vercel.

O trecho `if __name__ == '__main__':` é removido para que o Vercel possa
executar a aplicação corretamente.
"""

import os
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

# --- Configuração do Aplicativo Flask ---
app = Flask(__name__)
# Define o caminho do banco de dados SQLite, usando um caminho gravável no Vercel.
# Isso resolve o erro de permissão.
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:////tmp/saas_dieta.db'
app.config['SECRET_KEY'] = 'uma-chave-secreta-muito-segura-e-longa-para-a-sessao'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# --- Inicialização de Extensões ---
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# --- Modelos do Banco de Dados ---
class User(db.Model, UserMixin):
    """Modelo para a tabela de usuários."""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    # Relação com as entradas de alimentos
    food_entries = db.relationship('FoodEntry', backref='user', lazy=True)

    def set_password(self, password):
        """Criptografa e define a senha do usuário."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verifica se a senha fornecida corresponde à senha armazenada."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"

class FoodEntry(db.Model):
    """Modelo para as entradas de alimentos de cada usuário."""
    id = db.Column(db.Integer, primary_key=True)
    food_name = db.Column(db.String(100), nullable=False)
    calories = db.Column(db.Float, nullable=False)
    protein = db.Column(db.Float, default=0.0)
    carbs = db.Column(db.Float, default=0.0)
    fats = db.Column(db.Float, default=0.0)
    entry_date = db.Column(db.Date, nullable=False, default=date.today)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    def __repr__(self):
        return f"<FoodEntry '{self.food_name}' - {self.calories} cal>"

# --- Função de Carregamento de Usuário para Flask-Login ---
@login_manager.user_loader
def load_user(user_id):
    """Carrega um usuário pelo ID para o Flask-Login."""
    return User.query.get(int(user_id))

# --- Rotas da Aplicação ---

@app.route('/')
def index():
    """Rota da página inicial."""
    return redirect(url_for('dashboard'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Rota para o registro de novos usuários."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user:
            flash('Nome de usuário já existe. Por favor, escolha outro.', 'danger')
        else:
            new_user = User(username=username)
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.commit()
            flash('Sua conta foi criada com sucesso! Faça o login.', 'success')
            return redirect(url_for('login'))
            
    return render_template_string(TEMPLATES['register'])

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Rota para o login de usuários."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            flash('Login bem-sucedido!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Login sem sucesso. Verifique seu nome de usuário e senha.', 'danger')

    return render_template_string(TEMPLATES['login'])

@app.route('/logout')
@login_required
def logout():
    """Rota para fazer logout."""
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    """Rota principal do painel do usuário."""
    today = date.today()
    # Busca todas as entradas de alimentos do usuário logado para o dia de hoje
    food_entries = FoodEntry.query.filter_by(user_id=current_user.id, entry_date=today).all()

    # Calcula os totais de calorias e macros
    total_calories = sum(entry.calories for entry in food_entries)
    total_protein = sum(entry.protein for entry in food_entries)
    total_carbs = sum(entry.carbs for entry in food_entries)
    total_fats = sum(entry.fats for entry in food_entries)
    
    return render_template_string(TEMPLATES['dashboard'], 
        food_entries=food_entries,
        today=today,
        total_calories=total_calories,
        total_protein=total_protein,
        total_carbs=total_carbs,
        total_fats=total_fats)

@app.route('/add_food', methods=['POST'])
@login_required
def add_food():
    """Rota para adicionar uma nova entrada de alimento."""
    food_name = request.form.get('food_name')
    calories = request.form.get('calories')
    protein = request.form.get('protein')
    carbs = request.form.get('carbs')
    fats = request.form.get('fats')

    if not food_name or not calories:
        flash('Nome do alimento e calorias são campos obrigatórios.', 'danger')
        return redirect(url_for('dashboard'))

    try:
        new_entry = FoodEntry(
            food_name=food_name,
            calories=float(calories),
            protein=float(protein) if protein else 0.0,
            carbs=float(carbs) if carbs else 0.0,
            fats=float(fats) if fats else 0.0,
            user_id=current_user.id
        )
        db.session.add(new_entry)
        db.session.commit()
        flash('Alimento adicionado com sucesso!', 'success')
    except (ValueError, TypeError):
        flash('Por favor, insira valores numéricos válidos para calorias e macros.', 'danger')

    return redirect(url_for('dashboard'))

@app.route('/delete_food/<int:entry_id>', methods=['POST'])
@login_required
def delete_food(entry_id):
    """Rota para excluir uma entrada de alimento."""
    entry_to_delete = FoodEntry.query.get_or_404(entry_id)
    # Apenas o usuário que criou a entrada pode excluí-la
    if entry_to_delete.user_id != current_user.id:
        flash('Você não tem permissão para excluir esta entrada.', 'danger')
        return redirect(url_for('dashboard'))
    
    db.session.delete(entry_to_delete)
    db.session.commit()
    flash('Entrada de alimento excluída com sucesso!', 'success')
    return redirect(url_for('dashboard'))


# --- Dicionário de Templates HTML ---
# Usamos render_template_string para incluir os templates diretamente no código Python
# para que o aplicativo seja autônomo.
from flask import render_template_string

TEMPLATES = {
    'base': """
<!doctype html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SaaS de Dieta e Calorias</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Inter', sans-serif; background-color: #f3f4f6; }
        .flash-message {
            position: fixed; top: 1rem; left: 50%; transform: translateX(-50%);
            z-index: 1000; padding: 1rem 2rem; border-radius: 0.5rem;
            color: white; font-weight: 500;
        }
        .flash-success { background-color: #10b981; }
        .flash-danger { background-color: #ef4444; }
    </style>
</head>
<body class="min-h-screen flex flex-col items-center p-4 md:p-8">
    <header class="w-full max-w-4xl flex justify-between items-center py-4 mb-8">
        <div class="text-2xl font-bold text-gray-800">SaaS Dieta</div>
        <nav>
            {% if current_user.is_authenticated %}
                <a href="{{ url_for('dashboard') }}" class="text-gray-600 hover:text-gray-900 mx-2">Painel</a>
                <a href="{{ url_for('logout') }}" class="text-white bg-red-500 hover:bg-red-600 px-4 py-2 rounded-lg font-medium shadow-md transition-colors">Sair</a>
            {% else %}
                <a href="{{ url_for('login') }}" class="text-gray-600 hover:text-gray-900 mx-2">Entrar</a>
                <a href="{{ url_for('register') }}" class="text-white bg-blue-500 hover:bg-blue-600 px-4 py-2 rounded-lg font-medium shadow-md transition-colors">Registrar</a>
            {% endif %}
        </nav>
    </header>
    <main class="w-full max-w-4xl bg-white rounded-xl shadow-lg p-6 md:p-10">
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                {% for category, message in messages %}
                    <div class="flash-message flash-{{ category }}">{{ message }}</div>
                {% endfor %}
            {% endif %}
        {% endwith %}
        {% block content %}{% endblock %}
    </main>
</body>
</html>
""",
    'register': """
{% extends "base" %}
{% block content %}
<div class="text-center">
    <h1 class="text-3xl font-bold text-gray-800 mb-6">Criar uma Conta</h1>
    <form method="POST" action="{{ url_for('register') }}" class="max-w-md mx-auto space-y-4">
        <div>
            <input type="text" name="username" placeholder="Nome de Usuário" required class="w-full p-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors">
        </div>
        <div>
            <input type="password" name="password" placeholder="Senha" required class="w-full p-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors">
        </div>
        <button type="submit" class="w-full bg-blue-500 hover:bg-blue-600 text-white font-bold py-3 px-4 rounded-lg shadow-md transition-colors">
            Registrar
        </button>
    </form>
    <p class="mt-4 text-gray-600">Já tem uma conta? <a href="{{ url_for('login') }}" class="text-blue-500 hover:underline">Entre aqui</a></p>
</div>
{% endblock %}
""",
    'login': """
{% extends "base" %}
{% block content %}
<div class="text-center">
    <h1 class="text-3xl font-bold text-gray-800 mb-6">Entrar</h1>
    <form method="POST" action="{{ url_for('login') }}" class="max-w-md mx-auto space-y-4">
        <div>
            <input type="text" name="username" placeholder="Nome de Usuário" required class="w-full p-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors">
        </div>
        <div>
            <input type="password" name="password" placeholder="Senha" required class="w-full p-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors">
        </div>
        <button type="submit" class="w-full bg-blue-500 hover:bg-blue-600 text-white font-bold py-3 px-4 rounded-lg shadow-md transition-colors">
            Entrar
        </button>
    </form>
    <p class="mt-4 text-gray-600">Não tem uma conta? <a href="{{ url_for('register') }}" class="text-blue-500 hover:underline">Registre-se aqui</a></p>
</div>
{% endblock %}
""",
    'dashboard': """
{% extends "base" %}
{% block content %}
<div>
    <h1 class="text-3xl font-bold text-gray-800 mb-6">Olá, {{ current_user.username }}!</h1>
    <div class="mb-8 p-6 bg-blue-50 rounded-lg shadow-inner">
        <h2 class="text-2xl font-semibold text-gray-700 mb-4">Resumo Diário ({{ today }})</h2>
        <div class="grid grid-cols-2 md:grid-cols-4 gap-4 text-center">
            <div class="p-4 bg-white rounded-lg shadow">
                <p class="text-lg font-medium text-gray-500">Calorias</p>
                <p class="text-3xl font-bold text-blue-600">{{ total_calories | round(2) }}</p>
            </div>
            <div class="p-4 bg-white rounded-lg shadow">
                <p class="text-lg font-medium text-gray-500">Proteína (g)</p>
                <p class="text-3xl font-bold text-green-600">{{ total_protein | round(2) }}</p>
            </div>
            <div class="p-4 bg-white rounded-lg shadow">
                <p class="text-lg font-medium text-gray-500">Carboidratos (g)</p>
                <p class="text-3xl font-bold text-orange-600">{{ total_carbs | round(2) }}</p>
            </div>
            <div class="p-4 bg-white rounded-lg shadow">
                <p class="text-lg font-medium text-gray-500">Gorduras (g)</p>
                <p class="text-3xl font-bold text-red-600">{{ total_fats | round(2) }}</p>
            </div>
        </div>
    </div>
    <div class="grid md:grid-cols-2 gap-8">
        <div class="p-6 bg-gray-50 rounded-lg shadow">
            <h2 class="text-2xl font-semibold text-gray-700 mb-4">Adicionar Alimento</h2>
            <form action="{{ url_for('add_food') }}" method="POST" class="space-y-4">
                <div>
                    <input type="text" name="food_name" placeholder="Nome do Alimento" required class="w-full p-3 border border-gray-300 rounded-lg">
                </div>
                <div>
                    <input type="number" name="calories" placeholder="Calorias (kcal)" required step="0.01" class="w-full p-3 border border-gray-300 rounded-lg">
                </div>
                <div>
                    <input type="number" name="protein" placeholder="Proteína (g)" step="0.01" class="w-full p-3 border border-gray-300 rounded-lg">
                </div>
                <div>
                    <input type="number" name="carbs" placeholder="Carboidratos (g)" step="0.01" class="w-full p-3 border border-gray-300 rounded-lg">
                </div>
                <div>
                    <input type="number" name="fats" placeholder="Gorduras (g)" step="0.01" class="w-full p-3 border border-gray-300 rounded-lg">
                </div>
                <button type="submit" class="w-full bg-green-500 hover:bg-green-600 text-white font-bold py-3 px-4 rounded-lg shadow-md transition-colors">
                    Adicionar
                </button>
            </form>
        </div>
        <div class="p-6 bg-gray-50 rounded-lg shadow">
            <h2 class="text-2xl font-semibold text-gray-700 mb-4">Histórico de Hoje</h2>
            {% if food_entries %}
                <ul class="space-y-2">
                    {% for entry in food_entries %}
                        <li class="p-3 bg-white rounded-lg shadow-sm flex justify-between items-center">
                            <div>
                                <p class="font-medium">{{ entry.food_name }}</p>
                                <p class="text-sm text-gray-500">{{ entry.calories | round(2) }} kcal</p>
                            </div>
                            <form action="{{ url_for('delete_food', entry_id=entry.id) }}" method="POST" class="ml-4">
                                <button type="submit" class="text-red-500 hover:text-red-700 transition-colors">
                                    <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
                                        <path fill-rule="evenodd" d="M9 2a1 1 0 00-.894.553L7.382 4H4a1 1 0 000 2v10a2 2 0 002 2h8a2 2 0 002-2V6a1 1 0 100-2h-3.382l-.724-1.447A1 1 0 0011 2H9zM7 8a1 1 0 012 0v6a1 1 0 11-2 0V8zm6 0a1 1 0 012 0v6a1 1 0 11-2 0V8z" clip-rule="evenodd" />
                                    </svg>
                                </button>
                            </form>
                        </li>
                    {% endfor %}
                </ul>
            {% else %}
                <p class="text-gray-500 italic">Nenhum alimento registrado para hoje.</p>
            {% endif %}
        </div>
    </div>
</div>
{% endblock %}
""",
}

# --- Cria o Banco de Dados na Primeira Execução ---
# A função app.app_context() cria um contexto de aplicação
# que é necessário para operações de banco de dados
with app.app_context():
    # Verifica se o arquivo do banco de dados já existe antes de criá-lo.
    # Isso evita erros de permissão em ambientes como o Vercel.
    if not os.path.exists('/tmp/saas_dieta.db'):
        db.create_all()

