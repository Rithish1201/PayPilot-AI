"""Recommendation service — deterministic explainable scoring, product comparisons, and cross-sell engine."""

from database.database import get_session
from database.models import Product, Campaign


class RecommendationService:
    """Provides explainable product recommendations, side-by-side comparisons, and smart cross-sells."""

    CROSS_SELL_MAP = {
        "Running Shoes": ["socks", "running", "belt", "cap", "backpack", "reflective", "hydration"],
        "Accessories": ["running", "fitness", "shoes"],
        "Fitness": ["towel", "bottle", "gloves", "band", "resistance-bands"],
    }

    def search_products(
        self,
        query: str = "",
        category: str = "",
        min_price: float = None,
        max_price: float = None,
        min_rating: float = None,
        in_stock_only: bool = False,
        sort_by: str = None,
    ) -> list[dict]:
        """Search products with flexible filtering and sorting."""
        db = get_session()
        try:
            q = db.query(Product).filter(Product.active == True)

            if category:
                q = q.filter(Product.category.ilike(f"%{category}%"))

            if min_price is not None:
                q = q.filter(Product.price >= min_price)

            if max_price is not None:
                q = q.filter(Product.price <= max_price)

            if min_rating is not None:
                q = q.filter(Product.rating >= min_rating)

            if in_stock_only:
                q = q.filter(Product.stock > 0)

            products = q.all()

            # Text query ranking
            if query:
                query_lower = query.lower()
                scored = []
                for p in products:
                    score = 0
                    if query_lower in p.name.lower():
                        score += 15
                    if query_lower in p.description.lower():
                        score += 5
                    if p.tags and query_lower in p.tags.lower():
                        score += 8
                    if query_lower in p.category.lower():
                        score += 10
                    for word in query_lower.split():
                        if len(word) < 3:
                            continue
                        if word in p.name.lower():
                            score += 4
                        if word in p.description.lower():
                            score += 2
                        if p.tags and word in p.tags.lower():
                            score += 3
                        if word in p.category.lower():
                            score += 5
                    if score > 0:
                        scored.append((score, p))

                if not sort_by:
                    scored.sort(key=lambda x: (-x[0], -x[1].rating))
                    return [p.to_dict() for _, p in scored]
                else:
                    products = [p for _, p in scored]

            # Sorting options
            if sort_by == "price_asc":
                products.sort(key=lambda p: p.price)
            elif sort_by == "price_desc":
                products.sort(key=lambda p: -p.price)
            elif sort_by == "rating":
                products.sort(key=lambda p: (-p.rating, -(p.rating_count or 0)))
            elif sort_by == "name":
                products.sort(key=lambda p: p.name.lower())
            else:
                products.sort(key=lambda p: -p.rating)

            return [p.to_dict() for p in products]
        finally:
            db.close()

    def get_product(self, product_id: int) -> dict | None:
        """Get a single product by ID."""
        db = get_session()
        try:
            product = db.get(Product, product_id)
            return product.to_dict() if product else None
        finally:
            db.close()

    def compare_products(self, product_ids: list[int]) -> dict:
        """Provide a structured side-by-side comparison of 2 or more products."""
        if not product_ids:
            return {"error": "No product IDs provided for comparison."}

        db = get_session()
        try:
            products = db.query(Product).filter(Product.id.in_(product_ids), Product.active == True).all()
            if not products:
                return {"error": "Products not found for comparison."}

            items = []
            for p in products:
                best_for = "General Training"
                if "performance" in p.tags.lower() or "speed" in p.tags.lower():
                    best_for = "Competitive Running & Speed"
                elif "budget" in p.tags.lower() or "casual" in p.tags.lower():
                    best_for = "Daily Casual Jogging & Budget"
                elif "trail" in p.tags.lower() or "rugged" in p.tags.lower():
                    best_for = "Off-Road & Trail Running"
                elif "compression" in p.tags.lower():
                    best_for = "Arch Support & Blister Prevention"
                elif "tracker" in p.tags.lower():
                    best_for = "Heart Rate & Activity Tracking"

                items.append({
                    "id": p.id,
                    "name": p.name,
                    "price": p.price,
                    "category": p.category,
                    "rating": p.rating,
                    "rating_count": p.rating_count or 50,
                    "stock": p.stock,
                    "in_stock": p.stock > 0,
                    "tags": [t.strip() for t in p.tags.split(",") if t.strip()] if p.tags else [],
                    "best_for": best_for,
                    "description": p.description,
                })

            # Calculate key differences
            min_price_item = min(items, key=lambda x: x["price"])
            max_rating_item = max(items, key=lambda x: x["rating"])

            summary = (
                f"Comparison of {len(items)} items: {min_price_item['name']} is the most economical choice at ₹{min_price_item['price']}, "
                f"while {max_rating_item['name']} holds the highest customer rating of {max_rating_item['rating']}★."
            )

            return {
                "products": items,
                "count": len(items),
                "summary": summary,
                "lowest_price_product": min_price_item["name"],
                "highest_rated_product": max_rating_item["name"],
            }
        finally:
            db.close()

    def recommend_products(
        self, product_ids: list[int], customer_request: str = ""
    ) -> list[dict]:
        """Score and rank products with deterministic, explainable breakdowns."""
        db = get_session()
        try:
            products = db.query(Product).filter(Product.id.in_(product_ids), Product.active == True).all()
            if not products:
                return []

            request_lower = customer_request.lower() if customer_request else ""

            # Check if user mentioned budget
            import re
            budget_match_re = re.search(r'(?:under|below|less than|max|budget)\s*(?:rs\.?|inr|₹)?\s*(\d+)', request_lower)
            extracted_budget = float(budget_match_re.group(1)) if budget_match_re else None

            scored = []
            for p in products:
                # 1. Budget Fit Score (0 - 100%)
                if extracted_budget:
                    if p.price <= extracted_budget:
                        budget_score = 100.0 - min(40.0, (extracted_budget - p.price) / extracted_budget * 20.0)
                    else:
                        budget_score = max(0.0, 100.0 - ((p.price - extracted_budget) / extracted_budget * 100.0))
                else:
                    budget_score = 90.0

                # 2. Category Match Score (0 - 100%)
                cat_score = 80.0
                if p.category.lower() in request_lower or any(c in request_lower for c in ["shoe", "shoes", "wear", "gear", "fitness", "accessory"]):
                    cat_score = 100.0

                # 3. Preference Match Score (0 - 100%)
                pref_score = 70.0
                matched_features = []
                if request_lower:
                    for word in request_lower.split():
                        if len(word) < 3:
                            continue
                        if word in p.name.lower():
                            pref_score = min(100.0, pref_score + 10.0)
                            matched_features.append(word)
                        if p.tags and word in p.tags.lower():
                            pref_score = min(100.0, pref_score + 8.0)
                            matched_features.append(word)
                        if word in p.description.lower():
                            pref_score = min(100.0, pref_score + 5.0)

                # 4. Rating Score (0 - 100%)
                rating_score = (p.rating / 5.0) * 100.0

                # 5. Availability (0 - 100%)
                avail_score = 100.0 if p.stock > 10 else (75.0 if p.stock > 0 else 0.0)

                # Weighted Composite Recommendation Score (0 - 100)
                # Weights: Category (30%), Budget (25%), Preference (25%), Rating (15%), Stock (5%)
                composite_score = round(
                    (cat_score * 0.30) +
                    (budget_score * 0.25) +
                    (pref_score * 0.25) +
                    (rating_score * 0.15) +
                    (avail_score * 0.05),
                    1
                )

                # Generate explainability rationale
                reasons = []
                if budget_score >= 85:
                    reasons.append(f"Fits budget well at ₹{p.price}")
                if p.rating >= 4.5:
                    reasons.append(f"Top-rated ({p.rating}★)")
                if p.stock > 15:
                    reasons.append("In stock & ready to ship")
                if matched_features:
                    reasons.append(f"Matches desired keywords: {', '.join(set(matched_features))}")

                explanation = " | ".join(reasons) if reasons else "Balanced performance, price, and customer ratings."

                scored.append({
                    **p.to_dict(),
                    "recommendation_score": composite_score,
                    "explanation": explanation,
                    "score_breakdown": {
                        "budget_fit_pct": round(budget_score, 1),
                        "category_match_pct": round(cat_score, 1),
                        "preference_match_pct": round(pref_score, 1),
                        "rating_score_pct": round(rating_score, 1),
                        "availability_pct": round(avail_score, 1),
                    },
                })

            scored.sort(key=lambda x: -x["recommendation_score"])
            return scored
        finally:
            db.close()

    def get_cross_sell_products(
        self, product_ids: list[int], limit: int = 3
    ) -> list[dict]:
        """Find complementary products for cross-sell with active campaign enrichment."""
        db = get_session()
        try:
            source_products = db.query(Product).filter(Product.id.in_(product_ids)).all()
            if not source_products:
                return []

            related_tags = set()
            source_categories = set()
            for p in source_products:
                source_categories.add(p.category)
                if p.category in self.CROSS_SELL_MAP:
                    related_tags.update(self.CROSS_SELL_MAP[p.category])
                if p.tags:
                    for tag in p.tags.split(","):
                        related_tags.add(tag.strip().lower())

            # Check for active merchant campaigns for cross-selling
            active_campaigns = db.query(Campaign).filter(Campaign.status == "ACTIVE").all()
            campaign_boost_ids = {c.suggested_product_id for c in active_campaigns if c.suggested_product_id}

            candidates = (
                db.query(Product)
                .filter(
                    Product.active == True,
                    Product.stock > 0,
                    ~Product.id.in_(product_ids),
                )
                .all()
            )

            scored = []
            for p in candidates:
                score = 0.0
                product_tags = set(t.strip().lower() for t in p.tags.split(",")) if p.tags else set()

                # Tag overlap
                overlap = product_tags & related_tags
                score += len(overlap) * 6.0

                # Cross-category bonus
                if p.category not in source_categories:
                    score += 5.0

                # Rating bonus
                score += p.rating * 3.0

                # Active campaign boost
                if p.id in campaign_boost_ids:
                    score += 10.0

                if score > 0:
                    rationale = f"Pairs naturally with your {list(source_categories)[0]} selection"
                    if "socks" in product_tags:
                        rationale = "Provides essential arch support and moisture-wicking protection for your shoes"
                    elif "bottle" in product_tags:
                        rationale = "Keeps you hydrated during training and workouts"
                    elif "belt" in product_tags:
                        rationale = "Bounce-free storage for keys, phone, and gels during runs"

                    scored.append((score, {
                        **p.to_dict(),
                        "cross_sell_score": round(score, 1),
                        "pairing_rationale": rationale,
                        "campaign_active": p.id in campaign_boost_ids,
                    }))

            scored.sort(key=lambda x: -x[0])
            return [item for _, item in scored[:limit]]
        finally:
            db.close()
