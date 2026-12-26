"""
FOODVERSE Django project package.

Uses PyMySQL transparently as a drop-in MySQLdb replacement when mysqlclient
is not installed (especially convenient on Windows development machines).
"""
try:
    import MySQLdb  # noqa: F401
except ImportError:
    try:
        import pymysql

        pymysql.install_as_MySQLdb()
    except ImportError:
        pass
