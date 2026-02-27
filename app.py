import os
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from models import db, User, Product, CartItem, Order, OrderItem

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_super_secret_key_here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///ecommerce.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'images')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 # 16 MB max

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.login_message = "กรุณาเข้าสู่ระบบก่อน"
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def create_admin_and_products():
    with app.app_context():
        db.create_all()
        
        # Create admin if not exists
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin_user = User(
                username='admin',
                password=generate_password_hash('password', method='pbkdf2:sha256'),
                is_admin=True
            )
            db.session.add(admin_user)
            db.session.commit()
            
        # Create 5 sample products if none exist
        if Product.query.count() == 0:
            sample_products = [
                Product(name="Cosmetic Glow Foundation", description="A premium glow foundation for everyday beauty.", price=890.00, is_featured=True, category="Makeup", brand="SkinSense"),
                Product(name="Rose Hydrating Mist", description="Refreshing and hydrating your skin.", price=450.00, is_featured=True, category="Skincare", brand="Rose & Co."),
                Product(name="Ruby Red Lipstick", description="Long-lasting and vibrant red color.", price=390.00, is_featured=True, category="Makeup", brand="SkinSense"),
                Product(name="Charcoal Detox Mask", description="Deeply cleanse your pores.", price=550.00, is_featured=False, category="Skincare", brand="Pure Nature"),
                Product(name="Vitamin C Serum", description="Brighten your skin tone with Vitamin C.", price=790.00, is_featured=False, category="Skincare", brand="DermaGlow")
            ]
            db.session.bulk_save_objects(sample_products)
            db.session.commit()

# Ensure upload directory exists
os.makedirs(os.path.join(app.root_path, app.config['UPLOAD_FOLDER']), exist_ok=True)

# Call the initialization function
create_admin_and_products()

@app.route('/')
def home():
    featured_products = Product.query.filter_by(is_featured=True).all()
    return render_template('index.html', featured_products=featured_products)

# ---- Auth Routes ----
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash("เข้าสู่ระบบเรียบร้อยแล้ว", "success")
            if user.is_admin:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('home'))
        else:
            flash("ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง", "danger")
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user:
            flash("ชื่อผู้ใช้นี้มีอยู่ในระบบแล้ว", "danger")
        else:
            new_user = User(
                username=username,
                password=generate_password_hash(password, method='pbkdf2:sha256')
            )
            db.session.add(new_user)
            db.session.commit()
            flash("สมัครสมาชิกเรียบร้อยแล้ว กรุณาเข้าสู่ระบบ", "success")
            return redirect(url_for('login'))
            
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("ออกจากระบบเรียบร้อยแล้ว", "info")
    return redirect(url_for('home'))

# ---- Store Routes ----
@app.route('/products')
def products():
    all_products = Product.query.all()
    return render_template('products.html', products=all_products)

@app.route('/categories')
def categories():
    cats = db.session.query(Product.category).distinct().all()
    categories_list = [c[0] for c in cats if c[0]]
    return render_template('categories.html', categories=categories_list)

@app.route('/category/<string:category_name>')
def category_products(category_name):
    products = Product.query.filter_by(category=category_name).all()
    return render_template('products.html', products=products, title=f"หมวดหมู่: {category_name}")

@app.route('/brands')
def brands():
    brs = db.session.query(Product.brand).distinct().all()
    brands_list = [b[0] for b in brs if b[0]]
    return render_template('brands.html', brands=brands_list)

@app.route('/brand/<string:brand_name>')
def brand_products(brand_name):
    products = Product.query.filter_by(brand=brand_name).all()
    return render_template('products.html', products=products, title=f"แบรนด์: {brand_name}")

@app.route('/new_arrivals')
def new_arrivals():
    products = Product.query.order_by(Product.id.desc()).limit(10).all()
    return render_template('products.html', products=products, title="สินค้ามาใหม่")

@app.route('/product/<int:product_id>')
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    return render_template('product_detail.html', product=product)

@app.route('/add_to_cart/<int:product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    quantity = int(request.form.get('quantity', 1))
    product = Product.query.get_or_404(product_id)
    
    # Check if item already in cart
    cart_item = CartItem.query.filter_by(user_id=current_user.id, product_id=product_id).first()
    if cart_item:
        cart_item.quantity += quantity
    else:
        cart_item = CartItem(user_id=current_user.id, product_id=product_id, quantity=quantity)
        db.session.add(cart_item)
        
    db.session.commit()
    flash(f'เพิ่ม {product.name} จำนวน {quantity} ชิ้น ลงในตะกร้าแล้ว', 'success')
    return redirect(url_for('cart'))

@app.route('/cart')
@login_required
def cart():
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    total = sum(item.product.price * item.quantity for item in cart_items)
    return render_template('cart.html', cart_items=cart_items, total=total)

@app.route('/update_cart/<int:item_id>', methods=['POST'])
@login_required
def update_cart(item_id):
    cart_item = CartItem.query.get_or_404(item_id)
    if cart_item.user_id != current_user.id:
        flash("ไม่ได้รับอนุญาต", "danger")
        return redirect(url_for('cart'))
        
    action = request.form.get('action')
    if action == 'increase':
        cart_item.quantity += 1
    elif action == 'decrease':
        cart_item.quantity -= 1
        if cart_item.quantity <= 0:
            db.session.delete(cart_item)
    elif action == 'remove':
        db.session.delete(cart_item)
        
    db.session.commit()
    return redirect(url_for('cart'))

@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    if not cart_items:
        flash("ไม่มีสินค้าในตะกร้า", "warning")
        return redirect(url_for('products'))
        
    total = sum(item.product.price * item.quantity for item in cart_items)
    
    if request.method == 'POST':
        # Handing payment slip upload
        if 'slip' not in request.files:
            flash("กรุณาอัปโหลดสลิปการโอนเงิน", "danger")
            return redirect(request.url)
            
        slip_file = request.files['slip']
        if slip_file.filename == '':
            flash("กรุณาเลือกไฟล์สลิป", "danger")
            return redirect(request.url)
            
        if slip_file:
            from datetime import datetime
            import uuid
            # Extract extension safely assuming . is present, or default back
            ext = slip_file.filename.rsplit('.', 1)[1].lower() if '.' in slip_file.filename else 'jpg'
            unique_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8]}.{ext}"
            
            slip_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            slip_file.save(os.path.join(app.root_path, slip_path))
            
            # Create Order
            new_order = Order(
                user_id=current_user.id,
                total_price=total,
                status='Pending',
                payment_slip_url=unique_filename # Save relative path within static/uploads
            )
            db.session.add(new_order)
            db.session.commit() # Commit to get order ID
            
            # Move items from Cart to OrderItems
            for item in cart_items:
                order_item = OrderItem(
                    order_id=new_order.id,
                    product_id=item.product_id,
                    quantity=item.quantity,
                    price=item.product.price
                )
                db.session.add(order_item)
                db.session.delete(item)
                
            db.session.commit()
            flash("สั่งซื้อสินค้าเรียบร้อยแล้ว รอผู้ดูแลระบบตรวจสอบการชำระเงิน", "success")
            return redirect(url_for('history'))

    return render_template('checkout.html', total=total)

@app.route('/history')
@login_required
def history():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('history.html', orders=orders)


# ---- Admin Routes ----
@app.route('/admin')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        flash("ไม่มีสิทธิ์เข้าถึง", "danger")
        return redirect(url_for('home'))
    return render_template('admin/dashboard.html')

@app.route('/admin/products')
@login_required
def admin_products():
    if not current_user.is_admin:
        flash("ไม่มีสิทธิ์เข้าถึง", "danger")
        return redirect(url_for('home'))
        
    products = Product.query.order_by(Product.id.desc()).all()
    return render_template('admin/products.html', products=products)

@app.route('/admin/products/add', methods=['POST'])
@login_required
def admin_add_product():
    if not current_user.is_admin:
        return redirect(url_for('home'))
        
    name = request.form.get('name')
    description = request.form.get('description')
    price = float(request.form.get('price'))
    is_featured = 'is_featured' in request.form
    
    # Handle image upload
    image_filename = 'default_product.jpg'
    if 'image' in request.files:
        image_file = request.files['image']
        if image_file.filename != '':
            import uuid
            ext = image_file.filename.rsplit('.', 1)[1].lower() if '.' in image_file.filename else 'jpg'
            unique_filename = f"prod_{uuid.uuid4().hex[:8]}.{ext}"
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            image_file.save(os.path.join(app.root_path, image_path))
            image_filename = unique_filename
            
    new_product = Product(
        name=name,
        description=description,
        price=price,
        image=image_filename,
        is_featured=is_featured,
        category=request.form.get('category'),
        brand=request.form.get('brand')
    )
    db.session.add(new_product)
    db.session.commit()
    flash("เพิ่มสินค้าเรียบร้อย", "success")
    return redirect(url_for('admin_products'))

@app.route('/admin/products/edit/<int:product_id>', methods=['POST'])
@login_required
def admin_edit_product(product_id):
    if not current_user.is_admin:
        return redirect(url_for('home'))
        
    product = Product.query.get_or_404(product_id)
    product.name = request.form.get('name')
    product.description = request.form.get('description')
    product.price = float(request.form.get('price'))
    product.is_featured = 'is_featured' in request.form
    product.category = request.form.get('category')
    product.brand = request.form.get('brand')
    
    if 'image' in request.files:
        image_file = request.files['image']
        if image_file.filename != '':
            import uuid
            ext = image_file.filename.rsplit('.', 1)[1].lower() if '.' in image_file.filename else 'jpg'
            unique_filename = f"prod_{uuid.uuid4().hex[:8]}.{ext}"
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            image_file.save(os.path.join(app.root_path, image_path))
            product.image = unique_filename
            
    db.session.commit()
    flash("อัปเดตสินค้าเรียบร้อย", "success")
    return redirect(url_for('admin_products'))

@app.route('/admin/products/delete/<int:product_id>', methods=['POST'])
@login_required
def admin_delete_product(product_id):
    if not current_user.is_admin:
        return redirect(url_for('home'))
        
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    flash("ลบสินค้าเรียบร้อย", "success")
    return redirect(url_for('admin_products'))


@app.route('/admin/orders')
@login_required
def admin_orders():
    if not current_user.is_admin:
        flash("ไม่มีสิทธิ์เข้าถึง", "danger")
        return redirect(url_for('home'))
        
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=orders)

@app.route('/admin/orders/update_status/<int:order_id>', methods=['POST'])
@login_required
def admin_update_order(order_id):
    if not current_user.is_admin:
        return redirect(url_for('home'))
        
    order = Order.query.get_or_404(order_id)
    new_status = request.form.get('status')
    if new_status in ['Pending', 'Approved', 'Rejected']:
        order.status = new_status
        db.session.commit()
        flash(f"อัปเดตสถานะคำสั่งซื้อ #{order.id} เป็น {new_status} เรียบร้อย", "success")
        
    return redirect(url_for('admin_orders'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)
