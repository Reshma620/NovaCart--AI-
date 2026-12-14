import pandas as pd
import random
import os

# ============================================
# NovaCart AI - Shipments Data Generator
# ============================================

random.seed(42)


def generate_shipments():

    print("=" * 55)
    print("NovaCart AI - Shipments Data Generation")
    print("=" * 55)

    orders_file = "data/raw/orders.csv"
    output_file = "data/raw/shipments.csv"

    # --------------------------------------------
    # Check Orders File
    # --------------------------------------------

    if not os.path.exists(orders_file):
        print("❌ orders.csv not found!")
        return

    # --------------------------------------------
    # Load Orders
    # --------------------------------------------

    print("📥 Loading orders...")

    orders_df = pd.read_csv(orders_file)

    print(f"✅ Orders loaded: {len(orders_df):,}")

    # --------------------------------------------
    # Shipping Data
    # --------------------------------------------

    carriers = [
        "Delhivery",
        "Blue Dart",
        "DTDC",
        "Ecom Express",
        "XpressBees",
        "Ekart"
    ]

    shipment_statuses = [
        "Processing",
        "In Transit",
        "Out for Delivery",
        "Delivered",
        "Delayed",
        "Cancelled"
    ]

    delivery_types = [
        "Standard",
        "Express",
        "Same Day"
    ]

    shipments = []

    # --------------------------------------------
    # Generate Shipments
    # --------------------------------------------

    for shipment_id, (_, order) in enumerate(
        orders_df.iterrows(),
        start=1
    ):

        order_id = int(order["order_id"])

        order_date = pd.to_datetime(
            order["order_date"]
        )

        order_status = order["order_status"]

        # Cancelled orders may not be shipped
        if order_status == "Cancelled":

            shipment_status = "Cancelled"
            delivery_days = 0

        else:

            shipment_status = random.choices(
                shipment_statuses,
                weights=[5, 15, 8, 65, 5, 2],
                k=1
            )[0]

            delivery_days = random.randint(
                1,
                8
            )

        estimated_delivery_date = (
            order_date
            + pd.Timedelta(days=delivery_days)
        )

        actual_delivery_date = None

        if shipment_status == "Delivered":

            actual_delivery_date = (
                estimated_delivery_date
                + pd.Timedelta(
                    days=random.randint(-1, 2)
                )
            ).date()

        # ----------------------------------------
        # Shipment Record
        # ----------------------------------------

        shipments.append({

            "shipment_id": shipment_id,

            "order_id": order_id,

            "carrier": random.choice(
                carriers
            ),

            "delivery_type": random.choice(
                delivery_types
            ),

            "shipment_status": shipment_status,

            "estimated_delivery_date":
                estimated_delivery_date.date(),

            "actual_delivery_date":
                actual_delivery_date,

            "delivery_days": delivery_days,

            "shipping_cost": round(
                random.uniform(
                    40,
                    500
                ),
                2
            )
        })

        if shipment_id % 10000 == 0:

            print(
                f"Processed {shipment_id:,} / "
                f"{len(orders_df):,} shipments..."
            )

    # --------------------------------------------
    # Create DataFrame
    # --------------------------------------------

    df = pd.DataFrame(shipments)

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
    print("Shipments Generation Completed!")
    print("=" * 55)

    print(
        f"✅ Total shipments: {len(df):,}"
    )

    print(
        f"🔗 Unique orders: "
        f"{df['order_id'].nunique():,}"
    )

    print(
        f"🚚 Carriers: "
        f"{df['carrier'].nunique()}"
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
    generate_shipments()
