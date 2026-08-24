"""Seed the database with realistic demo products."""

from database.database import get_session, init_db
from database.models import Product


SEED_PRODUCTS = [
    {
        "name": "Sprint Pro Running Shoes",
        "description": "High-performance running shoes with responsive cushioning and breathable mesh upper. Ideal for daily training and 5K to half-marathon distances.",
        "category": "Running Shoes",
        "price": 2799.0,
        "stock": 25,
        "tags": "running,shoes,performance,cushioning,breathable",
        "rating": 4.6,
        "image_url": "",
        "active": True,
    },
    {
        "name": "AeroRun Performance Shoes",
        "description": "Premium lightweight running shoes with carbon-plate technology for maximum energy return. Built for competitive runners seeking speed.",
        "category": "Running Shoes",
        "price": 3499.0,
        "stock": 15,
        "tags": "running,shoes,premium,carbon-plate,speed,lightweight",
        "rating": 4.8,
        "image_url": "",
        "active": True,
    },
    {
        "name": "FlexRun Lightweight Shoes",
        "description": "Budget-friendly running shoes with flexible sole and soft knit upper. Great for casual jogging and everyday wear.",
        "category": "Running Shoes",
        "price": 2299.0,
        "stock": 40,
        "tags": "running,shoes,budget,flexible,casual,lightweight",
        "rating": 4.3,
        "image_url": "",
        "active": True,
    },
    {
        "name": "TrailBlaze Off-Road Shoes",
        "description": "Rugged trail running shoes with aggressive grip and reinforced toe cap. Designed for off-road adventures and muddy terrain.",
        "category": "Running Shoes",
        "price": 3199.0,
        "stock": 18,
        "tags": "running,shoes,trail,off-road,grip,rugged",
        "rating": 4.5,
        "image_url": "",
        "active": True,
    },
    {
        "name": "Performance Running Socks",
        "description": "Moisture-wicking compression socks with arch support and blister prevention padding. Essential companion for any running shoe.",
        "category": "Accessories",
        "price": 499.0,
        "stock": 100,
        "tags": "socks,running,compression,moisture-wicking,accessories",
        "rating": 4.4,
        "image_url": "",
        "active": True,
    },
    {
        "name": "HydroFlask Sports Bottle",
        "description": "Insulated 750ml sports water bottle with leak-proof cap and easy-grip design. Keeps drinks cold for 24 hours.",
        "category": "Accessories",
        "price": 399.0,
        "stock": 60,
        "tags": "bottle,hydration,sports,insulated,accessories",
        "rating": 4.2,
        "image_url": "",
        "active": True,
    },
    {
        "name": "Running Belt Pro",
        "description": "Adjustable running belt with expandable pocket for phone, keys, and energy gels. Bounce-free design for distraction-free runs.",
        "category": "Accessories",
        "price": 699.0,
        "stock": 35,
        "tags": "belt,running,storage,phone,accessories",
        "rating": 4.3,
        "image_url": "",
        "active": True,
    },
    {
        "name": "GripMax Training Gloves",
        "description": "Durable gym training gloves with padded palms and breathable back. Perfect for weightlifting and cross-training.",
        "category": "Fitness",
        "price": 599.0,
        "stock": 45,
        "tags": "gloves,training,gym,fitness,weightlifting",
        "rating": 4.1,
        "image_url": "",
        "active": True,
    },
    {
        "name": "PulseBand Fitness Tracker",
        "description": "Lightweight fitness band with heart rate monitoring, step counting, and sleep tracking. 7-day battery life with water resistance.",
        "category": "Fitness",
        "price": 999.0,
        "stock": 20,
        "tags": "fitness,band,tracker,heart-rate,smart,wearable",
        "rating": 4.5,
        "image_url": "",
        "active": True,
    },
    {
        "name": "QuickDry Gym Towel",
        "description": "Ultra-absorbent microfiber gym towel that dries 3x faster than cotton. Compact and lightweight for your gym bag.",
        "category": "Fitness",
        "price": 299.0,
        "stock": 80,
        "tags": "towel,gym,fitness,microfiber,quick-dry",
        "rating": 4.0,
        "image_url": "",
        "active": True,
    },
    {
        "name": "Recovery Pro Foam Roller",
        "description": "High-density foam roller with textured surface for deep tissue massage. Ideal for post-workout recovery and flexibility training.",
        "category": "Fitness",
        "price": 899.0,
        "stock": 30,
        "tags": "foam-roller,recovery,fitness,massage,flexibility",
        "rating": 4.4,
        "image_url": "",
        "active": True,
    },
    {
        "name": "AeroVent Sports Cap",
        "description": "Breathable sports cap with moisture-wicking sweatband and adjustable strap. UV protection for outdoor training sessions.",
        "category": "Accessories",
        "price": 449.0,
        "stock": 55,
        "tags": "cap,sports,running,sun-protection,accessories",
        "rating": 4.2,
        "image_url": "",
        "active": True,
    },
    {
        "name": "TrailPack Running Backpack",
        "description": "Lightweight 15L running backpack with hydration bladder compartment and reflective strips. Perfect for long-distance trail runs.",
        "category": "Accessories",
        "price": 1299.0,
        "stock": 22,
        "tags": "backpack,running,trail,hydration,storage,accessories",
        "rating": 4.6,
        "image_url": "",
        "active": True,
    },
    {
        "name": "FlexBand Resistance Set",
        "description": "Set of 5 resistance bands with varying tension levels. Portable strength training for home workouts and warm-ups.",
        "category": "Fitness",
        "price": 649.0,
        "stock": 50,
        "tags": "resistance-bands,fitness,strength,home-workout,portable",
        "rating": 4.3,
        "image_url": "",
        "active": True,
    },
    {
        "name": "NightGlow Reflective Vest",
        "description": "High-visibility reflective running vest for safe night and early-morning runs. Adjustable fit with 360-degree reflectivity.",
        "category": "Accessories",
        "price": 549.0,
        "stock": 40,
        "tags": "vest,reflective,running,safety,night,accessories",
        "rating": 4.1,
        "image_url": "",
        "active": True,
    },
]


def seed_database():
    """Seed the database with demo products and initial campaign if empty."""
    init_db()
    session = get_session()
    try:
        existing = session.query(Product).count()
        if existing == 0:
            for product_data in SEED_PRODUCTS:
                data = dict(product_data)
                data.setdefault("rating_count", 45 + (int(data.get("price", 500)) % 73))
                product = Product(**data)
                session.add(product)
            session.commit()
            print(f"Seeded {len(SEED_PRODUCTS)} products into the database.")

        # Seed initial draft campaign if none exists
        from database.models import Campaign
        campaign_count = session.query(Campaign).count()
        if campaign_count == 0:
            demo_campaign = Campaign(
                name="Running Accessories Boost",
                goal="Increase accessory attachment rate with running shoes",
                target_category="Running Shoes",
                offer_type="CROSS_SELL_BUNDLE",
                discount_pct=10.0,
                suggested_product_id=5,  # Performance Running Socks
                reasoning="Socks pair naturally with high-intent running shoe purchases. Attaching socks adds ₹449+ in incremental basket size.",
                status="DRAFT",
            )
            session.add(demo_campaign)
            session.commit()
            print("Seeded initial draft campaign.")
    except Exception as e:
        session.rollback()
        print(f"Error seeding database: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed_database()
