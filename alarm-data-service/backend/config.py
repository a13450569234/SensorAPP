# 数据库配置
import pymysql
from dotenv import load_dotenv
import os

# 加载环境变量（可选，也可直接写死）
load_dotenv()

# MySQL连接参数
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", 3306)),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "123456"),
    "database": "alarm_data_service",
    "charset": "utf8mb4"
}

# 建立数据库连接
def get_db_connection():
    conn = pymysql.connect(**DB_CONFIG)
    conn.autocommit = True  # 自动提交事务
    return conn