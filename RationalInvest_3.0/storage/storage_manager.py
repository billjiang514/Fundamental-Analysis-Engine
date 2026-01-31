"""
RationalInvest 存储管理器 - v4.1 自动迁移版
============================================
核心修复: 
1. 增加数据库自动修复逻辑 (_init_db)
2. 遇到旧版表结构（缺少字段）自动重建，彻底解决 'no column named service'
3. 补全所有接口 (get_watchlist, get_symbols)
"""
import logging
import sqlite3
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from threading import Lock
from pathlib import Path

# 路径配置兜底
try:
    from config import DB_PATH, HOME_DIR
except ImportError:
    HOME_DIR = Path.home() / ".rational_invest"
    DB_PATH = HOME_DIR / "rational_invest.db"

# 确保目录存在
HOME_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger(__name__)

class DatabaseManager:
    _instance = None
    _lock = Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if self._initialized: return
        self._conn_lock = Lock()
        self._init_db()
        self._initialized = True
    
    def _get_conn(self) -> sqlite3.Connection:
        if not DB_PATH.parent.exists():
            DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(DB_PATH), timeout=30)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_db(self):
        """初始化数据库，包含自动修复逻辑"""
        with self._conn_lock:
            try:
                conn = self._get_conn()
                cursor = conn.cursor()
                
                # --- 1. 检查并修复 api_keys 表 ---
                # 策略: 尝试查询新字段，如果报错说明是旧表，直接删了重建
                try:
                    cursor.execute("SELECT service FROM api_keys LIMIT 1")
                except sqlite3.OperationalError:
                    logger.warning("检测到旧版 api_keys 表，正在自动重建...")
                    cursor.execute("DROP TABLE IF EXISTS api_keys")
                
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS api_keys (
                        service TEXT PRIMARY KEY,
                        api_key TEXT,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')

                # --- 2. 检查并修复 audit_cache 表 ---
                try:
                    cursor.execute("SELECT data_json FROM audit_cache LIMIT 1")
                except sqlite3.OperationalError:
                    logger.warning("检测到旧版 audit_cache 表，正在自动重建...")
                    cursor.execute("DROP TABLE IF EXISTS audit_cache")

                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS audit_cache (
                        symbol TEXT PRIMARY KEY,
                        data_json TEXT,
                        version TEXT,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')

                # --- 3. 关注列表 (通常结构稳定，直接创建) ---
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS watchlist (
                        symbol TEXT PRIMARY KEY,
                        added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        last_audit_at TIMESTAMP,
                        notes TEXT
                    )
                ''')
                
                conn.commit()
                logger.info("数据库初始化完成")
                
            except Exception as e:
                logger.error(f"数据库初始化严重错误: {e}")

# ============================================================================
# 业务逻辑类
# ============================================================================

class WatchlistManager:
    def __init__(self, db: DatabaseManager):
        self.db = db
    
    def add_symbol(self, symbol: str) -> bool:
        try:
            self.db._get_conn().execute(
                "INSERT OR IGNORE INTO watchlist (symbol) VALUES (?)", 
                (symbol.upper(),)
            ).connection.commit()
            return True
        except Exception as e:
            logger.error(f"Add Watchlist: {e}")
            return False
            
    def remove_symbol(self, symbol: str) -> bool:
        try:
            self.db._get_conn().execute(
                "DELETE FROM watchlist WHERE symbol = ?", 
                (symbol,)
            ).connection.commit()
            return True
        except: return False
            
    def get_watchlist(self) -> List[Dict]:
        try:
            conn = self.db._get_conn()
            rows = conn.execute("SELECT * FROM watchlist ORDER BY added_at DESC").fetchall()
            return [dict(row) for row in rows]
        except: return []
    
    def get_symbols(self) -> List[str]:
        return [item['symbol'] for item in self.get_watchlist()]

    def clear(self) -> bool:
        try:
            self.db._get_conn().execute("DELETE FROM watchlist").connection.commit()
            return True
        except: return False
    
    def update_audit_time(self, symbol: str):
        try:
            self.db._get_conn().execute(
                "UPDATE watchlist SET last_audit_at = CURRENT_TIMESTAMP WHERE symbol = ?", 
                (symbol,)
            ).connection.commit()
        except: pass

class AuditCache:
    def __init__(self, db: DatabaseManager):
        self.db = db
        
    def save_audit(self, symbol: str, payload: Dict, version: str = "") -> bool:
        try:
            data_str = json.dumps(payload)
            self.db._get_conn().execute(
                """INSERT INTO audit_cache (symbol, data_json, version, updated_at) 
                   VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                   ON CONFLICT(symbol) DO UPDATE SET 
                   data_json=excluded.data_json, 
                   version=excluded.version,
                   updated_at=CURRENT_TIMESTAMP""",
                (symbol, data_str, version)
            ).connection.commit()
            return True
        except Exception as e:
            logger.error(f"Save Audit Error: {e}")
            return False
            
    def get_audit(self, symbol: str) -> Optional[Dict]:
        try:
            row = self.db._get_conn().execute(
                "SELECT data_json, updated_at FROM audit_cache WHERE symbol = ?", 
                (symbol,)
            ).fetchone()
            if row:
                return {'payload': json.loads(row['data_json']), 'updated_at': row['updated_at']}
            return None
        except: return None

class APIKeyManager:
    def __init__(self, db: DatabaseManager):
        self.db = db
        
    def save_key(self, service: str, key: str) -> bool:
        try:
            self.db._get_conn().execute(
                """INSERT INTO api_keys (service, api_key, updated_at) 
                   VALUES (?, ?, CURRENT_TIMESTAMP)
                   ON CONFLICT(service) DO UPDATE SET 
                   api_key=excluded.api_key, 
                   updated_at=CURRENT_TIMESTAMP""",
                (service, key)
            ).connection.commit()
            return True
        except Exception as e:
            logger.error(f"Save Key Error: {e}")
            return False
            
    def get_key(self, service: str) -> Optional[str]:
        try:
            row = self.db._get_conn().execute(
                "SELECT api_key FROM api_keys WHERE service = ?", 
                (service,)
            ).fetchone()
            return row['api_key'] if row else None
        except: return None

class StorageManager:
    def __init__(self):
        self.db = DatabaseManager()
        self.watchlist = WatchlistManager(self.db)
        self.audit_cache = AuditCache(self.db)
        self.api_keys = APIKeyManager(self.db)
        
    def save_audit(self, symbol: str, payload: Dict, version: str = "") -> bool:
        self.watchlist.update_audit_time(symbol)
        return self.audit_cache.save_audit(symbol, payload, version)
    
    def get_audit(self, symbol: str) -> Optional[Dict]:
        return self.audit_cache.get_audit(symbol)

_storage_instance = None
def get_storage() -> StorageManager:
    global _storage_instance
    if _storage_instance is None:
        _storage_instance = StorageManager()
    return _storage_instance

# 全局函数和别名，解决 ImportError
def get_watchlist() -> WatchlistManager:
    return get_storage().watchlist

AuditCacheManager = AuditCache