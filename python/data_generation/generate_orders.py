import pandas as pd
import random
import os
from faker import Faker

# ============================================
# NovaCart AI - Orders Data Generator
# ============================================

# Reproducible data
random.seed(42)
Faker.seed(42)

fake = Faker("en_IN")


def generate_orders(num_orders=100000):

    # --------------------------------------------
    # Payment Methods
    # --------------------------------------------
    payment_methods = [
        "UPI",
        "Credit Card",
        "Debit Card",
        "Net Banking",
        "COD"
    ]

    # --------------------------------------------
    # Payment Status
    # --------------------------------------------
    payment_statuses = [
        "Paid",
        "Pending",
        "Refunded"
    ]

    # --------------------------------------------
    # Order Status
    # --------------------------------------------
    order_statuses = [
        "Delivered",
        "Shipped",
        "Cancelled",
        "Returned"
    ]

    # --------------------------------------------
    # Festival Sales
    # --------------------------------------------
    festivals = [
        "None",
        "Republic Sale",
        "Holi Sale",
        "Independence Sale",
        "Big Billion Days",
        "Diwali Sale",
        "Year End Sale"
    ]

    orders = []

    # ============================================
    # Generate Orders
    # ============================================

    for order_id in range(1, num_orders + 1):

        # Customer reference
        customer_id = random.randint(1, 1000)

        # Order date
        order_date = fake.date_between(
            start_date="-2y",
            end_date="today"
        )

        # Payment method
        payment_method = random.choices(
            payment_methods,
            weights=[45, 25, 15, 8, 7],
            k=1
        )[0]

        # Payment status
        payment_status = random.choices(
            payment_statuses,
            weights=[85, 10, 5],
            k=1
        )[0]

        # Order status
        order_status = random.choices(
            order_statuses,
            weights=[88, 5, 3, 4],
            k=1
        )[0]

        # ----------------------------------------
        # Order Amount
        # ----------------------------------------

        order_amount = round(
            random.uniform(500, 25000),
            2
        )

        # Discount percentage
        discount_percentage = random.choice(
            [0, 5, 10, 15, 20, 25]
        )

        # Discount amount
        discount_amount = round(
            order_amount * discount_percentage / 100,
            2
        )

        # Final amount after discount
        final_amount = round(
            order_amount - discount_amount,
            2
        )

        # ----------------------------------------
        # Delivery Information
        # ----------------------------------------

        delivery_days = random.randint(1, 8)

        # ----------------------------------------
        # Festival Sale
        # ----------------------------------------

        festival_sale = random.choices(
            festivals,
            weights=[65, 5, 5, 5, 7, 8, 5],
            k=1
        )[0]

        # ----------------------------------------
        # Shipping Location
        # ----------------------------------------

        shipping_city = fake.city()
        shipping_state = fake.state()

        # ----------------------------------------
        # Add Order
        # ----------------------------------------

        orders.append({

            "order_id": order_id,

            "customer_id": customer_id,

            "order_date": order_date,

            "payment_method": payment_method,

            "payment_status": payment_status,

            "order_status": order_status,

            "shipping_city": shipping_city,

            "shipping_state": shipping_state,

            "order_amount": order_amount,

            "discount_percentage": discount_percentage,

            "discount_amount": discount_amount,

            "final_amount": final_amount,

            "delivery_days": delivery_days,

            "festival_sale": festival_sale
        })

    # ============================================
    # Convert to DataFrame
    # ============================================

    df = pd.DataFrame(orders)

    # ============================================
    # Create Output Directory
    # ============================================

    output_directory = "data/raw"

    os.makedirs(
        output_directory,
        exist_ok=True
    )

    # ============================================
    # Save CSV
    # ============================================

    output_file = os.path.join(
        output_directory,
        "orders.csv"
    )

    df.to_csv(
        output_file,
        index=False
    )

    # ============================================
    # Completion Message
    # ============================================

    print("=" * 50)
    print("NovaCart AI - Orders Data Generation")
    print("=" * 50)
    print(f"✅ {num_orders:,} orders generated successfully!")
    print(f"📁 File saved: {output_file}")
    print(f"📊 Total columns: {len(df.columns)}")
    print("=" * 50)


# ============================================
# Run Generator
# ============================================

if __name__ == "__main__":
    generate_orders()