from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError
from datetime import datetime

app = Flask(__name__)
# Using SQLite for simplicity; change DATABASE URI for other DBs.
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///library.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

@app.route("/")
def home():
    return {"message": "API running"}

db = SQLAlchemy(app)


# Models

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(200), unique=True, nullable=False)

    borrowed_books = db.relationship('Borrow', back_populates='user', cascade='all, delete-orphan')

    def to_dict(self):
        return {'id': self.id, 'name': self.name, 'email': self.email}


class Author(db.Model):
    __tablename__ = 'authors'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)

    books = db.relationship('Book', back_populates='author', cascade='all, delete-orphan')

    def to_dict(self):
        return {'id': self.id, 'name': self.name}


class Book(db.Model):
    __tablename__ = 'books'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey('authors.id'), nullable=False)

    author = db.relationship('Author', back_populates='books')
    borrows = db.relationship('Borrow', back_populates='book', cascade='all, delete-orphan')

    def to_dict(self):
        return {'id': self.id, 'title': self.title, 'author_id': self.author_id, 'author_name': self.author.name if self.author else None}


class Borrow(db.Model):
    __tablename__ = 'borrows'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id'), nullable=False)
    borrow_date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship('User', back_populates='borrowed_books')
    book = db.relationship('Book', back_populates='borrows')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'user_name': self.user.name if self.user else None,
            'book_id': self.book_id,
            'book_title': self.book.title if self.book else None,
            'borrow_date': self.borrow_date.isoformat()
        }


# Initialize DB
with app.app_context():
    db.create_all()


# Helper

def get_json_or_400():
    if not request.is_json:
        return jsonify({'error': 'Request must be JSON'}), 400
    return request.get_json()


# User CRUD

@app.route('/users', methods=['POST'])
def create_user():
    data = get_json_or_400()
    name = data.get('name')
    email = data.get('email')
    if not name or not email:
        return jsonify({'error': 'name and email are required'}), 400
    user = User(name=name, email=email)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': 'email must be unique'}), 409
    return jsonify(user.to_dict()), 201

@app.route('/users', methods=['GET'])
def get_users():
    users = User.query.all()
    return jsonify([u.to_dict() for u in users]), 200

@app.route('/users/<int:user_id>', methods=['GET'])
def get_user(user_id):
    user = User.query.get_or_404(user_id)
    return jsonify(user.to_dict()), 200

@app.route('/users/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    user = User.query.get_or_404(user_id)
    data = get_json_or_400()
    name = data.get('name')
    email = data.get('email')
    if name:
        user.name = name
    if email:
        user.email = email
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': 'email must be unique'}), 409
    return jsonify(user.to_dict()), 200

@app.route('/users/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': f'User {user_id} deleted'}), 200

# ======================
# Author CRUD
# ======================
@app.route('/authors', methods=['POST'])
def create_author():
    data = get_json_or_400()
    name = data.get('name')
    if not name:
        return jsonify({'error': 'name is required'}), 400
    author = Author(name=name)
    db.session.add(author)
    db.session.commit()
    return jsonify(author.to_dict()), 201

@app.route('/authors', methods=['GET'])
def get_authors():
    authors = Author.query.all()
    return jsonify([a.to_dict() for a in authors]), 200

@app.route('/authors/<int:author_id>/books', methods=['GET'])
def get_author_books(author_id):
    author = Author.query.get_or_404(author_id)
    books = [b.to_dict() for b in author.books]
    return jsonify({'author': author.to_dict(), 'books': books}), 200

# ======================
# Book CRUD
# ======================
@app.route('/books', methods=['POST'])
def create_book():
    data = get_json_or_400()
    title = data.get('title')
    author_id = data.get('author_id')
    if not title or not author_id:
        return jsonify({'error': 'title and author_id are required'}), 400
    # Ensure author exists
    author = Author.query.get(author_id)
    if not author:
        return jsonify({'error': 'author_id not found'}), 404
    book = Book(title=title, author_id=author_id)
    db.session.add(book)
    db.session.commit()
    return jsonify(book.to_dict()), 201

@app.route('/books', methods=['GET'])
def get_books():
    books = Book.query.all()
    return jsonify([b.to_dict() for b in books]), 200

@app.route('/books/author/<int:author_id>', methods=['GET'])
def get_books_by_author(author_id):
    author = Author.query.get_or_404(author_id)
    books = [b.to_dict() for b in author.books]
    return jsonify({'author': author.to_dict(), 'books': books}), 200

@app.route('/books/<int:book_id>', methods=['DELETE'])
def delete_book(book_id):
    book = Book.query.get_or_404(book_id)
    db.session.delete(book)
    db.session.commit()
    return jsonify({'message': f'Book {book_id} deleted'}), 200

# ======================
# Borrow CRUD
# ======================
@app.route('/borrows', methods=['POST'])
def borrow_book():
    """
    Create a borrow record.
    JSON body: { "user_id": int, "book_id": int, "borrow_date": optional ISO datetime }
    """
    data = get_json_or_400()
    user_id = data.get('user_id')
    book_id = data.get('book_id')
    borrow_date_str = data.get('borrow_date')

    if not user_id or not book_id:
        return jsonify({'error': 'user_id and book_id are required'}), 400

    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'user_id not found'}), 404
    book = Book.query.get(book_id)
    if not book:
        return jsonify({'error': 'book_id not found'}), 404

    if borrow_date_str:
        try:
            borrow_date = datetime.fromisoformat(borrow_date_str)
        except Exception:
            return jsonify({'error': 'borrow_date must be ISO format'}), 400
    else:
        borrow_date = datetime.utcnow()

    borrow = Borrow(user_id=user_id, book_id=book_id, borrow_date=borrow_date)
    db.session.add(borrow)
    db.session.commit()
    return jsonify(borrow.to_dict()), 201

@app.route('/users/<int:user_id>/borrows', methods=['GET'])
def get_user_borrows(user_id):
    user = User.query.get_or_404(user_id)
    borrows = [b.to_dict() for b in user.borrowed_books]
    return jsonify({'user': user.to_dict(), 'borrows': borrows}), 200

@app.route('/books/<int:book_id>/borrowers', methods=['GET'])
def get_book_borrowers(book_id):
    book = Book.query.get_or_404(book_id)
    borrowers = [b.user.to_dict() for b in book.borrows if b.user]
    # Also show borrow records for context
    borrows = [b.to_dict() for b in book.borrows]
    return jsonify({'book': book.to_dict(), 'borrowers': borrowers, 'borrows': borrows}), 200

# Optionally: list all borrows
@app.route('/borrows', methods=['GET'])
def list_all_borrows():
    borrows = Borrow.query.order_by(Borrow.borrow_date.desc()).all()
    return jsonify([b.to_dict() for b in borrows]), 200

# ======================
# Error handlers
# ======================
@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(400)
def bad_request(e):
    return jsonify({'error': 'Bad request'}), 400

# ======================
# Run
# ======================
if __name__ == '__main__':
    app.run(debug=True)
