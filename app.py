from flask import Flask, render_template, request, jsonify, redirect, url_for, abort
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import or_, and_
from datetime import datetime
import math
import os
import json

app = Flask(__name__, static_folder='static', template_folder='templates')

# --- Config ---
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'dev-secret'  # replace in production

db = SQLAlchemy(app)

# --- Models ---
class Property(db.Model):
    __tablename__ = 'properties'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    location = db.Column(db.String(120), index=True)
    address = db.Column(db.String(200))
    price = db.Column(db.Integer, index=True)
    bedrooms = db.Column(db.Integer, index=True)
    bathrooms = db.Column(db.Integer)
    size_sqft = db.Column(db.Integer)
    property_type = db.Column(db.String(50), index=True)  # Apartment, House, Condo, Townhouse
    amenities = db.Column(db.String(400))  # comma-separated list
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    images = db.relationship('PropertyImage', backref='property', lazy=True, cascade="all, delete-orphan")

    def to_card(self):
        return {
            "id": self.id,
            "title": self.title,
            "location": self.location,
            "address": self.address,
            "price": self.price,
            "bedrooms": self.bedrooms,
            "bathrooms": self.bathrooms,
            "size_sqft": self.size_sqft,
            "property_type": self.property_type,
            "amenities": (self.amenities or "").split(","),
            "coords": [self.latitude, self.longitude] if self.latitude and self.longitude else None,
            "images": [img.url for img in self.images] or ["/static/images/placeholder.jpg"],
        }

    def to_detail(self):
        data = self.to_card()
        data["description"] = f"Beautiful {self.bedrooms}-bedroom {self.property_type.lower()} in {self.location}."
        return data

class PropertyImage(db.Model):
    __tablename__ = 'property_images'
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey('properties.id'), nullable=False, index=True)
    url = db.Column(db.String(300), nullable=False)

class Inquiry(db.Model):
    __tablename__ = 'inquiries'
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey('properties.id'), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(50))
    message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# --- Routes: Pages ---
@app.route('/')
def index():
    return render_template('listings.html')

@app.route('/listing/<int:prop_id>')
def listing(prop_id):
    prop = Property.query.get_or_404(prop_id)
    return render_template('listing.html', prop=prop)

# --- Routes: API ---
@app.route('/api/properties')
def api_properties():
    # Filters
    q_location = request.args.get('location', '', type=str).strip()
    q_min_price = request.args.get('min_price', type=int)
    q_max_price = request.args.get('max_price', type=int)
    q_bedrooms = request.args.get('bedrooms', type=int)
    q_type = request.args.get('property_type', '', type=str).strip()
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 9, type=int), 30)

    query = Property.query

    if q_location:
        like = f"%{q_location.lower()}%"
        query = query.filter(db.func.lower(Property.location).like(like) | db.func.lower(Property.address).like(like))

    if q_min_price is not None:
        query = query.filter(Property.price >= q_min_price)
    if q_max_price is not None:
        query = query.filter(Property.price <= q_max_price)

    if q_bedrooms is not None:
        query = query.filter(Property.bedrooms >= q_bedrooms)

    if q_type:
        query = query.filter(db.func.lower(Property.property_type) == q_type.lower())

    query = query.order_by(Property.created_at.desc(), Property.id.desc())

    total = query.count()
    total_pages = math.ceil(total / per_page) if per_page else 1
    results = query.paginate(page=page, per_page=per_page, error_out=False)

    data = [p.to_card() for p in results.items]
    return jsonify({
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
        "items": data
    })

@app.route('/api/properties/<int:prop_id>')
def api_property_detail(prop_id):
    prop = Property.query.get_or_404(prop_id)
    return jsonify(prop.to_detail())

@app.route('/api/inquiry', methods=['POST'])
def api_inquiry():
    payload = request.get_json(silent=True) or request.form
    try:
        property_id = int(payload.get('property_id', '0'))
        name = payload.get('name', '').strip()
        email = payload.get('email', '').strip()
        phone = payload.get('phone', '').strip()
        message = payload.get('message', '').strip()
        if not (property_id and name and email):
            return jsonify({"ok": False, "error": "Missing required fields"}), 400
        if not Property.query.get(property_id):
            return jsonify({"ok": False, "error": "Invalid property"}), 404
        inquiry = Inquiry(property_id=property_id, name=name, email=email, phone=phone, message=message)
        db.session.add(inquiry)
        db.session.commit()
        return jsonify({"ok": True})
    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500

# Health check
@app.route('/api/health')
def health():
    return jsonify({"status": "ok"})

def bootstrap():
    # Initialize DB and seed if empty
    with app.app_context():
        db.create_all()
        if Property.query.count() == 0:
            seed_sample_data()

def seed_sample_data():
    import random
    cities = [
        ("Nairobi", -1.286389, 36.817223),
        ("Mombasa", -4.043477, 39.668206),
        ("Kisumu", -0.091702, 34.767956),
        ("Nakuru", -0.303099, 36.080025),
        ("Eldoret", 0.520360, 35.269780),
    ]
    types = ["Apartment", "House", "Condo", "Townhouse"]
    amenities_list = ["Parking", "Wi-Fi", "Balcony", "Gym", "Pool", "Garden", "Security", "Backup power"]

    def picsum(id):
        return f"https://picsum.photos/seed/rent{id}/800/600"

    for i in range(1, 31):
        city, lat, lng = random.choice(cities)
        bedrooms = random.randint(1, 5)
        bathrooms = max(1, min(3, bedrooms - 1))
        price = random.randint(200, 2500) * 10
        size = random.randint(500, 2500)
        ptype = random.choice(types)
        amenities = ",".join(sorted(set(random.sample(amenities_list, k=random.randint(3, 6)))))
        prop = Property(
            title=f"{city} {bedrooms}BR {ptype} #{i}",
            location=city,
            address=f"{random.randint(1, 120)} Example Rd, {city}",
            price=price,
            bedrooms=bedrooms,
            bathrooms=bathrooms,
            size_sqft=size,
            property_type=ptype,
            amenities=amenities,
            latitude=lat + random.uniform(-0.02, 0.02),
            longitude=lng + random.uniform(-0.02, 0.02),
        )
        db.session.add(prop)
        db.session.flush()
        # attach 3 images
        for j in range(1, 4):
            db.session.add(PropertyImage(property_id=prop.id, url=picsum(f"{i}-{j}")))
    db.session.commit()

if __name__ == '__main__':
    bootstrap()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=True)
