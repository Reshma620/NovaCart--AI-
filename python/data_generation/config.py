"""
NovaCart AI
Business Configuration
Author: Reshma Kumari
"""

# ============================================
# Customer Segments
# ============================================

CUSTOMER_SEGMENTS = {
    "Regular": {
        "percentage": 60,
        "orders_per_year": (1, 3)
    },
    "Silver": {
        "percentage": 25,
        "orders_per_year": (4, 8)
    },
    "Gold": {
        "percentage": 10,
        "orders_per_year": (9, 15)
    },
    "Platinum": {
        "percentage": 5,
        "orders_per_year": (20, 35)
    }
}

# ============================================
# Payment Methods
# ============================================

PAYMENT_METHODS = {
    "UPI": 45,
    "Credit Card": 25,
    "Debit Card": 15,
    "Net Banking": 8,
    "Cash on Delivery": 7
}

# ============================================
# Order Status
# ============================================

ORDER_STATUS = {
    "Delivered": 75,
    "Shipped": 15,
    "Cancelled": 5,
    "Returned": 5
}

# ============================================
# Payment Status
# ============================================

PAYMENT_STATUS = {
    "Paid": 90,
    "Pending": 7,
    "Refunded": 3
}

# ============================================
# Festival Sales Multipliers
# ============================================

FESTIVAL_MULTIPLIER = {

    "January": 1.3,

    "March": 1.4,

    "August": 1.5,

    "October": 3.5,

    "November": 4.0,

    "December": 2.0

}
# ============================================
# Product Category Return Rate
# ============================================

RETURN_RATE = {

    "Electronics": 0.12,

    "Fashion": 0.18,

    "Books": 0.02,

    "Beauty": 0.06,

    "Home & Kitchen": 0.05,

    "Sports": 0.04,

    "Groceries": 0.01,

    "Furniture": 0.08,

    "Automotive": 0.07

}
# ============================================
# Delivery Days
# ============================================

DELIVERY_DAYS = {

    "Metro": (1,3),

    "Tier2": (3,5),

    "Remote": (6,10)

}
# ============================================
# Cities
# ============================================

METRO_CITIES = [

    "Delhi",

    "Mumbai",

    "Bengaluru",

    "Hyderabad",

    "Chennai"

]

TIER2_CITIES = [

    "Lucknow",

    "Indore",

    "Jaipur",

    "Patna",

    "Bhopal",

    "Nagpur"

]
