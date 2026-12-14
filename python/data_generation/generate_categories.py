import pandas as pd
import os

def generate_categories():

    categories = [
        "Electronics",
        "Fashion",
        "Home & Kitchen",
        "Beauty",
        "Sports",
        "Books",
        "Toys",
        "Groceries",
        "Furniture",
        "Automotive",
        "Jewelry",
        "Pet Supplies",
        "Health",
        "Office Supplies",
        "Baby Products"
    ]

    data = []

    for i, category in enumerate(categories, start=1):
        data.append({
            "category_id": i,
            "category_name": category,
            "description": f"{category} products"
        })

    df = pd.DataFrame(data)

    os.makedirs("../../data/raw", exist_ok=True)
    df.to_csv("../../data/raw/categories.csv", index=False)

    print("Categories generated successfully!")