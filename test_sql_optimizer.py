import sqlite3
import random
import time
from datetime import datetime, timedelta
from sql_optimizer import SQLOptimizer

def create_test_database():
    """Create a test database with performance issues to demonstrate optimization"""
    db_path = "performance_test.db"
    
    # Remove existing database
    import os
    if os.path.exists(db_path):
        os.remove(db_path)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create users table (no indexes on purpose for testing)
    cursor.execute("""
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            username TEXT NOT NULL,
            email TEXT NOT NULL,
            first_name TEXT,
            last_name TEXT,
            age INTEGER,
            city TEXT,
            registration_date DATE,
            last_login TIMESTAMP,
            is_active BOOLEAN DEFAULT 1
        )
    """)
    
    # Create orders table
    cursor.execute("""
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            user_id INTEGER,
            product_name TEXT,
            quantity INTEGER,
            unit_price REAL,
            total_amount REAL,
            order_date DATE,
            status TEXT,
            shipping_address TEXT
        )
    """)
    
    # Create products table
    cursor.execute("""
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT,
            price REAL,
            cost REAL,
            stock_quantity INTEGER,
            supplier_id INTEGER,
            created_date DATE
        )
    """)
    
    # Create reviews table
    cursor.execute("""
        CREATE TABLE reviews (
            id INTEGER PRIMARY KEY,
            user_id INTEGER,
            product_id INTEGER,
            rating INTEGER,
            comment TEXT,
            review_date DATE,
            helpful_count INTEGER DEFAULT 0
        )
    """)
    
    # Insert sample data
    print("Inserting sample data...")
    
    # Insert users (10,000 records)
    cities = ['New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix', 'Philadelphia', 
              'San Antonio', 'San Diego', 'Dallas', 'San Jose']
    users_data = []
    
    for i in range(10000):
        username = f'user_{i+1:05d}'
        email = f'{username}@email.com'
        first_name = random.choice(['John', 'Jane', 'Bob', 'Alice', 'Charlie', 'Diana', 
                                   'Eva', 'Frank', 'Grace', 'Henry'])
        last_name = random.choice(['Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 
                                  'Garcia', 'Miller', 'Davis', 'Rodriguez', 'Martinez'])
        age = random.randint(18, 80)
        city = random.choice(cities)
        reg_date = (datetime.now() - timedelta(days=random.randint(1, 1000))).date()
        last_login = datetime.now() - timedelta(hours=random.randint(1, 8760))
        is_active = random.choice([0, 1])
        
        users_data.append((i+1, username, email, first_name, last_name, age, city, 
                          reg_date, last_login, is_active))
    
    cursor.executemany("""
        INSERT INTO users (id, username, email, first_name, last_name, age, city, 
                          registration_date, last_login, is_active) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, users_data)
    
    # Insert products (1,000 records)
    categories = ['Electronics', 'Clothing', 'Books', 'Home & Garden', 'Sports', 
                 'Toys', 'Automotive', 'Health', 'Beauty', 'Food']
    products_data = []
    
    for i in range(1000):
        name = f'Product {i+1}'
        category = random.choice(categories)
        price = round(random.uniform(10, 500), 2)
        cost = round(price * random.uniform(0.3, 0.7), 2)
        stock = random.randint(0, 1000)
        supplier_id = random.randint(1, 50)
        created_date = (datetime.now() - timedelta(days=random.randint(1, 365))).date()
        
        products_data.append((i+1, name, category, price, cost, stock, supplier_id, created_date))
    
    cursor.executemany("""
        INSERT INTO products (id, name, category, price, cost, stock_quantity, supplier_id, created_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, products_data)
    
    # Insert orders (50,000 records)
    orders_data = []
    statuses = ['pending', 'processing', 'shipped', 'delivered', 'cancelled']
    
    for i in range(50000):
        user_id = random.randint(1, 10000)
        product_id = random.randint(1, 1000)
        quantity = random.randint(1, 5)
        unit_price = round(random.uniform(10, 500), 2)
        total_amount = round(unit_price * quantity, 2)
        order_date = (datetime.now() - timedelta(days=random.randint(1, 180))).date()
        status = random.choice(statuses)
        shipping_address = f'{random.randint(100, 9999)} Main St, Some City'
        
        orders_data.append((i+1, user_id, f'Product {product_id}', quantity, unit_price, 
                           total_amount, order_date, status, shipping_address))
    
    cursor.executemany("""
        INSERT INTO orders (id, user_id, product_name, quantity, unit_price, total_amount, 
                           order_date, status, shipping_address)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, orders_data)
    
    # Insert reviews (25,000 records)
    reviews_data = []
    
    for i in range(25000):
        user_id = random.randint(1, 10000)
        product_id = random.randint(1, 1000)
        rating = random.randint(1, 5)
        comment = f'Review comment {i+1} - ' + random.choice([
            'Great product!', 'Good value for money', 'Could be better', 
            'Excellent quality', 'Average product', 'Not recommended'
        ])
        review_date = (datetime.now() - timedelta(days=random.randint(1, 365))).date()
        helpful_count = random.randint(0, 50)
        
        reviews_data.append((i+1, user_id, product_id, rating, comment, review_date, helpful_count))
    
    cursor.executemany("""
        INSERT INTO reviews (id, user_id, product_id, rating, comment, review_date, helpful_count)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, reviews_data)
    
    conn.commit()
    conn.close()
    
    print(f"Test database created: {db_path}")
    print("- 10,000 users")
    print("- 1,000 products") 
    print("- 50,000 orders")
    print("- 25,000 reviews")
    print("- No indexes (intentionally for testing)")
    
    return db_path

def test_sql_optimizer():
    """Test the SQL optimizer with various scenarios"""
    print("SQL Database Optimizer Test")
    print("=" * 60)
    
    # Create test database
    print("\n1. Creating test database with performance issues...")
    db_path = create_test_database()
    
    # Initialize optimizer
    print("\n2. Initializing SQL Optimizer...")
    optimizer = SQLOptimizer(db_path, log_level="INFO")
    
    # Test various problematic queries
    print("\n3. Testing problematic queries...")
    
    test_queries = [
        # Query 1: SELECT * without WHERE (full table scan)
        "SELECT * FROM users",
        
        # Query 2: No indexes on WHERE clause
        "SELECT * FROM users WHERE city = 'New York'",
        
        # Query 3: Complex JOIN without indexes
        """
        SELECT u.username, o.total_amount, p.name
        FROM users u
        JOIN orders o ON u.id = o.user_id
        JOIN products p ON p.name = o.product_name
        WHERE u.age > 25
        """,
        
        # Query 4: LIKE with leading wildcard
        "SELECT * FROM users WHERE email LIKE '%@gmail.com'",
        
        # Query 5: ORDER BY without index
        "SELECT * FROM orders ORDER BY order_date DESC LIMIT 100",
        
        # Query 6: Multiple OR conditions
        "SELECT * FROM products WHERE category = 'Electronics' OR category = 'Clothing' OR category = 'Books'",
        
        # Query 7: Subquery that could be a JOIN
        """
        SELECT * FROM users WHERE id IN (
            SELECT user_id FROM orders WHERE total_amount > 100
        )
        """,
        
        # Query 8: Aggregation without indexes
        "SELECT city, COUNT(*) FROM users GROUP BY city ORDER BY COUNT(*) DESC",
        
        # Query 9: Date range query without index
        "SELECT * FROM orders WHERE order_date BETWEEN '2024-01-01' AND '2024-12-31'",
        
        # Query 10: Rating analysis
        "SELECT product_id, AVG(rating) FROM reviews GROUP BY product_id HAVING COUNT(*) > 10"
    ]
    
    print(f"Executing {len(test_queries)} test queries...")
    
    query_results = []
    for i, query in enumerate(test_queries, 1):
        print(f"  Query {i}: Analyzing performance...")
        result = optimizer.execute_query_with_profiling(query)
        query_results.append(result)
        
        if result.error:
            print(f"    ERROR: {result.error}")
        else:
            print(f"    Time: {result.execution_time:.2f}ms, Rows: {result.rows_affected}")
    
    # Analyze query optimization suggestions
    print("\n4. Analyzing query optimization suggestions...")
    
    for i, (query, result) in enumerate(zip(test_queries, query_results), 1):
        print(f"\nQuery {i} Analysis:")
        print(f"Query: {query[:60]}...")
        print(f"Execution time: {result.execution_time:.2f}ms")
        
        suggestions = optimizer.analyze_query_optimization(query)
        if suggestions:
            print("Optimization suggestions:")
            for sug in suggestions:
                print(f"  - [{sug.severity.upper()}] {sug.title}: {sug.description}")
                if sug.estimated_improvement:
                    print(f"    Estimated improvement: {sug.estimated_improvement}")
        else:
            print("  No specific optimization suggestions")
    
    # Run performance benchmark
    print("\n5. Running performance benchmark...")
    
    # Select a subset of queries for benchmarking
    benchmark_queries = test_queries[1:6]  # Skip the full table scan
    benchmark_result = optimizer.run_performance_benchmark(benchmark_queries, iterations=3)
    
    print(f"Benchmark Results:")
    print(f"Total queries: {benchmark_result['total_queries']}")
    print(f"Iterations per query: {benchmark_result['iterations']}")
    
    if 'summary' in benchmark_result:
        summary = benchmark_result['summary']
        print(f"Overall average time: {summary['overall_avg_time_ms']:.2f}ms")
        print(f"Fastest query: {summary['fastest_query_ms']:.2f}ms")
        print(f"Slowest query: {summary['slowest_query_ms']:.2f}ms")
    
    # Analyze indexes
    print("\n6. Analyzing index recommendations...")
    
    index_recommendations = optimizer.analyze_indexes()
    print(f"Generated {len(index_recommendations)} index recommendations:")
    
    for rec in index_recommendations[:10]:  # Show top 10
        print(f"  Table: {rec.table_name}")
        print(f"  Columns: {', '.join(rec.columns)}")
        print(f"  Reason: {rec.reason}")
        print(f"  SQL: {rec.create_sql}")
        print()
    
    # Apply some index recommendations
    print("\n7. Applying index recommendations...")
    
    # Apply a few key indexes
    key_indexes = [rec for rec in index_recommendations if 'frequently' in rec.reason.lower()][:5]
    
    if key_indexes:
        apply_result = optimizer.apply_optimization_recommendations(key_indexes, confirm=True)
        print(f"Applied {len(apply_result['applied'])} indexes")
        print(f"Failed {len(apply_result['failed'])} indexes")
        
        if apply_result['failed']:
            for failure in apply_result['failed']:
                print(f"  Failed: {failure['table']} - {failure['error']}")
    else:
        print("No key index recommendations to apply")
    
    # Test performance after optimization
    print("\n8. Testing performance after optimization...")
    
    # Re-run some queries to see improvement
    improved_queries = [
        "SELECT * FROM users WHERE city = 'New York'",
        "SELECT * FROM orders ORDER BY order_date DESC LIMIT 100"
    ]
    
    print("Performance comparison (before optimization already measured):")
    for query in improved_queries:
        result = optimizer.execute_query_with_profiling(query)
        print(f"  Query: {query[:40]}...")
        print(f"  Time after optimization: {result.execution_time:.2f}ms")
    
    # Database settings analysis
    print("\n9. Analyzing database settings...")
    
    settings_recommendations = optimizer.optimize_database_settings()
    print(f"Database settings recommendations ({len(settings_recommendations)}):")
    
    for sug in settings_recommendations:
        print(f"  [{sug.severity.upper()}] {sug.title}")
        print(f"    {sug.description}")
        print(f"    Current: {sug.before_query}")
        print(f"    Recommended: {sug.after_query}")
        print(f"    Benefit: {sug.estimated_improvement}")
        print()
    
    # Create comprehensive optimization report
    print("\n10. Creating optimization report...")
    
    report = optimizer.create_optimization_report()
    
    print("Optimization Report Summary:")
    print(f"  Database size: {report['database_size_mb']:.2f} MB")
    
    if 'query_performance_summary' in report:
        print("  Query performance summary:")
        for op_type, stats in report['query_performance_summary'].items():
            print(f"    {op_type}: {stats['query_count']} queries, avg {stats['avg_time_ms']:.2f}ms")
    
    print(f"  Index recommendations: {len(report['index_recommendations'])}")
    print(f"  Database settings recommendations: {len(report['database_settings_recommendations'])}")
    
    if 'slow_queries_analysis' in report:
        print(f"  Slow queries identified: {len(report['slow_queries_analysis'])}")
    
    # Export report
    optimizer.export_report('optimization_report.json')
    print("  Full report exported to: optimization_report.json")
    
    # Performance history
    print("\n11. Query performance history...")
    
    history = optimizer.get_query_performance_history(days=1)
    print(f"Performance history for last 1 day ({len(history)} days with data):")
    
    for date, stats in list(history.items())[:3]:  # Show last 3 days
        print(f"  {date}:")
        for stat in stats:
            print(f"    {stat['operation_type']}: {stat['query_count']} queries, "
                  f"avg {stat['avg_time_ms']:.2f}ms")
    
    # Test some additional optimization scenarios
    print("\n12. Testing additional scenarios...")
    
    # Test EXPLAIN QUERY PLAN
    explain_queries = [
        "SELECT COUNT(*) FROM users WHERE age > 30",
        "SELECT u.username, COUNT(o.id) FROM users u LEFT JOIN orders o ON u.id = o.user_id GROUP BY u.id"
    ]
    
    for query in explain_queries:
        result = optimizer.execute_query_with_profiling(query)
        print(f"\nQuery: {query[:50]}...")
        print(f"Execution time: {result.execution_time:.2f}ms")
        print("Query plan:")
        print(result.query_plan)
    
    optimizer.close()
    
    print("\n" + "=" * 60)
    print("SQL OPTIMIZER TEST COMPLETED SUCCESSFULLY!")
    
    print("\nFiles created:")
    print("- performance_test.db (Test database with 86,000+ records)")
    print("- sql_optimizer.log (Optimizer execution log)")
    print("- optimization_report.json (Comprehensive optimization report)")
    
    print("\nKey features demonstrated:")
    print("- Query execution profiling and timing")
    print("- Index analysis and recommendations")
    print("- Query optimization suggestions")
    print("- Performance benchmarking")
    print("- Database settings optimization")
    print("- Comprehensive reporting")
    print("- Query plan analysis")
    print("- Performance history tracking")

if __name__ == "__main__":
    test_sql_optimizer()