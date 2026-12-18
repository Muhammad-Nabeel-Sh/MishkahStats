// Example statements for the SQL panel on the Analyze page. Column names that
// are reserved SQL words (group, order, end ...) must be double-quoted for
// DuckDB. engine/tests_auto/test_sql_examples.py runs every example.
export const SQL_EXAMPLES: { title: string; sql: string }[] = [
  {
    title: "Filter rows",
    sql: "SELECT * FROM {src} WHERE age >= 18",
  },
  {
    title: "Compute a new column",
    sql: "SELECT *, ROUND(x * 100.0 / SUM(x) OVER (), 2) AS pct FROM {src}",
  },
  {
    title: "Aggregate by group",
    sql: 'SELECT "group", COUNT(*) AS n, AVG(score) AS mean, MIN(score), MAX(score) FROM {src} GROUP BY "group"',
  },
  {
    title: "Recode with CASE",
    sql: "SELECT *, CASE WHEN x > 10 THEN 'high' ELSE 'low' END AS band FROM {src}",
  },
  {
    title: "Rank within a group (window)",
    sql: 'SELECT *, RANK() OVER (PARTITION BY "group" ORDER BY score DESC) AS pos FROM {src}',
  },
  {
    title: "Correlation between two columns",
    sql: "SELECT corr(x, y) AS r FROM {src}",
  },
  {
    title: "String / date helpers",
    sql: "SELECT id, UPPER(name) AS upper_name, LENGTH(name) AS l, DATE_PART('year', date) AS year FROM {src}",
  },
  {
    title: "Group statistics joined back (CTE)",
    sql: 'WITH grp AS (SELECT "group", AVG(x) AS m FROM {src} GROUP BY "group") SELECT s.*, grp.m FROM {src} s JOIN grp USING ("group")',
  },
];
