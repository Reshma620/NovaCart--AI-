import pandas as pd
import random
import os

# ============================================
# NovaCart AI - Order Items Data Generator
# ============================================

# Reproducible data
random.seed(42)


def generate_order_items():

    print("=" * 55)
    print("NovaCart AI - Order Items Data Generation")
    print("=" * 55)

    # ============================================
    # File Paths
    # ============================================

    orders_file = "data/raw/orders.csv"
    products_file = "data/raw/products.csv"
    output_file = "data/raw/order_items.csv"

    # ============================================
    # Check Required Files
    # ============================================

    if not os.path.exists(orders_file):
        print("❌ orders.csv not found!")
        print(f"Expected location: {orders_file}")
        return

    if not os.path.exists(products_file):
        print("❌ products.csv not found!")
        print(f"Expected location: {products_file}")
        return

    # ============================================
    # Load Orders and Products
    # ============================================

    print("📥 Loading orders...")
    orders_df = pd.read_csv(orders_file)

    print("📥 Loading products...")
    products_df = pd.read_csv(products_file)

    print(f"✅ Orders loaded: {len(orders_df):,}")
    print(f"✅ Products loaded: {len(products_df):,}")

    # ============================================
    # Prepare Product Data
    # ============================================

    product_data = products_df[
        [
            "product_id",
            "selling_price"
        ]
    ].copy()

    product_data["selling_price"] = pd.to_numeric(
        product_data["selling_price"],
        errors="coerce"
    )

    product_data = product_data.dropna(
        subset=["selling_price"]
    )

    # Convert products to list for faster random selection
    products = product_data.to_dict("records")

    # ============================================
    # Generate Order Items
    # ============================================

    order_items = []

    order_item_id = 1

    total_orders = len(orders_df)

    for index, order in orders_df.iterrows():

        order_id = int(order["order_id"])

        # Each order contains 1-4 products
        number_of_products = random.randint(1, 4)

        # Select unique products for this order
        selected_products = random.sample(
            products,
            number_of_products
        )

        for product in selected_products:

            product_id = int(product["product_id"])

            unit_price = round(
                float(product["selling_price"]),
                2
            )

            # Quantity purchased
            quantity = random.randint(1, 4)

            # Discount
            discount_percentage = random.choice(
                [0, 5, 10, 15, 20]
            )

            # Gross amount
            gross_amount = round(
                unit_price * quantity,
                2
            )

            # Discount amount
            discount_amount = round(
                gross_amount
                * discount_percentage
                / 100,
                2
            )

            # Final item amount
            total_amount = round(
                gross_amount - discount_amount,
                2
            )

            order_items.append({

                "order_item_id": order_item_id,

                "order_id": order_id,

                "product_id": product_id,

                "quantity": quantity,

                "unit_price": unit_price,

                "discount_percentage": discount_percentage,

                "discount_amount": discount_amount,

                "total_amount": total_amount
            })

            order_item_id += 1

        # Progress indicator
        if (index + 1) % 10000 == 0:
            print(
                f"Processed {index + 1:,} / "
                f"{total_orders:,} orders..."
            )

    # ============================================
    # Create DataFrame
    # ============================================

    df = pd.DataFrame(order_items)

    # ============================================
    # Create Output Directory
    # ============================================

    os.makedirs(
        "data/raw",
        exist_ok=True
    )

    # ============================================
    # Save CSV
    # ============================================

    df.to_csv(
        output_file,
        index=False
    )

    # ============================================
    # Summary
    # ============================================

    print("=" * 55)
    print("Order Items Generation Completed!")
    print("=" * 55)

    print(
        f"✅ Total order items: {len(df):,}"
    )

    print(
        f"📦 Unique orders: "
        f"{df['order_id'].nunique():,}"
    )

    print(
        f"🛍️ Unique products: "
        f"{df['product_id'].nunique():,}"
    )

    print(
        f"📁 File saved: {output_file}"
    )

    print(
        f"📊 Total columns: {len(df.columns)}"
    )

    print("=" * 55)


# ============================================
# Run Generator
# ============================================

if __name__ == "__main__":
    generate_order_items()
