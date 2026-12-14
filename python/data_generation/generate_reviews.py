import pandas as pd
import random
import os

# ============================================
# NovaCart AI - Reviews Data Generator
# ============================================

random.seed(42)


def generate_reviews():

    print("=" * 55)
    print("NovaCart AI - Reviews Data Generation")
    print("=" * 55)

    orders_file = "data/raw/orders.csv"
    order_items_file = "data/raw/order_items.csv"
    output_file = "data/raw/reviews.csv"

    # --------------------------------------------
    # Check Required Files
    # --------------------------------------------

    if not os.path.exists(orders_file):
        print("❌ orders.csv not found!")
        return

    if not os.path.exists(order_items_file):
        print("❌ order_items.csv not found!")
        return

    # --------------------------------------------
    # Load Data
    # --------------------------------------------

    print("📥 Loading orders...")
    orders_df = pd.read_csv(orders_file)

    print("📥 Loading order items...")
    order_items_df = pd.read_csv(order_items_file)

    print(f"✅ Orders loaded: {len(orders_df):,}")
    print(f"✅ Order items loaded: {len(order_items_df):,}")

    # --------------------------------------------
    # Merge Orders with Order Items
    # --------------------------------------------

    review_data = order_items_df.merge(
        orders_df[
            [
                "order_id",
                "customer_id",
                "order_status",
                "delivery_days"
            ]
        ],
        on="order_id",
        how="inner"
    )

    # Only delivered/returned orders can realistically
    # receive reviews
    review_data = review_data[
        review_data["order_status"].isin(
            ["Delivered", "Returned"]
        )
    ].copy()

    # Around 60% of eligible order items receive reviews
    review_count = int(len(review_data) * 0.60)

    review_data = review_data.sample(
        n=review_count,
        random_state=42
    )

    # --------------------------------------------
    # Review Text
    # --------------------------------------------

    positive_reviews = [
        "Excellent product and good quality",
        "Very happy with the purchase",
        "Product works perfectly",
        "Good value for money",
        "Quality is better than expected",
        "Fast delivery and good product",
        "Highly satisfied with the purchase",
        "Would recommend this product"
    ]

    neutral_reviews = [
        "Product is okay",
        "Average experience",
        "Product is decent",
        "Expected a little more",
        "Quality is satisfactory"
    ]

    negative_reviews = [
        "Product quality was disappointing",
        "Not satisfied with the purchase",
        "Product did not meet expectations",
        "Poor quality",
        "Would not recommend this product",
        "Received the product late"
    ]

    reviews = []

    # --------------------------------------------
    # Generate Reviews
    # --------------------------------------------

    for review_id, (_, row) in enumerate(
        review_data.iterrows(),
        start=1
    ):

        delivery_days = int(
            row["delivery_days"]
        )

        # Rating distribution
        rating = random.choices(
            [1, 2, 3, 4, 5],
            weights=[3, 5, 12, 30, 50],
            k=1
        )[0]

        # Select review text based on rating
        if rating >= 4:

            review_text = random.choice(
                positive_reviews
            )

        elif rating == 3:

            review_text = random.choice(
                neutral_reviews
            )

        else:

            review_text = random.choice(
                negative_reviews
            )

        # Delivery experience
        if delivery_days > 6 and rating >= 4:
            rating = max(1, rating - 1)

        reviews.append({

            "review_id": review_id,

            "order_id": int(
                row["order_id"]
            ),

            "product_id": int(
                row["product_id"]
            ),

            "customer_id": int(
                row["customer_id"]
            ),

            "rating": rating,

            "review_text": review_text,

            "review_date": pd.Timestamp.today().date(),

            "verified_purchase": True
        })

        if review_id % 10000 == 0:

            print(
                f"Generated {review_id:,} / "
                f"{review_count:,} reviews..."
            )

    # --------------------------------------------
    # Create DataFrame
    # --------------------------------------------

    df = pd.DataFrame(reviews)

    # --------------------------------------------
    # Create Directory
    # --------------------------------------------

    os.makedirs(
        "data/raw",
        exist_ok=True
    )

    # --------------------------------------------
    # Save CSV
    # --------------------------------------------

    df.to_csv(
        output_file,
        index=False
    )

    # --------------------------------------------
    # Summary
    # --------------------------------------------

    print("=" * 55)
    print("Reviews Generation Completed!")
    print("=" * 55)

    print(
        f"✅ Total reviews: {len(df):,}"
    )

    print(
        f"👥 Unique customers: "
        f"{df['customer_id'].nunique():,}"
    )

    print(
        f"🛍️ Unique products: "
        f"{df['product_id'].nunique():,}"
    )

    print(
        f"⭐ Average rating: "
        f"{df['rating'].mean():.2f}"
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
    generate_reviews()
