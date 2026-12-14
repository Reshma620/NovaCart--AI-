import pandas as pd
import random
import os

# ============================================
# NovaCart AI - Returns Data Generator
# ============================================

random.seed(42)


def generate_returns():

    print("=" * 55)
    print("NovaCart AI - Returns Data Generation")
    print("=" * 55)

    orders_file = "data/raw/orders.csv"
    output_file = "data/raw/returns.csv"

    # Check orders file
    if not os.path.exists(orders_file):
        print("❌ orders.csv not found!")
        return

    # Load orders
    print("📥 Loading orders...")
    orders_df = pd.read_csv(orders_file)

    print(f"✅ Orders loaded: {len(orders_df):,}")

    # --------------------------------------------
    # Select orders eligible for return
    # --------------------------------------------

    eligible_orders = orders_df[
        orders_df["order_status"].isin(
            ["Delivered", "Returned"]
        )
    ].copy()

    # Around 8% of eligible orders are returned
    return_count = int(len(eligible_orders) * 0.08)

    returned_orders = eligible_orders.sample(
        n=return_count,
        random_state=42
    )

    # --------------------------------------------
    # Return Reasons
    # --------------------------------------------

    return_reasons = [
        "Damaged Product",
        "Wrong Product",
        "Product Not as Expected",
        "Size/Fit Issue",
        "Quality Issue",
        "Late Delivery",
        "Changed Mind",
        "Defective Product"
    ]

    return_statuses = [
        "Requested",
        "Approved",
        "Rejected",
        "Completed"
    ]

    refund_methods = [
        "Original Payment Method",
        "Bank Transfer",
        "UPI",
        "Store Credit"
    ]

    returns = []

    for return_id, (_, order) in enumerate(
        returned_orders.iterrows(),
        start=1
    ):

        order_id = int(order["order_id"])

        order_amount = float(
            order["final_amount"]
        )

        # Refund amount between 70% and 100%
        refund_percentage = random.uniform(
            0.70,
            1.00
        )

        refund_amount = round(
            order_amount * refund_percentage,
            2
        )

        return_reason = random.choice(
            return_reasons
        )

        return_status = random.choices(
            return_statuses,
            weights=[15, 20, 5, 60],
            k=1
        )[0]

        refund_method = random.choice(
            refund_methods
        )

        return_date = pd.to_datetime(
            order["order_date"]
        ) + pd.Timedelta(
            days=random.randint(3, 30)
        )

        returns.append({

            "return_id": return_id,

            "order_id": order_id,

            "return_date": return_date.date(),

            "return_reason": return_reason,

            "return_status": return_status,

            "refund_amount": refund_amount,

            "refund_method": refund_method
        })

    # --------------------------------------------
    # Create DataFrame
    # --------------------------------------------

    df = pd.DataFrame(returns)

    # --------------------------------------------
    # Create output directory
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
    print("Returns Generation Completed!")
    print("=" * 55)

    print(
        f"✅ Total returns: {len(df):,}"
    )

    print(
        f"🔗 Unique orders: "
        f"{df['order_id'].nunique():,}"
    )

    print(
        f"💰 Total refund amount: "
        f"₹{df['refund_amount'].sum():,.2f}"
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
    generate_returns()
