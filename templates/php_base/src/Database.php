<?php

declare(strict_types=1);

/**
 * One shared PDO connection for the whole app.
 *
 * Usage:
 *   require_once __DIR__ . '/../src/Database.php';
 *   $pdo = Database::connection();
 *
 * When MySQL cannot be reached, connection() throws a PDOException
 * whose message is safe to show (details only when APP_DEBUG is on),
 * so callers handle it with catch (PDOException $e).
 *
 * First run: if the database does not exist yet (or has no tables) and
 * schema.sql is in the project folder, it is imported automatically, so
 * on XAMPP you only start Apache + MySQL and open the app. Set
 * DB_AUTO_SCHEMA=false to turn this off.
 */
final class Database
{
    private static ?PDO $pdo = null;

    public static function connection(): PDO
    {
        if (self::$pdo instanceof PDO) {
            return self::$pdo;
        }

        $config = self::config();

        $dsn = sprintf(
            'mysql:host=%s;port=%s;dbname=%s;charset=%s',
            $config['host'],
            $config['port'],
            $config['name'],
            $config['charset']
        );

        $options = [
            PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES   => false,
        ];

        try {
            try {
                self::$pdo = new PDO($dsn, $config['user'], $config['pass'], $options);
            } catch (PDOException $e) {
                // 1049 = unknown database: create it from schema.sql
                if ((int) ($e->errorInfo[1] ?? 0) !== 1049 || !self::importSchema($config)) {
                    throw $e;
                }
                self::$pdo = new PDO($dsn, $config['user'], $config['pass'], $options);
            }

            // Database exists but is empty: import the tables once
            if (self::$pdo->query('SHOW TABLES')->fetchAll() === []) {
                self::importSchema($config);
            }
        } catch (PDOException $e) {
            self::$pdo = null;
            error_log('Database connection failed: ' . $e->getMessage());

            throw new PDOException(
                $config['debug']
                    ? 'Database connection failed: ' . $e->getMessage()
                    : 'Database connection failed.',
                0,
                $e
            );
        }

        return self::$pdo;
    }

    /**
     * Runs schema.sql (CREATE DATABASE / TABLE IF NOT EXISTS, sample
     * rows) on the MySQL server. Returns false when there is nothing to
     * import or auto-import is turned off.
     */
    private static function importSchema(array $config): bool
    {
        $file = __DIR__ . '/../schema.sql';

        if (!($config['auto_schema'] ?? true) || !is_file($file)) {
            return false;
        }

        $sql = (string) file_get_contents($file);

        // Make sure the script creates and uses the configured database
        if (!preg_match('/^\s*USE\s+/mi', $sql)) {
            $name = str_replace('`', '', $config['name']);
            $sql = "CREATE DATABASE IF NOT EXISTS `$name`;\nUSE `$name`;\n" . $sql;
        }

        $server = new PDO(
            sprintf('mysql:host=%s;port=%s;charset=%s', $config['host'], $config['port'], $config['charset']),
            $config['user'],
            $config['pass'],
            [
                PDO::ATTR_ERRMODE          => PDO::ERRMODE_EXCEPTION,
                PDO::ATTR_EMULATE_PREPARES => true,
            ]
        );

        // Run every statement and surface an error in any of them
        $statement = $server->prepare($sql);
        $statement->execute();
        while ($statement->nextRowset()) {
        }

        return true;
    }

    /** True when APP_DEBUG is on (show detailed errors). */
    public static function debug(): bool
    {
        return (bool) self::config()['debug'];
    }

    private static function config(): array
    {
        static $config = null;

        return $config ??= require __DIR__ . '/../config/database.php';
    }
}
