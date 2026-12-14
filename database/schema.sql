-- ============================================
-- NovaCart AI Database Schema
-- Version : 1.0
-- Author  : Reshma Kumari
-- ============================================

CREATE DATABASE IF NOT EXISTS NovaCart_AI;

USE NovaCart_AI;


-- ============================================
-- 1. Categories
-- ============================================

CREATE TABLE categories (
    category_id INT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL,
    description VARCHAR(255)
);


-- ============================================
-- 2. Suppliers
-- ============================================

CREATE TABLE suppliers (
    supplier_id INT PRIMARY KEY,
    supplier_name VARCHAR(150) NOT NULL,
    contact_person VARCHAR(100),
    email VARCHAR(150),
    phone VARCHAR(20),
    city VARCHAR(100),
    state VARCHAR(100),
    country VARCHAR(50)
);


-- ============================================
-- 3. Customers
-- ============================================

CREATE TABLE customers (
    customer_id INT PRIMARY KEY,
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    email VARCHAR(150) UNIQUE,
    phone VARCHAR(20),
    gender VARCHAR(20),
    city VARCHAR(100),
    state VARCHAR(100),
    country VARCHAR(50),
    customer_segment VARCHAR(30),
    registration_date DATE,
    customer_status VARCHAR(20),
    loyalty_points INT
);


-- ============================================
-- 4. Products
-- ============================================

CREATE TABLE products (
    product_id INT PRIMARY KEY,
    category_id INT NOT NULL,
    supplier_id INT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    brand VARCHAR(100),
    cost_price DECIMAL(12,2),
    selling_price DECIMAL(12,2),
    profit_margin DECIMAL(5,2),
    discount_percentage DECIMAL(5,2),
    stock_quantity INT,
    reorder_level INT,
    popularity_score INT,
    rating DECIMAL(3,2),
    warranty_months INT,
    launch_date DATE,
    product_status VARCHAR(30),

    FOREIGN KEY (category_id)
        REFERENCES categories(category_id),

    FOREIGN KEY (supplier_id)
        REFERENCES suppliers(supplier_id)
);


-- ============================================
-- 5. Orders
-- ============================================

CREATE TABLE orders (
    order_id INT PRIMARY KEY,
    customer_id INT NOT NULL,
    order_date DATE,
    payment_method VARCHAR(50),
    payment_status VARCHAR(30),
    order_status VARCHAR(30),
    shipping_city VARCHAR(100),
    shipping_state VARCHAR(100),
    order_amount DECIMAL(12,2),
    discount_percentage DECIMAL(5,2),
    discount_amount DECIMAL(12,2),
    final_amount DECIMAL(12,2),
    delivery_days INT,
    festival_sale VARCHAR(100),

    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);


-- ============================================
-- 6. Order Items
-- ============================================

CREATE TABLE order_items (
    order_item_id INT PRIMARY KEY,
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT,
    unit_price DECIMAL(12,2),
    discount_percentage DECIMAL(5,2),
    discount_amount DECIMAL(12,2),
    total_amount DECIMAL(12,2),

    FOREIGN KEY (order_id)
        REFERENCES orders(order_id),

    FOREIGN KEY (product_id)
        REFERENCES products(product_id)
);


-- ============================================
-- 7. Payments
-- ============================================

CREATE TABLE payments (
    payment_id INT PRIMARY KEY,
    order_id INT NOT NULL,
    transaction_id VARCHAR(100) UNIQUE,
    payment_method VARCHAR(50),
    payment_status VARCHAR(30),
    payment_amount DECIMAL(12,2),

    FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
);


-- ============================================
-- 8. Shipments
-- ============================================

CREATE TABLE shipments (
    shipment_id INT PRIMARY KEY,
    order_id INT NOT NULL,
    carrier VARCHAR(100),
    delivery_type VARCHAR(50),
    shipment_status VARCHAR(50),
    estimated_delivery_date DATE,
    actual_delivery_date DATE,
    delivery_days INT,
    shipping_cost DECIMAL(10,2),

    FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
);


-- ============================================
-- 9. Returns
-- ============================================

CREATE TABLE returns (
    return_id INT PRIMARY KEY,
    order_id INT NOT NULL,
    return_date DATE,
    return_reason VARCHAR(150),
    return_status VARCHAR(50),
    refund_amount DECIMAL(12,2),
    refund_method VARCHAR(100),

    FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
);


-- ============================================
-- 10. Reviews
-- ============================================

CREATE TABLE reviews (
    review_id INT PRIMARY KEY,
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    customer_id INT NOT NULL,
    rating INT,
    review_text TEXT,
    review_date DATE,
    verified_purchase BOOLEAN,

    FOREIGN KEY (order_id)
        REFERENCES orders(order_id),

    FOREIGN KEY (product_id)
        REFERENCES products(product_id),

    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);


-- ============================================
-- Schema Completed
-- ============================================

SELECT 'NovaCart AI database schema created successfully!'
AS message;