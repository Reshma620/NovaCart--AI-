import pandas as pd
import random
import os
from faker import Faker

random.seed(42)

fake = Faker("en_IN")
Faker.seed(42)


def generate_products(num_products=5000):

    brands = [
        "Samsung", "Apple", "Boat", "Sony", "LG",
        "Dell", "HP", "Lenovo", "Nike", "Adidas",
        "Puma", "Prestige", "Milton", "Himalaya",
        "Mamaearth", "Godrej", "Bajaj",
        "Philips", "Wildcraft", "Titan"
    ]

    products = []

    for product_id in range(1, num_products + 1):

        category_id = random.randint(1, 15)

        supplier_id = random.randint(1, 20)

        cost_price = random.randint(100, 5000)

        margin = random.uniform(15, 60)

        selling_price = round(
            cost_price * (1 + margin / 100),
            2
        )

        stock_quantity = random.randint(20, 500)

        popularity_score = random.randint(1, 100)

        rating = round(random.uniform(3.5, 5.0), 1)

        discount_percentage = random.choice(
            [0, 5, 10, 15, 20, 25, 30]
        )

        reorder_level = random.randint(15, 80)

        warranty_months = random.choice(
            [0, 6, 12, 24]
        )

        product_status = random.choices(
            ["Active", "Discontinued"],
            weights=[95, 5],
            k=1
        )[0]

        products.append({

            "product_id": product_id,

            "category_id": category_id,

            "supplier_id": supplier_id,

            "product_name": fake.word().title() + " " + fake.word().title(),

            "brand": random.choice(brands),

            "cost_price": cost_price,

            "selling_price": selling_price,

            "profit_margin": round(margin, 2),

            "discount_percentage": discount_percentage,

            "stock_quantity": stock_quantity,

            "reorder_level": reorder_level,

            "popularity_score": popularity_score,

            "rating": rating,

            "warranty_months": warranty_months,

            "launch_date": fake.date_between(
                start_date="-3y",
                end_date="today"
            ),

            "product_status": product_status

        })

    df = pd.DataFrame(products)

    os.makedirs("../../data/raw", exist_ok=True)

    df.to_csv("../../data/raw/products.csv", index=False)

    print(f"✅ {num_products} products generated successfully!")