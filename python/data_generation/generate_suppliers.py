import pandas as pd
import os
import random

def generate_suppliers():

    supplier_names = [
        "Tata Electronics",
        "Reliance Retail Supply",
        "Boat Lifestyle",
        "Samsung India",
        "LG Electronics",
        "Prestige Kitchen",
        "Himalaya Wellness",
        "Bajaj Electricals",
        "Godrej Appliances",
        "Havells India",
        "Patanjali Ayurveda",
        "Dell Technologies",
        "HP India",
        "Lenovo India",
        "Sony India",
        "Wildcraft",
        "Puma India",
        "Adidas India",
        "Nike India",
        "Milton Homeware"
    ]

    cities = [
        "Delhi",
        "Mumbai",
        "Bengaluru",
        "Hyderabad",
        "Pune",
        "Chennai",
        "Ahmedabad",
        "Kolkata"
    ]

    suppliers = []

    for supplier_id, name in enumerate(supplier_names, start=1):

        suppliers.append({

            "supplier_id": supplier_id,
            "supplier_name": name,
            "contact_person": f"Manager {supplier_id}",
            "email": f"supplier{supplier_id}@novacart.com",
            "phone": f"98{random.randint(10000000,99999999)}",
            "city": random.choice(cities),
            "country": "India"

        })

    df = pd.DataFrame(suppliers)

    os.makedirs("../../data/raw", exist_ok=True)

    df.to_csv("../../data/raw/suppliers.csv", index=False)

    print("Suppliers generated successfully!")