from faker import Faker
import pandas as pd
import random
import os

# Set random seed for reproducible data
random.seed(42)

fake = Faker("en_IN")
Faker.seed(42)


def generate_customers(num_customers=1000):

    customers = []

    # Customer Segments with Business Distribution
    segments = ["Regular", "Silver", "Gold", "Platinum"]
    segment_weights = [60, 25, 10, 5]

    for customer_id in range(1, num_customers + 1):

        # Assign customer segment based on probability
        segment = random.choices(
            segments,
            weights=segment_weights,
            k=1
        )[0]

        customers.append({

            "customer_id": customer_id,

            "first_name": fake.first_name(),

            "last_name": fake.last_name(),

            "email": fake.unique.email(),

            "phone": fake.phone_number(),

            "gender": random.choice([
                "Male",
                "Female",
                "Other"
            ]),

            "city": fake.city(),

            "state": fake.state(),

            "country": "India",

            "customer_segment": segment,

            "registration_date": fake.date_between(
                start_date="-3y",
                end_date="-30d"
            ),

            "customer_status": random.choices(
                ["Active", "Inactive"],
                weights=[92, 8],
                k=1
            )[0],

            "loyalty_points": random.randint(0, 5000)

        })

    df = pd.DataFrame(customers)

    # Create folder if it doesn't exist
    os.makedirs("../../data/raw", exist_ok=True)

    # Save CSV
    df.to_csv("../../data/raw/customers.csv", index=False)

    print(f"✅ {num_customers} customers generated successfully!")