from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from decimal import Decimal, InvalidOperation

app = Flask(__name__)


app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///products.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


class Product(db.Model):
    __tablename__ = 'products'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    sku = db.Column(db.String(50), unique=True, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)


class Warehouse(db.Model):
    __tablename__ = 'warehouses'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)


class Inventory(db.Model):
    __tablename__ = 'inventory'

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    warehouse_id = db.Column(db.Integer, db.ForeignKey('warehouses.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=0)


with app.app_context():
    db.create_all()


    if Warehouse.query.count() == 0:
        default_warehouse = Warehouse(name="Main Warehouse")
        db.session.add(default_warehouse)
        db.session.commit()

@app.route('/api/products', methods=['POST'])
def create_product():
    data = request.get_json()


    if not data:
        return jsonify({"error": "Invalid or missing JSON body"}), 400

  
    required_fields = ['name', 'sku', 'price']
    for field in required_fields:
        if field not in data or data[field] in [None, ""]:
            return jsonify({"error": f"{field} is required"}), 400

   
    existing_product = Product.query.filter_by(sku=data['sku']).first()
    if existing_product:
        return jsonify({"error": "SKU already exists"}), 409

    try:
        price = Decimal(str(data['price']))
        if price < 0:
            return jsonify({"error": "Price cannot be negative"}), 400
    except (InvalidOperation, ValueError):
        return jsonify({"error": "Invalid price value"}), 400

  
    warehouse_id = data.get('warehouse_id')
    initial_quantity = data.get('initial_quantity', 0)

    try:
        initial_quantity = int(initial_quantity)
        if initial_quantity < 0:
            return jsonify({"error": "Initial quantity cannot be negative"}), 400
    except ValueError:
        return jsonify({"error": "Invalid quantity value"}), 400

    
    if warehouse_id:
        warehouse = Warehouse.query.get(warehouse_id)
        if not warehouse:
            return jsonify({"error": "Warehouse not found"}), 404

    try:
        
        product = Product(
            name=data['name'],
            sku=data['sku'],
            price=price
        )

        db.session.add(product)
        db.session.flush()  

        
        if warehouse_id:
            inventory = Inventory(
                product_id=product.id,
                warehouse_id=warehouse_id,
                quantity=initial_quantity
            )
            db.session.add(inventory)

        
        db.session.commit()

        return jsonify({
            "message": "Product created successfully",
            "product_id": product.id
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "error": "Failed to create product",
            "details": str(e)
        }), 500

@app.route('/api/products', methods=['GET'])
def get_products():
    products = Product.query.all()

    result = []

    for product in products:
        inventory_records = Inventory.query.filter_by(product_id=product.id).all()

        inventory_data = []
        for inv in inventory_records:
            warehouse = Warehouse.query.get(inv.warehouse_id)

            inventory_data.append({
                "warehouse_id": inv.warehouse_id,
                "warehouse_name": warehouse.name if warehouse else None,
                "quantity": inv.quantity
            })

        result.append({
            "id": product.id,
            "name": product.name,
            "sku": product.sku,
            "price": float(product.price),
            "inventory": inventory_data
        })

    return jsonify(result), 200

@app.route('/api/warehouses', methods=['GET'])
def get_warehouses():
    warehouses = Warehouse.query.all()

    result = []
    for warehouse in warehouses:
        result.append({
            "id": warehouse.id,
            "name": warehouse.name
        })

    return jsonify(result), 200

if __name__ == '__main__':
    app.run(debug=True)