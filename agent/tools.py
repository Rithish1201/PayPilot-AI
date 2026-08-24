"""Tool definitions for the AI agent — Gemini function calling declarations."""

TOOL_DECLARATIONS = [
    {
        "name": "search_products",
        "description": "Search the product catalog by query text, category, and/or price/rating filters. Returns matching products from SQLite.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search keyword (e.g., 'running shoes', 'fitness band', 'socks').",
                },
                "category": {
                    "type": "string",
                    "description": "Category filter (e.g., 'Running Shoes', 'Accessories', 'Fitness').",
                },
                "max_price": {
                    "type": "number",
                    "description": "Maximum budget/price in INR.",
                },
                "min_price": {
                    "type": "number",
                    "description": "Minimum price in INR.",
                },
                "min_rating": {
                    "type": "number",
                    "description": "Minimum customer rating (e.g. 4.0).",
                },
                "in_stock_only": {
                    "type": "boolean",
                    "description": "If true, only return items with available inventory.",
                },
            },
            "required": [],
        },
    },
    {
        "name": "get_product",
        "description": "Get complete details for a specific product by its integer ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {
                    "type": "integer",
                    "description": "The unique product ID.",
                },
            },
            "required": ["product_id"],
        },
    },
    {
        "name": "compare_products",
        "description": "Generate a structured side-by-side comparison of 2 or more products (price, rating, pros, suitability).",
        "parameters": {
            "type": "object",
            "properties": {
                "product_ids": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "List of 2 or more product IDs to compare.",
                },
            },
            "required": ["product_ids"],
        },
    },
    {
        "name": "recommend_products",
        "description": "Score and rank candidate products with explainable score breakdowns based on customer constraints.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_ids": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "List of product IDs to score.",
                },
                "customer_request": {
                    "type": "string",
                    "description": "The customer's prompt/constraints for score calculation.",
                },
            },
            "required": ["product_ids"],
        },
    },
    {
        "name": "get_cross_sell_recommendations",
        "description": "Find relevant complementary accessories/products that pair with items currently in discussion or cart.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_ids": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "Product IDs to find complementary cross-sells for.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum suggestions to return (default 3).",
                },
            },
            "required": ["product_ids"],
        },
    },
    {
        "name": "get_cart",
        "description": "View current shopping cart items, quantities, and subtotal.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "add_to_cart",
        "description": "Add a product to the cart with server-side price lock and attribution tracking.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {
                    "type": "integer",
                    "description": "Product ID to add.",
                },
                "quantity": {
                    "type": "integer",
                    "description": "Quantity to add (default 1).",
                },
                "attribution": {
                    "type": "string",
                    "description": "Attribution source: 'AI_RECOMMENDED', 'AI_CROSS_SELL', or 'DIRECT'.",
                },
            },
            "required": ["product_id"],
        },
    },
    {
        "name": "remove_from_cart",
        "description": "Remove an item from the shopping cart.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {
                    "type": "integer",
                    "description": "Product ID to remove.",
                },
            },
            "required": ["product_id"],
        },
    },
    {
        "name": "update_cart_quantity",
        "description": "Update item quantity in cart.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {
                    "type": "integer",
                    "description": "Product ID to update.",
                },
                "quantity": {
                    "type": "integer",
                    "description": "New target quantity.",
                },
            },
            "required": ["product_id", "quantity"],
        },
    },
    {
        "name": "calculate_cart_total",
        "description": "Get authoritative server-calculated cart total and itemized breakdown.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "check_inventory",
        "description": "Check real-time stock availability for a product.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {
                    "type": "integer",
                    "description": "Product ID to inspect stock for.",
                },
            },
            "required": ["product_id"],
        },
    },
    {
        "name": "prepare_checkout",
        "description": "Summarize cart and prepare checkout confirmation.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "create_payment_order",
        "description": "Trigger Payment Guard validation and initiate Razorpay Test / Demo order creation. ONLY call after explicit customer confirmation.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "get_payment_status",
        "description": "Check payment order status.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "The internal order ID.",
                },
            },
            "required": ["order_id"],
        },
    },
]
