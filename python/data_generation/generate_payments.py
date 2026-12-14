import pandas as pd
import random
import os

# ============================================
# NovaCart AI - Payments Data Generator
# ============================================

random.seed(42)


def generate_payments():

    print("=" * 55)
    print("NovaCart AI - Payments Data Generation")
    print("=" * 55)

    orders_file = "data/raw/orders.csv"
    output_file = "data/raw/payments.csv"

    # Check orders file
    if not os.path.exists(orders_file):
        print("❌ orders.csv not found!")
        return

    # Load orders
    print("📥 Loading orders...")
    orders_df = pd.read_csv(orders_file)

    print(f"✅ Orders loaded: {len(orders_df):,}")

    payment_methods = [
        "UPI",
        "Credit Card",
        "Debit Card",
        "Net Banking",
        "COD"
    ]

    payment_statuses = [
        "Successful",
        "Pending",
        "Failed",
        "Refunded"
    ]

    payments = []

    for payment_id, (_, order) in enumerate(
        orders_df.iterrows(),
        start=1
    ):

        order_id = int(order["order_id"])

        payment_method = random.choices(
            payment_methods,
            weights=[45, 25, 15, 8, 7],
            k=1
        )[0]

        payment_status = random.choices(
            payment_statuses,
            weights=[88, 5, 4, 3],
            k=1
        )[0]

        payment_amount = round(
            float(order["final_amount"]),
            2
        )

        transaction_id = f"TXN{payment_id:08d}"

        payments.append({
            "payment_id": payment_id,
            "order_id": order_id,
            "transaction_id": transaction_id,
            "payment_method": payment_method,
            "payment_status": payment_status,
            "payment_amount": payment_amount
        })

        if payment_id % 10000 == 0:
            print(
                f"Processed {payment_id:,} / "
                f"{len(orders_df):,} payments..."
            )

    # Create DataFrame
    df = pd.DataFrame(payments)

    # Create directory
    os.makedirs(
        "data/raw",
        exist_ok=True
    )

    # Save CSV
    df.to_csv(
        output_file,
        index=False
    )

    print("=" * 55)
    print("Payments Generation Completed!")
    print("=" * 55)
    print(f"✅ Total payments: {len(df):,}")
    print(f"🔗 Unique orders: {df['order_id'].nunique():,}")
    print(f"📁 File saved: {output_file}")
    print(f"📊 Total columns: {len(df.columns)}")
    print("=" * 55)


if __name__ == "__main__":
    generate_payments()
