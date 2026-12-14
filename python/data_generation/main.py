from generate_customers import generate_customers
from generate_categories import generate_categories
from generate_suppliers import generate_suppliers
from generate_products import generate_products
from generate_orders import generate_orders

def main():

    print("=" * 50)
    print("NovaCart AI Data Generation")
    print("=" * 50)

    generate_categories()
    generate_suppliers()
    generate_products()
    generate_customers()
    generate_orders()

    print("\nData generation completed successfully!")

if __name__ == "__main__":
    main()