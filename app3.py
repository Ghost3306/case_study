from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from sqlalchemy import func

app = Flask(__name__)

# Database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///inventory_system.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)



class Company(db.Model):
    __tablename__ = 'companies'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)


class Warehouse(db.Model):
    __tablename__ = 'warehouses'

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    name = db.Column(db.String(255), nullable=False)


class Product(db.Model):
    __tablename__ = 'products'

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    sku = db.Column(db.String(100), unique=True, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    product_type = db.Column(db.String(50), default='single')


class Inventory(db.Model):
    __tablename__ = 'inventory'

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    warehouse_id = db.Column(db.Integer, db.ForeignKey('warehouses.id'), nullable=False)
    quantity = db.Column(db.Integer, default=0)


class Supplier(db.Model):
    __tablename__ = 'suppliers'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255))


class SupplierProduct(db.Model):
    __tablename__ = 'supplier_products'

    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey('suppliers.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)


class Sale(db.Model):
    __tablename__ = 'sales'

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    warehouse_id = db.Column(db.Integer, db.ForeignKey('warehouses.id'), nullable=False)
    quantity_sold = db.Column(db.Integer, nullable=False)
    sold_at = db.Column(db.DateTime, nullable=False)



with app.app_context():
    db.create_all()




@app.route('/setup-sample-data')
def setup_sample_data():
    try:
        # Clear old data
        Sale.query.delete()
        SupplierProduct.query.delete()
        Supplier.query.delete()
        Inventory.query.delete()
        Product.query.delete()
        Warehouse.query.delete()
        Company.query.delete()
        db.session.commit()

        # Company
        company = Company(name="ABC Company")
        db.session.add(company)
        db.session.commit()

        # Warehouse
        warehouse = Warehouse(
            company_id=company.id,
            name="Main Warehouse"
        )
        db.session.add(warehouse)
        db.session.commit()

        # Product
        product = Product(
            company_id=company.id,
            name="Widget A",
            sku="WID-001",
            price=100.00,
            product_type="single"
        )
        db.session.add(product)
        db.session.commit()

        # Inventory
        inventory = Inventory(
            product_id=product.id,
            warehouse_id=warehouse.id,
            quantity=5
        )
        db.session.add(inventory)
        db.session.commit()

        # Supplier
        supplier = Supplier(
            name="Supplier Corp",
            email="orders@supplier.com"
        )
        db.session.add(supplier)
        db.session.commit()

        # Supplier Product Link
        supplier_product = SupplierProduct(
            supplier_id=supplier.id,
            product_id=product.id
        )
        db.session.add(supplier_product)
        db.session.commit()

        # Sale
        sale = Sale(
            product_id=product.id,
            warehouse_id=warehouse.id,
            quantity_sold=15,
            sold_at=datetime.utcnow()
        )
        db.session.add(sale)
        db.session.commit()

        return jsonify({
            "message": "Sample data inserted successfully"
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "error": str(e)
        }), 500




@app.route('/api/companies/<int:company_id>/alerts/low-stock', methods=['GET'])
def get_low_stock_alerts(company_id):
    try:
        company = Company.query.get(company_id)

        if not company:
            return jsonify({
                "error": "Company not found"
            }), 404

        alerts = []

        threshold_map = {
            'single': 20,
            'bundle': 10,
            'electronics': 15,
            'grocery': 50
        }

        recent_date = datetime.utcnow() - timedelta(days=30)

        inventory_records = db.session.query(
            Inventory,
            Product,
            Warehouse
        ).join(
            Product, Inventory.product_id == Product.id
        ).join(
            Warehouse, Inventory.warehouse_id == Warehouse.id
        ).filter(
            Warehouse.company_id == company_id
        ).all()

        for inventory, product, warehouse in inventory_records:

            threshold = threshold_map.get(product.product_type, 20)

            if inventory.quantity > threshold:
                continue

            total_sales = db.session.query(
                func.sum(Sale.quantity_sold)
            ).filter(
                Sale.product_id == product.id,
                Sale.warehouse_id == warehouse.id,
                Sale.sold_at >= recent_date
            ).scalar()

            total_sales = total_sales or 0

            if total_sales == 0:
                continue

            avg_daily_sales = total_sales / 30

            if avg_daily_sales > 0:
                days_until_stockout = round(inventory.quantity / avg_daily_sales)
            else:
                days_until_stockout = None

            supplier = db.session.query(Supplier).join(
                SupplierProduct,
                Supplier.id == SupplierProduct.supplier_id
            ).filter(
                SupplierProduct.product_id == product.id
            ).first()

            supplier_info = None

            if supplier:
                supplier_info = {
                    "id": supplier.id,
                    "name": supplier.name,
                    "contact_email": supplier.email
                }

            alerts.append({
                "product_id": product.id,
                "product_name": product.name,
                "sku": product.sku,
                "warehouse_id": warehouse.id,
                "warehouse_name": warehouse.name,
                "current_stock": inventory.quantity,
                "threshold": threshold,
                "days_until_stockout": days_until_stockout,
                "supplier": supplier_info
            })

        return jsonify({
            "alerts": alerts,
            "total_alerts": len(alerts)
        }), 200

    except Exception as e:
        return jsonify({
            "error": "Failed to fetch low stock alerts",
            "details": str(e)
        }), 500




if __name__ == '__main__':
    app.run(debug=True)