import sqlite3
import time
import re
import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass
from collections import defaultdict
import statistics

@dataclass
class QueryResult:
    query: str
    execution_time: float
    rows_affected: int
    query_plan: str
    error: Optional[str] = None
    memory_used: Optional[int] = None
    io_operations: Optional[int] = None

@dataclass
class IndexRecommendation:
    table_name: str
    columns: List[str]
    index_type: str
    reason: str
    estimated_benefit: str
    create_sql: str

@dataclass
class OptimizationSuggestion:
    category: str
    severity: str  # 'high', 'medium', 'low'
    title: str
    description: str
    before_query: Optional[str] = None
    after_query: Optional[str] = None
    estimated_improvement: Optional[str] = None

class SQLOptimizer:
    def __init__(self, db_path: str, log_level: str = "INFO"):
        self.db_path = db_path
        self.connection = None
        self.query_history = []
        self.performance_baselines = {}
        
        # Setup logging
        logging.basicConfig(
            level=getattr(logging, log_level.upper()),
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('sql_optimizer.log'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
        
        self._connect()
        self._initialize_performance_tables()
    
    def _connect(self) -> None:
        """Connect to the SQLite database"""
        try:
            self.connection = sqlite3.connect(self.db_path)
            self.connection.row_factory = sqlite3.Row
            # Enable query planner for analysis
            self.connection.execute("PRAGMA temp_store = memory")
            self.connection.execute("PRAGMA cache_size = 10000")
            self.logger.info(f"Connected to database: {self.db_path}")
        except Exception as e:
            self.logger.error(f"Failed to connect to database: {e}")
            raise
    
    def _initialize_performance_tables(self) -> None:
        """Create tables to track query performance"""
        try:
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS query_performance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    query_hash TEXT,
                    query_text TEXT,
                    execution_time_ms REAL,
                    rows_affected INTEGER,
                    query_plan TEXT,
                    database_size_mb REAL,
                    table_name TEXT,
                    operation_type TEXT
                )
            """)
            
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS optimization_recommendations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    category TEXT,
                    severity TEXT,
                    title TEXT,
                    description TEXT,
                    table_name TEXT,
                    recommended_action TEXT,
                    status TEXT DEFAULT 'pending'
                )
            """)
            
            self.connection.commit()
            self.logger.info("Performance tracking tables initialized")
        except Exception as e:
            self.logger.error(f"Failed to initialize performance tables: {e}")
    
    def execute_query_with_profiling(self, query: str, params: Optional[Tuple] = None) -> QueryResult:
        """Execute query with detailed performance profiling"""
        query_hash = str(hash(query))
        start_time = time.perf_counter()
        rows_affected = 0
        query_plan = ""
        error = None
        
        try:
            cursor = self.connection.cursor()
            
            # Get query plan first
            explain_query = f"EXPLAIN QUERY PLAN {query}"
            try:
                cursor.execute(explain_query)
                query_plan = "\n".join([row[3] for row in cursor.fetchall()])
            except:
                query_plan = "Plan not available"
            
            # Execute the actual query
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            # Get results and count
            if query.strip().upper().startswith('SELECT'):
                results = cursor.fetchall()
                rows_affected = len(results)
            else:
                rows_affected = cursor.rowcount
                self.connection.commit()
            
        except Exception as e:
            error = str(e)
            self.logger.error(f"Query execution error: {e}")
        
        end_time = time.perf_counter()
        execution_time = (end_time - start_time) * 1000  # Convert to milliseconds
        
        # Create result object
        result = QueryResult(
            query=query,
            execution_time=execution_time,
            rows_affected=rows_affected,
            query_plan=query_plan,
            error=error
        )
        
        # Store in history
        self.query_history.append(result)
        
        # Log to performance table
        self._log_query_performance(query_hash, query, execution_time, rows_affected, query_plan)
        
        self.logger.info(f"Query executed in {execution_time:.2f}ms, {rows_affected} rows affected")
        return result
    
    def _log_query_performance(self, query_hash: str, query: str, execution_time: float, 
                              rows_affected: int, query_plan: str) -> None:
        """Log query performance to database"""
        try:
            # Get database size
            db_size = self._get_database_size()
            
            # Extract table name and operation type
            table_name, operation_type = self._parse_query_info(query)
            
            self.connection.execute("""
                INSERT INTO query_performance 
                (query_hash, query_text, execution_time_ms, rows_affected, query_plan, 
                 database_size_mb, table_name, operation_type)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (query_hash, query, execution_time, rows_affected, query_plan, 
                  db_size, table_name, operation_type))
            
            self.connection.commit()
        except Exception as e:
            self.logger.warning(f"Failed to log query performance: {e}")
    
    def _get_database_size(self) -> float:
        """Get current database size in MB"""
        try:
            cursor = self.connection.cursor()
            cursor.execute("PRAGMA page_count")
            page_count = cursor.fetchone()[0]
            cursor.execute("PRAGMA page_size")
            page_size = cursor.fetchone()[0]
            
            return (page_count * page_size) / (1024 * 1024)  # Convert to MB
        except:
            return 0.0
    
    def _parse_query_info(self, query: str) -> Tuple[str, str]:
        """Extract table name and operation type from query"""
        query_upper = query.upper().strip()
        
        # Determine operation type
        if query_upper.startswith('SELECT'):
            operation_type = 'SELECT'
        elif query_upper.startswith('INSERT'):
            operation_type = 'INSERT'
        elif query_upper.startswith('UPDATE'):
            operation_type = 'UPDATE'
        elif query_upper.startswith('DELETE'):
            operation_type = 'DELETE'
        elif query_upper.startswith('CREATE'):
            operation_type = 'CREATE'
        elif query_upper.startswith('DROP'):
            operation_type = 'DROP'
        else:
            operation_type = 'OTHER'
        
        # Extract table name (simplified approach)
        table_name = "unknown"
        try:
            if 'FROM' in query_upper:
                from_match = re.search(r'FROM\s+([`"]?)(\w+)\1', query_upper)
                if from_match:
                    table_name = from_match.group(2)
            elif 'INTO' in query_upper:
                into_match = re.search(r'INTO\s+([`"]?)(\w+)\1', query_upper)
                if into_match:
                    table_name = into_match.group(2)
            elif 'UPDATE' in query_upper:
                update_match = re.search(r'UPDATE\s+([`"]?)(\w+)\1', query_upper)
                if update_match:
                    table_name = update_match.group(2)
            elif 'TABLE' in query_upper:
                table_match = re.search(r'TABLE\s+([`"]?)(\w+)\1', query_upper)
                if table_match:
                    table_name = table_match.group(2)
        except:
            pass
        
        return table_name.lower(), operation_type
    
    def analyze_indexes(self) -> List[IndexRecommendation]:
        """Analyze current indexes and provide recommendations"""
        recommendations = []
        
        try:
            # Get all tables
            tables = self._get_all_tables()
            
            for table in tables:
                # Analyze existing indexes
                existing_indexes = self._get_table_indexes(table)
                
                # Analyze query patterns for this table
                query_patterns = self._analyze_query_patterns_for_table(table)
                
                # Generate recommendations
                table_recommendations = self._generate_index_recommendations(
                    table, existing_indexes, query_patterns
                )
                recommendations.extend(table_recommendations)
            
            self.logger.info(f"Generated {len(recommendations)} index recommendations")
            return recommendations
            
        except Exception as e:
            self.logger.error(f"Error analyzing indexes: {e}")
            return []
    
    def _get_all_tables(self) -> List[str]:
        """Get list of all user tables"""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'query_%' AND name NOT LIKE 'optimization_%'
        """)
        return [row[0] for row in cursor.fetchall()]
    
    def _get_table_indexes(self, table_name: str) -> List[Dict[str, Any]]:
        """Get existing indexes for a table"""
        cursor = self.connection.cursor()
        cursor.execute(f"PRAGMA index_list(`{table_name}`)")
        
        indexes = []
        for row in cursor.fetchall():
            index_name = row[1]
            cursor.execute(f"PRAGMA index_info(`{index_name}`)")
            columns = [col[2] for col in cursor.fetchall()]
            
            indexes.append({
                'name': index_name,
                'unique': bool(row[2]),
                'columns': columns
            })
        
        return indexes
    
    def _analyze_query_patterns_for_table(self, table_name: str) -> Dict[str, Any]:
        """Analyze query patterns for a specific table"""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT query_text, execution_time_ms, COUNT(*) as frequency
            FROM query_performance 
            WHERE table_name = ? AND operation_type = 'SELECT'
            GROUP BY query_text
            ORDER BY frequency DESC, execution_time_ms DESC
        """, (table_name,))
        
        patterns = {
            'frequent_queries': [],
            'slow_queries': [],
            'where_columns': defaultdict(int),
            'join_columns': defaultdict(int),
            'order_columns': defaultdict(int)
        }
        
        for row in cursor.fetchall():
            query = row[0]
            exec_time = row[1]
            frequency = row[2]
            
            if frequency > 1:
                patterns['frequent_queries'].append({
                    'query': query,
                    'frequency': frequency,
                    'avg_time': exec_time
                })
            
            if exec_time > 100:  # Slow queries (>100ms)
                patterns['slow_queries'].append({
                    'query': query,
                    'time': exec_time
                })
            
            # Extract column usage patterns
            self._extract_column_patterns(query, patterns)
        
        return patterns
    
    def _extract_column_patterns(self, query: str, patterns: Dict[str, Any]) -> None:
        """Extract column usage patterns from query"""
        query_upper = query.upper()
        
        # WHERE clause columns
        where_matches = re.findall(r'WHERE\s+.*?(\w+)\s*[=<>!]', query_upper)
        for col in where_matches:
            patterns['where_columns'][col.lower()] += 1
        
        # JOIN columns
        join_matches = re.findall(r'JOIN\s+\w+\s+ON\s+.*?(\w+)\s*=', query_upper)
        for col in join_matches:
            patterns['join_columns'][col.lower()] += 1
        
        # ORDER BY columns
        order_matches = re.findall(r'ORDER\s+BY\s+(\w+)', query_upper)
        for col in order_matches:
            patterns['order_columns'][col.lower()] += 1
    
    def _generate_index_recommendations(self, table_name: str, existing_indexes: List[Dict], 
                                       patterns: Dict[str, Any]) -> List[IndexRecommendation]:
        """Generate index recommendations for a table"""
        recommendations = []
        
        # Get table schema
        table_schema = self._get_table_schema(table_name)
        existing_columns = {idx['columns'][0] for idx in existing_indexes if idx['columns']}
        
        # Recommend indexes for frequently filtered columns
        for col, frequency in patterns['where_columns'].items():
            if col in table_schema and col not in existing_columns and frequency > 2:
                recommendations.append(IndexRecommendation(
                    table_name=table_name,
                    columns=[col],
                    index_type='btree',
                    reason=f"Frequently used in WHERE clauses ({frequency} times)",
                    estimated_benefit="High - Will improve SELECT performance",
                    create_sql=f"CREATE INDEX idx_{table_name}_{col} ON `{table_name}` (`{col}`)"
                ))
        
        # Recommend composite indexes for JOIN columns
        for col, frequency in patterns['join_columns'].items():
            if col in table_schema and col not in existing_columns and frequency > 1:
                recommendations.append(IndexRecommendation(
                    table_name=table_name,
                    columns=[col],
                    index_type='btree',
                    reason=f"Used in JOIN operations ({frequency} times)",
                    estimated_benefit="Medium - Will improve JOIN performance",
                    create_sql=f"CREATE INDEX idx_{table_name}_{col}_join ON `{table_name}` (`{col}`)"
                ))
        
        # Recommend indexes for ORDER BY columns
        for col, frequency in patterns['order_columns'].items():
            if col in table_schema and col not in existing_columns and frequency > 1:
                recommendations.append(IndexRecommendation(
                    table_name=table_name,
                    columns=[col],
                    index_type='btree',
                    reason=f"Used in ORDER BY clauses ({frequency} times)",
                    estimated_benefit="Medium - Will improve sorting performance",
                    create_sql=f"CREATE INDEX idx_{table_name}_{col}_order ON `{table_name}` (`{col}`)"
                ))
        
        return recommendations
    
    def _get_table_schema(self, table_name: str) -> List[str]:
        """Get column names for a table"""
        cursor = self.connection.cursor()
        cursor.execute(f"PRAGMA table_info(`{table_name}`)")
        return [row[1] for row in cursor.fetchall()]
    
    def analyze_query_optimization(self, query: str) -> List[OptimizationSuggestion]:
        """Analyze a query and provide optimization suggestions"""
        suggestions = []
        query_upper = query.upper().strip()
        
        # Check for SELECT * usage
        if 'SELECT *' in query_upper:
            suggestions.append(OptimizationSuggestion(
                category="Query Structure",
                severity="medium",
                title="Avoid SELECT *",
                description="Using SELECT * retrieves all columns, which can be inefficient",
                before_query=query,
                after_query=query.replace('SELECT *', 'SELECT column1, column2, ...'),
                estimated_improvement="10-50% performance improvement"
            ))
        
        # Check for missing WHERE clause in SELECT
        if query_upper.startswith('SELECT') and 'WHERE' not in query_upper and 'LIMIT' not in query_upper:
            suggestions.append(OptimizationSuggestion(
                category="Query Structure",
                severity="high",
                title="Missing WHERE clause",
                description="SELECT without WHERE clause scans entire table",
                before_query=query,
                after_query=query + " WHERE condition = value",
                estimated_improvement="50-90% performance improvement"
            ))
        
        # Check for LIKE with leading wildcard
        if re.search(r"LIKE\s+['\"]%", query_upper):
            suggestions.append(OptimizationSuggestion(
                category="Query Structure",
                severity="high",
                title="LIKE with leading wildcard",
                description="LIKE patterns starting with % cannot use indexes efficiently",
                before_query=query,
                after_query="Consider full-text search or restructure the query",
                estimated_improvement="Significant improvement possible"
            ))
        
        # Check for OR conditions that could be IN
        or_count = query_upper.count(' OR ')
        if or_count > 2:
            suggestions.append(OptimizationSuggestion(
                category="Query Structure",
                severity="medium",
                title="Multiple OR conditions",
                description="Multiple OR conditions might be optimized using IN clause",
                before_query=query,
                after_query="WHERE column IN (value1, value2, value3)",
                estimated_improvement="20-40% performance improvement"
            ))
        
        # Check for subqueries that could be JOINs
        if 'SELECT' in query_upper and query_upper.count('SELECT') > 1:
            suggestions.append(OptimizationSuggestion(
                category="Query Structure",
                severity="medium",
                title="Subquery optimization",
                description="Subqueries might be optimized using JOINs",
                before_query=query,
                after_query="Consider rewriting subqueries as JOINs",
                estimated_improvement="Variable - test both approaches"
            ))
        
        # Check for ORDER BY without LIMIT
        if 'ORDER BY' in query_upper and 'LIMIT' not in query_upper:
            suggestions.append(OptimizationSuggestion(
                category="Query Structure",
                severity="low",
                title="ORDER BY without LIMIT",
                description="Sorting large result sets without LIMIT can be expensive",
                before_query=query,
                after_query=query + " LIMIT n",
                estimated_improvement="Varies based on result set size"
            ))
        
        return suggestions
    
    def run_performance_benchmark(self, queries: List[str], iterations: int = 5) -> Dict[str, Any]:
        """Run performance benchmark on a set of queries"""
        benchmark_results = {
            'total_queries': len(queries),
            'iterations': iterations,
            'results': [],
            'summary': {}
        }
        
        self.logger.info(f"Starting benchmark with {len(queries)} queries, {iterations} iterations each")
        
        for i, query in enumerate(queries):
            query_results = []
            
            for iteration in range(iterations):
                result = self.execute_query_with_profiling(query)
                if result.error is None:
                    query_results.append(result.execution_time)
                else:
                    self.logger.warning(f"Query {i+1} failed in iteration {iteration+1}: {result.error}")
            
            if query_results:
                avg_time = statistics.mean(query_results)
                min_time = min(query_results)
                max_time = max(query_results)
                std_dev = statistics.stdev(query_results) if len(query_results) > 1 else 0
                
                benchmark_results['results'].append({
                    'query_index': i,
                    'query': query,
                    'avg_time_ms': avg_time,
                    'min_time_ms': min_time,
                    'max_time_ms': max_time,
                    'std_dev_ms': std_dev,
                    'successful_runs': len(query_results)
                })
        
        # Calculate summary statistics
        if benchmark_results['results']:
            avg_times = [r['avg_time_ms'] for r in benchmark_results['results']]
            benchmark_results['summary'] = {
                'overall_avg_time_ms': statistics.mean(avg_times),
                'fastest_query_ms': min(avg_times),
                'slowest_query_ms': max(avg_times),
                'total_benchmark_time_ms': sum(avg_times) * iterations
            }
        
        self.logger.info("Benchmark completed")
        return benchmark_results
    
    def optimize_database_settings(self) -> List[OptimizationSuggestion]:
        """Analyze and suggest database-level optimizations"""
        suggestions = []
        
        try:
            cursor = self.connection.cursor()
            
            # Check current PRAGMA settings
            settings_to_check = {
                'cache_size': ('Cache size', 'Memory allocation for page cache'),
                'temp_store': ('Temporary storage', 'Location for temporary tables and indexes'),
                'journal_mode': ('Journal mode', 'Transaction logging method'),
                'synchronous': ('Synchronous mode', 'Disk synchronization level'),
                'mmap_size': ('Memory map size', 'Memory-mapped I/O size')
            }
            
            current_settings = {}
            for setting, (title, description) in settings_to_check.items():
                try:
                    cursor.execute(f"PRAGMA {setting}")
                    value = cursor.fetchone()[0]
                    current_settings[setting] = value
                except:
                    continue
            
            # Analyze settings and provide recommendations
            if current_settings.get('cache_size', 0) < 10000:
                suggestions.append(OptimizationSuggestion(
                    category="Database Configuration",
                    severity="medium",
                    title="Increase cache size",
                    description="Current cache size is low, increasing it can improve performance",
                    before_query=f"PRAGMA cache_size = {current_settings.get('cache_size', 'default')}",
                    after_query="PRAGMA cache_size = 10000",
                    estimated_improvement="10-30% for read-heavy workloads"
                ))
            
            if current_settings.get('temp_store') != 2:  # 2 = memory
                suggestions.append(OptimizationSuggestion(
                    category="Database Configuration",
                    severity="low",
                    title="Use memory for temporary storage",
                    description="Storing temporary data in memory can improve performance",
                    before_query=f"PRAGMA temp_store = {current_settings.get('temp_store', 'default')}",
                    after_query="PRAGMA temp_store = memory",
                    estimated_improvement="5-15% for complex queries"
                ))
            
            if current_settings.get('journal_mode') not in ['WAL', 'MEMORY']:
                suggestions.append(OptimizationSuggestion(
                    category="Database Configuration",
                    severity="medium",
                    title="Consider WAL journal mode",
                    description="WAL mode can improve concurrent access performance",
                    before_query=f"PRAGMA journal_mode = {current_settings.get('journal_mode', 'DELETE')}",
                    after_query="PRAGMA journal_mode = WAL",
                    estimated_improvement="Significant for concurrent workloads"
                ))
            
        except Exception as e:
            self.logger.error(f"Error analyzing database settings: {e}")
        
        return suggestions
    
    def create_optimization_report(self) -> Dict[str, Any]:
        """Create comprehensive optimization report"""
        report = {
            'timestamp': datetime.now().isoformat(),
            'database_path': self.db_path,
            'database_size_mb': self._get_database_size(),
            'query_performance_summary': {},
            'index_recommendations': [],
            'optimization_suggestions': [],
            'database_settings_recommendations': []
        }
        
        try:
            # Query performance summary
            cursor = self.connection.cursor()
            cursor.execute("""
                SELECT 
                    operation_type,
                    COUNT(*) as query_count,
                    AVG(execution_time_ms) as avg_time,
                    MAX(execution_time_ms) as max_time,
                    MIN(execution_time_ms) as min_time
                FROM query_performance 
                WHERE timestamp > datetime('now', '-7 days')
                GROUP BY operation_type
            """)
            
            performance_summary = {}
            for row in cursor.fetchall():
                performance_summary[row[0]] = {
                    'query_count': row[1],
                    'avg_time_ms': round(row[2], 2),
                    'max_time_ms': round(row[3], 2),
                    'min_time_ms': round(row[4], 2)
                }
            
            report['query_performance_summary'] = performance_summary
            
            # Get index recommendations
            index_recommendations = self.analyze_indexes()
            report['index_recommendations'] = [
                {
                    'table': rec.table_name,
                    'columns': rec.columns,
                    'reason': rec.reason,
                    'benefit': rec.estimated_benefit,
                    'sql': rec.create_sql
                }
                for rec in index_recommendations
            ]
            
            # Get database settings recommendations
            settings_recommendations = self.optimize_database_settings()
            report['database_settings_recommendations'] = [
                {
                    'category': sug.category,
                    'severity': sug.severity,
                    'title': sug.title,
                    'description': sug.description,
                    'current': sug.before_query,
                    'recommended': sug.after_query,
                    'benefit': sug.estimated_improvement
                }
                for sug in settings_recommendations
            ]
            
            # Get slow queries
            cursor.execute("""
                SELECT query_text, AVG(execution_time_ms) as avg_time, COUNT(*) as frequency
                FROM query_performance 
                WHERE execution_time_ms > 100 AND timestamp > datetime('now', '-7 days')
                GROUP BY query_text
                ORDER BY avg_time DESC
                LIMIT 10
            """)
            
            slow_queries = []
            for row in cursor.fetchall():
                query_suggestions = self.analyze_query_optimization(row[0])
                slow_queries.append({
                    'query': row[0],
                    'avg_time_ms': round(row[1], 2),
                    'frequency': row[2],
                    'suggestions': [
                        {
                            'title': sug.title,
                            'description': sug.description,
                            'severity': sug.severity,
                            'improvement': sug.estimated_improvement
                        }
                        for sug in query_suggestions
                    ]
                })
            
            report['slow_queries_analysis'] = slow_queries
            
        except Exception as e:
            self.logger.error(f"Error creating optimization report: {e}")
            report['error'] = str(e)
        
        return report
    
    def apply_optimization_recommendations(self, recommendations: List[IndexRecommendation], 
                                         confirm: bool = False) -> Dict[str, Any]:
        """Apply index recommendations to the database"""
        results = {
            'applied': [],
            'failed': [],
            'skipped': []
        }
        
        if not confirm:
            self.logger.warning("Dry run mode - no changes will be applied. Set confirm=True to apply changes.")
            return results
        
        for rec in recommendations:
            try:
                self.logger.info(f"Creating index: {rec.create_sql}")
                self.connection.execute(rec.create_sql)
                self.connection.commit()
                
                results['applied'].append({
                    'table': rec.table_name,
                    'columns': rec.columns,
                    'sql': rec.create_sql
                })
                
            except Exception as e:
                self.logger.error(f"Failed to create index for {rec.table_name}: {e}")
                results['failed'].append({
                    'table': rec.table_name,
                    'columns': rec.columns,
                    'error': str(e)
                })
        
        self.logger.info(f"Applied {len(results['applied'])} index recommendations")
        return results
    
    def get_query_performance_history(self, days: int = 7) -> Dict[str, Any]:
        """Get query performance history for analysis"""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT 
                DATE(timestamp) as date,
                operation_type,
                COUNT(*) as query_count,
                AVG(execution_time_ms) as avg_time,
                MAX(execution_time_ms) as max_time
            FROM query_performance 
            WHERE timestamp > datetime('now', '-{} days')
            GROUP BY DATE(timestamp), operation_type
            ORDER BY date DESC
        """.format(days))
        
        history = defaultdict(list)
        for row in cursor.fetchall():
            history[row[0]].append({
                'operation_type': row[1],
                'query_count': row[2],
                'avg_time_ms': round(row[3], 2),
                'max_time_ms': round(row[4], 2)
            })
        
        return dict(history)
    
    def export_report(self, output_file: str) -> None:
        """Export optimization report to JSON file"""
        report = self.create_optimization_report()
        
        with open(output_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        self.logger.info(f"Optimization report exported to: {output_file}")
    
    def close(self) -> None:
        """Close database connection"""
        if self.connection:
            self.connection.close()
            self.logger.info("Database connection closed")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()