from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from flask_bcrypt import Bcrypt
from models import db, User, Business, Review, Service, Post
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'somali_business_directory_secret_key_2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///directory.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Routes ---

@app.route('/')
def index():
    query = request.args.get('q', '')
    category = request.args.get('category', '')
    
    businesses_query = Business.query
    if query:
        businesses_query = businesses_query.filter(Business.name.ilike(f'%{query}%'))
    if category:
        businesses_query = businesses_query.filter_by(category=category)
        
    businesses = businesses_query.order_by(Business.created_at.desc()).all()
    latest_offers = Post.query.order_by(Post.created_at.desc()).limit(6).all()
    return render_template('index.html', businesses=businesses, query=query, category=category, latest_offers=latest_offers)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Simple validation
        if User.query.filter_by(email=email).first():
            flash('Email address already exists', 'danger')
            return redirect(url_for('register'))
        
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        user = User(username=username, email=email, password_hash=hashed_password)
        
        # Make the first user an admin
        if User.query.count() == 0:
            user.is_admin = True
            
        db.session.add(user)
        db.session.commit()
        flash('Account created! You can now log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and bcrypt.check_password_hash(user.password_hash, password):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('index'))
        else:
            flash('Login unsuccessful. Please check email and password', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/business/add', methods=['GET', 'POST'])
@login_required
def add_business():
    if request.method == 'POST':
        name = request.form.get('name')
        category = request.form.get('category')
        description = request.form.get('description')
        address = request.form.get('address')
        phone = request.form.get('phone')
        email = request.form.get('email')
        image_url = request.form.get('image_url')
        lat = request.form.get('lat')
        lng = request.form.get('lng')
        
        lat = float(lat) if lat else None
        lng = float(lng) if lng else None
        
        business = Business(
            name=name, category=category, description=description,
            address=address, phone=phone, email=email, image_url=image_url,
            lat=lat, lng=lng, owner_id=current_user.id
        )
        db.session.add(business)
        db.session.commit()
        flash('Business added successfully!', 'success')
        return redirect(url_for('business_detail', business_id=business.id))
        
    return render_template('add_business.html')

@app.route('/business/<int:business_id>', methods=['GET', 'POST'])
def business_detail(business_id):
    business = Business.query.get_or_404(business_id)
    if request.method == 'POST':
        if not current_user.is_authenticated:
            flash('You must be logged in to leave a review.', 'danger')
            return redirect(url_for('login'))
            
        rating = request.form.get('rating', type=int)
        comment = request.form.get('comment')
        
        if rating and comment:
            review = Review(rating=rating, comment=comment, user_id=current_user.id, business_id=business.id)
            db.session.add(review)
            db.session.commit()
            flash('Review added successfully!', 'success')
            return redirect(url_for('business_detail', business_id=business.id))
            
    reviews = Review.query.filter_by(business_id=business.id).order_by(Review.created_at.desc()).all()
    
    # Calculate average rating
    avg_rating = 0
    if reviews:
        avg_rating = round(sum(r.rating for r in reviews) / len(reviews), 1)
        
    return render_template('business_detail.html', business=business, reviews=reviews, avg_rating=avg_rating)

@app.route('/admin')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        abort(403)
    businesses = Business.query.all()
    users = User.query.all()
    return render_template('admin_dashboard.html', businesses=businesses, users=users)

@app.route('/business/<int:business_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_business(business_id):
    business = Business.query.get_or_404(business_id)
    if not current_user.is_admin and current_user.id != business.owner_id:
        abort(403)
        
    if request.method == 'POST':
        business.name = request.form.get('name')
        business.category = request.form.get('category')
        business.description = request.form.get('description')
        business.address = request.form.get('address')
        business.phone = request.form.get('phone')
        business.email = request.form.get('email')
        business.image_url = request.form.get('image_url')
        lat = request.form.get('lat')
        lng = request.form.get('lng')
        
        business.lat = float(lat) if lat else None
        business.lng = float(lng) if lng else None
        
        db.session.commit()
        flash('Business updated successfully!', 'success')
        return redirect(url_for('business_detail', business_id=business.id))
        
    return render_template('edit_business.html', business=business)

@app.route('/business/<int:business_id>/delete', methods=['POST'])
@login_required
def delete_business(business_id):
    business = Business.query.get_or_404(business_id)
    if not current_user.is_admin and current_user.id != business.owner_id:
        abort(403)
        
    db.session.delete(business)
    db.session.commit()
    flash('Business deleted successfully.', 'success')
    
    # Redirect back to admin dashboard if they came from there, otherwise index
    referrer = request.referrer
    if referrer and '/admin' in referrer:
        return redirect(url_for('admin_dashboard'))
    return redirect(url_for('index'))

@app.route('/contact')
def contact():
    return render_template('contact.html')

@app.route('/business/<int:business_id>/service/add', methods=['GET', 'POST'])
@login_required
def add_service(business_id):
    business = Business.query.get_or_404(business_id)
    if not current_user.is_admin and current_user.id != business.owner_id:
        abort(403)
        
    if request.method == 'POST':
        name = request.form.get('name')
        price = request.form.get('price')
        
        service = Service(name=name, price=price, business_id=business.id)
        db.session.add(service)
        db.session.commit()
        flash('Service added successfully!', 'success')
        return redirect(url_for('business_detail', business_id=business.id))
        
    return render_template('add_service.html', business=business)

@app.route('/business/<int:business_id>/service/<int:service_id>/delete', methods=['POST'])
@login_required
def delete_service(business_id, service_id):
    business = Business.query.get_or_404(business_id)
    if not current_user.is_admin and current_user.id != business.owner_id:
        abort(403)
        
    service = Service.query.get_or_404(service_id)
    db.session.delete(service)
    db.session.commit()
    flash('Service deleted successfully.', 'success')
    return redirect(url_for('business_detail', business_id=business.id))

@app.route('/business/<int:business_id>/post/add', methods=['GET', 'POST'])
@login_required
def add_post(business_id):
    business = Business.query.get_or_404(business_id)
    if not current_user.is_admin and current_user.id != business.owner_id:
        abort(403)
        
    if request.method == 'POST':
        title = request.form.get('title')
        content = request.form.get('content')
        
        post = Post(title=title, content=content, business_id=business.id)
        db.session.add(post)
        db.session.commit()
        flash('Post added successfully!', 'success')
        return redirect(url_for('business_detail', business_id=business.id))
        
    return render_template('add_post.html', business=business)

@app.route('/business/<int:business_id>/post/<int:post_id>/delete', methods=['POST'])
@login_required
def delete_post(business_id, post_id):
    business = Business.query.get_or_404(business_id)
    if not current_user.is_admin and current_user.id != business.owner_id:
        abort(403)
        
    post = Post.query.get_or_404(post_id)
    db.session.delete(post)
    db.session.commit()
    flash('Post deleted successfully.', 'success')
    return redirect(url_for('business_detail', business_id=business.id))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
